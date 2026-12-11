"""生成初始的图书分类、馆藏与管理员账号。

只负责"系统上线前该有的东西"：分类、图书、一个管理员。读者账号一律由
用户在注册页自行创建，不再预置演示账号，避免线上库里混进假数据。

管理员口令不写在源码里。取值顺序：--password 参数 → 环境变量
DJANGO_ADMIN_PASSWORD → 都没有就随机生成一个，并只在本次命令输出里显示一次。
源码进公开仓库，任何硬编码的默认口令都等于把后台入口一起交出去。

用法：
    python manage.py seed_demo
    python manage.py seed_demo --password 你的口令
    python manage.py seed_demo --fresh   # 先清空图书/分类/借阅记录再生成
"""

import os
import secrets
from datetime import date

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import Profile
from library.models import Book, BorrowRecord, Category

CATEGORIES = [
    ("计算机与编程", "程序设计、Web 开发、数据库与算法"),
    ("文学与小说", "中外文学作品、小说与散文"),
    ("历史与社会", "历史、社会学与人物传记"),
    ("经济与管理", "经济学、管理学与商业实践"),
    ("科普与自然", "自然科学、科普读物与技术通识"),
]

BOOKS = [
    ("Python编程：从入门到实践", "Eric Matthes", "9787115546081", "人民邮电出版社", 0, "Python 零基础入门经典，覆盖语法、项目实战与数据可视化。", 5, "A-01-02", 2020),
    ("流畅的Python", "Luciano Ramalho", "9787111553243", "人民邮电出版社", 0, "深入 Python 数据模型、函数式特性与并发编程。", 3, "A-01-03", 2017),
    ("Django企业开发实战", "胡阳", "9787115498625", "人民邮电出版社", 0, "从需求到上线的 Django 全流程开发实践。", 4, "A-02-01", 2019),
    ("深入理解计算机系统", "Randal E. Bryant", "9787111544937", "机械工业出版社", 0, "从程序员视角理解计算机系统底层机制。", 2, "A-03-04", 2016),
    ("算法导论", "Thomas H. Cormen", "9787111407010", "机械工业出版社", 0, "算法领域的经典教材，覆盖排序、图论与动态规划。", 3, "A-03-05", 2013),
    ("数据库系统概念", "Abraham Silberschatz", "9787111375296", "机械工业出版社", 0, "关系模型、SQL、事务与数据库设计的系统讲解。", 2, "A-04-01", 2012),
    ("活着", "余华", "9787506365437", "作家出版社", 1, "一个人与他命运之间的友情，讲述生命的坚韧。", 6, "B-01-01", 2012),
    ("平凡的世界", "路遥", "9787530216781", "北京十月文艺出版社", 1, "普通人在时代变迁中的奋斗与选择。", 4, "B-01-02", 2017),
    ("百年孤独", "加西亚·马尔克斯", "9787544253994", "南海出版公司", 1, "魔幻现实主义代表作，布恩迪亚家族的百年兴衰。", 3, "B-02-01", 2011),
    ("人类简史", "尤瓦尔·赫拉利", "9787508647357", "中信出版社", 2, "从认知革命到科技革命，重新理解人类历史。", 5, "C-01-01", 2014),
    ("万历十五年", "黄仁宇", "9787108009821", "生活·读书·新知三联书店", 2, "以 1587 年为切口，观察明代政治与社会结构。", 3, "C-01-02", 1997),
    ("置身事内", "兰小欢", "9787208171336", "上海人民出版社", 3, "中国政府与经济发展的微观机制解读。", 4, "D-01-01", 2021),
    ("原则", "瑞·达利欧", "9787508684031", "中信出版社", 3, "桥水基金创始人的生活与工作原则。", 2, "D-01-02", 2018),
    ("时间简史", "史蒂芬·霍金", "9787535732309", "湖南科学技术出版社", 4, "从大爆炸到黑洞，宇宙学的通俗经典。", 4, "E-01-01", 2010),
    ("万物简史", "比尔·布莱森", "9787544853576", "接力出版社", 4, "以幽默笔触讲述科学发现与自然史。", 3, "E-01-02", 2018),
]

# 管理员账号；口令不硬编码，见文件头的取值顺序
ADMIN_USERNAME = "hongwen_03"


class Command(BaseCommand):
    help = "生成初始图书分类、馆藏与管理员账号。"

    def add_arguments(self, parser):
        parser.add_argument(
            "--fresh",
            action="store_true",
            help="先删除现有图书、分类与借阅记录，再重新生成",
        )
        parser.add_argument(
            "--password",
            help="管理员口令；不给就读环境变量 DJANGO_ADMIN_PASSWORD，再没有就随机生成",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options["fresh"]:
            BorrowRecord.objects.all().delete()
            Book.objects.all().delete()
            Category.objects.all().delete()
            self.stdout.write(self.style.WARNING("已清空图书、分类与借阅记录。"))

        # 1. 分类
        categories = {}
        for name, desc in CATEGORIES:
            category, _ = Category.objects.get_or_create(name=name, defaults={"description": desc})
            categories[name] = category

        # 2. 图书
        created_books = 0
        for title, author, isbn, publisher, cat_index, desc, copies, shelf, year in BOOKS:
            book, created = Book.objects.get_or_create(
                isbn=isbn,
                defaults={
                    "title": title,
                    "author": author,
                    "publisher": publisher,
                    "category": categories[CATEGORIES[cat_index][0]],
                    "description": desc,
                    "total_copies": copies,
                    "available_copies": copies,
                    "shelf_location": shelf,
                    "published_date": date(year, 1, 1),
                },
            )
            created_books += int(created)

        # 3. 管理员账号
        arg_password = options.get("password")
        env_password = os.getenv("DJANGO_ADMIN_PASSWORD")
        given_password = arg_password or env_password
        generated_password = None

        admin, created = User.objects.get_or_create(
            username=ADMIN_USERNAME,
            defaults={
                "first_name": "图书馆管理员",
                "email": f"{ADMIN_USERNAME}@example.com",
                "is_staff": True,
                "is_superuser": False,
            },
        )
        if created:
            # 没给口令就随机生成，只打印一次，不落盘、不进仓库
            password = given_password or secrets.token_urlsafe(12)
            if not given_password:
                generated_password = password
            admin.set_password(password)
            admin.save()
        elif given_password:
            # 账号已存在且显式给了新口令，以显式给的为准
            admin.set_password(given_password)
            admin.save()
        profile, _ = Profile.objects.get_or_create(user=admin)
        profile.role = Profile.Role.LIBRARIAN
        profile.student_id = "LIB0001"
        profile.department = "图书馆"
        profile.max_borrow = 10
        profile.save()

        # 4. 依据进行中的借阅校正可借数量
        for book in Book.objects.all():
            active = book.borrow_records.filter(status=BorrowRecord.Status.BORROWED).count()
            book.available_copies = max(0, book.total_copies - active)
            book.save(update_fields=["available_copies"])

        self.stdout.write(self.style.SUCCESS("初始数据生成完成。"))
        self.stdout.write(f"  分类 {Category.objects.count()} 个，图书 {Book.objects.count()} 种（新增 {created_books}）")
        self.stdout.write(f"  账号 {User.objects.count()} 个，借阅记录 {BorrowRecord.objects.count()} 条")
        if generated_password:
            self.stdout.write(
                self.style.WARNING(f"  管理员 {ADMIN_USERNAME} 的初始口令：{generated_password}")
            )
            self.stdout.write("  这一行只显示一次，请立刻改掉；数据库里存的是哈希，找不回来。")
        elif given_password:
            source = "命令行参数" if arg_password else "环境变量"
            self.stdout.write(f"  管理员 {ADMIN_USERNAME}，口令来自{source}")
        else:
            self.stdout.write(f"  管理员 {ADMIN_USERNAME} 已存在，本次未改动口令")

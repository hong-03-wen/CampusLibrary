"""生成可演示的图书、用户与借阅数据。

用法：
    python manage.py seed_demo
    python manage.py seed_demo --fresh   # 先清空图书/分类/演示用户再生成
"""

from datetime import date, timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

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

READERS = [
    ("reader_demo", "林小满", "2023010101", "计算机学院", "13800000001"),
    ("zhangwei", "张伟", "2023010102", "计算机学院", "13800000002"),
    ("liyan", "李妍", "2023020203", "文学院", "13800000003"),
    ("wanghao", "王浩", "2022030304", "历史学院", "13800000004"),
    ("chenjing", "陈静", "2021040405", "经济管理学院", "13800000005"),
]

# 管理员账号改成自己的，演示和截图都统一用这一套
ADMIN_USERNAME = "hongwen_03"
ADMIN_PASSWORD = "change-me-please"
READER_PASSWORD = "Reader@2026"


class Command(BaseCommand):
    help = "生成演示用户、图书与借阅记录，便于课堂演示与截图。"

    def add_arguments(self, parser):
        parser.add_argument(
            "--fresh",
            action="store_true",
            help="先删除现有图书、分类与演示账号，再重新生成",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options["fresh"]:
            BorrowRecord.objects.all().delete()
            Book.objects.all().delete()
            Category.objects.all().delete()
            User.objects.filter(
                username__in=[u[0] for u in READERS] + [ADMIN_USERNAME]
            ).delete()
            self.stdout.write(self.style.WARNING("已清空图书、分类与演示账号。"))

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

        # 3. 账号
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
            admin.set_password(ADMIN_PASSWORD)
            admin.save()
        profile, _ = Profile.objects.get_or_create(user=admin)
        profile.role = Profile.Role.LIBRARIAN
        profile.student_id = "LIB0001"
        profile.department = "图书馆"
        profile.max_borrow = 10
        profile.save()

        reader_objs = []
        for username, real_name, student_id, department, phone in READERS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "first_name": real_name,
                    "email": f"{username}@example.com",
                },
            )
            if created:
                user.set_password(READER_PASSWORD)
                user.save()
            p, _ = Profile.objects.get_or_create(user=user)
            p.role = Profile.Role.READER
            p.student_id = student_id
            p.department = department
            p.phone = phone
            p.save()
            reader_objs.append(user)

        # 4. 借阅记录：包含已归还、借阅中、逾期三种状态，跨越近六个月
        if BorrowRecord.objects.exists():
            self.stdout.write(self.style.WARNING("已存在借阅记录，跳过记录生成。"))
        else:
            today = timezone.localdate()
            now = timezone.now()
            plans = [
                (0, 0, 150, True), (1, 2, 120, True), (2, 6, 95, True), (3, 9, 60, True),
                (4, 12, 40, True), (0, 1, 25, True), (1, 7, 10, True),
                (2, 0, 18, False), (3, 3, 12, False), (4, 5, 6, False),
                (0, 4, 9, False), (1, 8, 35, False),  # 最后一条已逾期
            ]
            for user_index, book_index, days_ago, returned in plans:
                book = Book.objects.order_by("id")[book_index]
                record = BorrowRecord.objects.create(
                    user=reader_objs[user_index],
                    book=book,
                    borrowed_at=now - timedelta(days=days_ago),
                    due_at=today - timedelta(days=days_ago) + timedelta(days=30),
                    status=BorrowRecord.Status.RETURNED if returned else BorrowRecord.Status.BORROWED,
                    returned_at=now - timedelta(days=days_ago - 5) if returned else None,
                    handled_by=admin,
                )
                record.save()

        # 5. 依据进行中的记录校正可借数量
        for book in Book.objects.all():
            active = book.borrow_records.filter(status=BorrowRecord.Status.BORROWED).count()
            book.available_copies = max(0, book.total_copies - active)
            book.save(update_fields=["available_copies"])

        self.stdout.write(self.style.SUCCESS("演示数据生成完成。"))
        self.stdout.write(f"  分类 {Category.objects.count()} 个，图书 {Book.objects.count()} 种（新增 {created_books}）")
        self.stdout.write(f"  用户 {User.objects.count()} 个，借阅记录 {BorrowRecord.objects.count()} 条")
        self.stdout.write(f"  读者账号 reader_demo / {READER_PASSWORD}")
        self.stdout.write(f"  管理员账号 {ADMIN_USERNAME} / {ADMIN_PASSWORD}")

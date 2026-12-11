"""生成一段演示用的借阅流水。

`seed_demo` 只造分类、图书和管理员，不造借阅记录 —— 那样统计看板上
"近六个月趋势""借阅状态分布""借阅热度 Top 5"三张图会一直是空态。
这个命令专门补这一段：按最近几个月铺一批借阅，含已归还、借阅中、逾期三种
形态，跑完四张图都有形状，适合演示和答辩。

它只碰 `BorrowRecord` 和读者的 `Profile`，不动图书、分类与管理员；跑完会按
进行中的记录重新校正 `available_copies`，保证"在借数 + 可借数 = 馆藏总量"。

用法：
    python manage.py seed_borrows
    python manage.py seed_borrows --records 80 --months 8
    python manage.py seed_borrows --fresh        # 先清空现有借阅记录再生成
"""

import random
from datetime import datetime, time, timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import Profile
from library.models import Book, BorrowRecord

DEMO_READER_PASSWORD = "reader@123"
DEMO_STUDENT_ID_BASE = 20260001
DEPARTMENTS = ["信息工程学院", "文学院", "经济管理学院", "外国语学院", "机械工程学院"]


class Command(BaseCommand):
    help = "生成近几个月的演示借阅记录，让统计看板有数据。"

    def add_arguments(self, parser):
        parser.add_argument("--months", type=int, default=6, help="铺满最近几个月，默认 6")
        parser.add_argument(
            "--records",
            type=int,
            default=48,
            help="总共生成多少条借阅记录，默认 48（按月份均摊）",
        )
        parser.add_argument(
            "--readers",
            type=int,
            default=6,
            help="读者不够时补几个演示读者，默认补到 6 个",
        )
        parser.add_argument(
            "--fresh",
            action="store_true",
            help="先清空现有借阅记录，并把可借数量重置为馆藏总量",
        )
        parser.add_argument(
            "--seed",
            type=int,
            default=20261211,
            help="随机种子，固定后每次生成的结果一致，默认 20261211",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        rng = random.Random(options["seed"])
        months = max(1, options["months"])
        total = max(1, options["records"])

        if options["fresh"]:
            removed = BorrowRecord.objects.count()
            BorrowRecord.objects.all().delete()
            for book in Book.objects.all():
                book.available_copies = book.total_copies
                book.save(update_fields=["available_copies"])
            self.stdout.write(self.style.WARNING(f"已清空 {removed} 条借阅记录，库存已复位。"))

        books = list(Book.objects.filter(total_copies__gt=0))
        if not books:
            self.stdout.write(self.style.ERROR("馆藏是空的，先跑 seed_demo。"))
            return

        readers, created_readers = self._ensure_readers(options["readers"], rng)
        librarian = User.objects.filter(is_staff=True).order_by("id").first()

        # 前几本书更热一点，Top 5 才有层次，不会五根柱子一样高；
        # 先打乱顺序，免得热门永远是"最后入库的那几本"
        rng.shuffle(books)
        weights = [max(1.0, 6.0 - i * 0.55) for i in range(len(books))]

        active_slots = {book.pk: book.available_copies for book in books}
        active_pairs = set(
            BorrowRecord.objects.filter(status=BorrowRecord.Status.BORROWED).values_list(
                "user_id", "book_id"
            )
        )

        month_starts = self._month_starts(months)
        per_month = self._split(total, len(month_starts), rng)
        today = timezone.localdate()
        now = timezone.now()

        records = []
        stat = {"returned": 0, "borrowed": 0, "overdue": 0}

        for month, count in zip(month_starts, per_month):
            last_day = self._month_last_day(month)
            start_day = month
            end_day = min(last_day, today) if month.year == today.year and month.month == today.month else last_day

            for _ in range(count):
                book = rng.choices(books, weights=weights[: len(books)])[0]
                reader = rng.choice(readers)
                day = rng.randint(start_day.day, end_day.day)
                borrowed_at = timezone.make_aware(
                    datetime.combine(month.replace(day=day), time(rng.randint(8, 20), rng.randint(0, 59)))
                )
                if borrowed_at > now:
                    borrowed_at = now - timedelta(hours=rng.randint(1, 9))

                due_at = borrowed_at.date() + timedelta(days=settings.BORROW_DAYS)
                elapsed = (now.date() - borrowed_at.date()).days

                # 借期过了的，只能"已归还"或"逾期未还"；没过的，多数已提前还掉。
                # 逾期放宽到借期后 90 天，现实里长期不还的书确实存在，饼图三块也才都有肉
                if elapsed > settings.BORROW_DAYS:
                    overdue = rng.random() < 0.30 and elapsed < settings.BORROW_DAYS + 90
                    closing = not overdue
                else:
                    overdue = False
                    closing = rng.random() < 0.45

                if closing:
                    span = max(1, min(elapsed, settings.BORROW_DAYS + 6))
                    returned_at = borrowed_at + timedelta(days=rng.randint(1, span))
                    if returned_at > now:
                        returned_at = now
                    status = BorrowRecord.Status.RETURNED
                    stat["returned"] += 1
                else:
                    # 未归还的要占住一个复本；没有余量就当场还掉，别写出超借的数据
                    pair = (reader.pk, book.pk)
                    if active_slots.get(book.pk, 0) <= 0 or pair in active_pairs:
                        returned_at = borrowed_at + timedelta(days=max(1, min(elapsed, settings.BORROW_DAYS)))
                        status = BorrowRecord.Status.RETURNED
                        stat["returned"] += 1
                    else:
                        returned_at = None
                        active_slots[book.pk] -= 1
                        active_pairs.add(pair)
                        status = BorrowRecord.Status.BORROWED
                        stat["overdue" if due_at < today else "borrowed"] += 1

                records.append(
                    BorrowRecord(
                        user=reader,
                        book=book,
                        borrowed_at=borrowed_at,
                        due_at=due_at,
                        returned_at=returned_at,
                        status=status,
                        handled_by=librarian,
                    )
                )

        BorrowRecord.objects.bulk_create(records, batch_size=100)

        # 按进行中的记录校正可借数量，避免"在借 3 本、可借 5 本、总量 6 本"这种对不上
        for book in Book.objects.all():
            active = book.borrow_records.filter(status=BorrowRecord.Status.BORROWED).count()
            book.available_copies = max(0, book.total_copies - active)
            book.save(update_fields=["available_copies"])

        self.stdout.write(self.style.SUCCESS("演示借阅记录生成完成。"))
        self.stdout.write(
            f"  新增 {len(records)} 条：借阅中 {stat['borrowed']}、已逾期 {stat['overdue']}、"
            f"已归还 {stat['returned']}"
        )
        if created_readers:
            self.stdout.write(
                f"  新建演示读者 {created_readers} 个（demo_reader_01…），密码都是 {DEMO_READER_PASSWORD}"
            )
        self.stdout.write(f"  借阅记录合计 {BorrowRecord.objects.count()} 条")
        self.stdout.write(f"  借期 {settings.BORROW_DAYS} 天，覆盖最近 {len(month_starts)} 个月")

    def _ensure_readers(self, target, rng):
        """读者不够就补几个，够则原样返回。"""
        readers = list(User.objects.filter(profile__role=Profile.Role.READER, is_active=True))
        created = 0
        index = 1
        while len(readers) < target:
            username = f"demo_reader_{index:02d}"
            index += 1
            if User.objects.filter(username=username).exists():
                continue
            user = User.objects.create_user(
                username=username,
                password=DEMO_READER_PASSWORD,
                first_name=f"演示读者{index - 1}",
                email=f"{username}@example.com",
            )
            profile = user.profile
            profile.student_id = str(DEMO_STUDENT_ID_BASE + len(readers))
            profile.department = rng.choice(DEPARTMENTS)
            profile.max_borrow = 5
            profile.save()
            readers.append(user)
            created += 1
        return readers, created

    def _month_starts(self, count):
        """最近 count 个月的每月 1 号，含当月。"""
        first = timezone.localdate().replace(day=1)
        months = [first]
        for _ in range(count - 1):
            months.insert(0, (months[0] - timedelta(days=1)).replace(day=1))
        return months

    def _month_last_day(self, month):
        next_month = (month.replace(day=28) + timedelta(days=4)).replace(day=1)
        return next_month - timedelta(days=1)

    def _split(self, total, buckets, rng):
        """把总数按随机权重摊到每个月：每月不等高，趋势线才有起伏。"""
        weights = [rng.uniform(0.65, 1.35) for _ in range(buckets)]
        scale = total / sum(weights)
        counts = [max(2, round(w * scale)) for w in weights]

        # 四舍五入会让总数漂移，把差额还回到月份上
        diff = total - sum(counts)
        while diff:
            i = rng.randrange(buckets)
            if diff > 0 or counts[i] > 2:
                counts[i] += 1 if diff > 0 else -1
                diff += -1 if diff > 0 else 1
        return counts

"""图书、借还与权限的自动化测试。"""

from datetime import timedelta
from io import StringIO

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Profile

from .hero import SCENES
from .models import Book, BorrowRecord, Category
from .services import BorrowError, borrow_book, return_book


class BaseLibraryTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(name="计算机", description="技术类")
        cls.book = Book.objects.create(
            title="Python 编程",
            author="Eric",
            isbn="9780000000001",
            category=cls.category,
            total_copies=2,
            available_copies=2,
        )
        cls.reader = User.objects.create_user("reader1", password="Reader@2026")
        cls.reader2 = User.objects.create_user("reader2", password="Reader@2026")
        cls.librarian = User.objects.create_user("lib1", password="Lib@202600", is_staff=True)
        profile = cls.librarian.profile
        profile.role = Profile.Role.LIBRARIAN
        profile.save()


class ModelTests(BaseLibraryTest):
    def test_book_str_and_status(self):
        self.assertEqual(str(self.book), "Python 编程 / Eric")
        self.assertTrue(self.book.is_available)
        self.assertEqual(self.book.status_label, "可借阅")

    def test_profile_created_for_new_user(self):
        self.assertTrue(hasattr(self.reader, "profile"))
        self.assertEqual(self.reader.profile.role, Profile.Role.READER)

    def test_record_overdue_property(self):
        record = BorrowRecord.objects.create(
            user=self.reader,
            book=self.book,
            due_at=timezone.localdate() - timedelta(days=3),
        )
        self.assertTrue(record.is_overdue)
        self.assertEqual(record.overdue_days, 3)


class BorrowServiceTests(BaseLibraryTest):
    def test_borrow_decreases_available_copies(self):
        record = borrow_book(self.reader, self.book)
        self.book.refresh_from_db()
        self.assertEqual(self.book.available_copies, 1)
        self.assertEqual(record.status, BorrowRecord.Status.BORROWED)
        self.assertEqual(record.due_at, timezone.localdate() + timedelta(days=30))

    def test_borrow_same_book_twice_rejected(self):
        borrow_book(self.reader, self.book)
        with self.assertRaises(BorrowError):
            borrow_book(self.reader, self.book)

    def test_borrow_without_copies_rejected(self):
        self.book.available_copies = 0
        self.book.save()
        with self.assertRaises(BorrowError):
            borrow_book(self.reader, self.book)

    def test_borrow_limit_enforced(self):
        self.reader.profile.max_borrow = 1
        self.reader.profile.save()
        book2 = Book.objects.create(
            title="第二本书", author="A", isbn="9780000000002",
            category=self.category, total_copies=1, available_copies=1,
        )
        borrow_book(self.reader, self.book)
        with self.assertRaises(BorrowError):
            borrow_book(self.reader, book2)

    def test_return_restores_copies_and_status(self):
        record = borrow_book(self.reader, self.book)
        returned = return_book(record)
        self.book.refresh_from_db()
        self.assertEqual(self.book.available_copies, 2)
        self.assertEqual(returned.status, BorrowRecord.Status.RETURNED)
        self.assertIsNotNone(returned.returned_at)

    def test_return_twice_rejected(self):
        record = borrow_book(self.reader, self.book)
        return_book(record)
        with self.assertRaises(BorrowError):
            return_book(record)


class BorrowViewTests(BaseLibraryTest):
    def test_anonymous_borrow_redirects_to_login(self):
        response = self.client.post(reverse("library:borrow", args=[self.book.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_reader_can_borrow_via_view(self):
        self.client.login(username="reader1", password="Reader@2026")
        response = self.client.post(
            reverse("library:borrow", args=[self.book.pk]), follow=True
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(BorrowRecord.objects.filter(user=self.reader).count(), 1)

    def test_reader_cannot_return_others_record(self):
        record = borrow_book(self.reader, self.book)
        self.client.login(username="reader2", password="Reader@2026")
        response = self.client.post(reverse("library:return", args=[record.pk]))
        self.assertEqual(response.status_code, 403)

    def test_get_request_cannot_borrow(self):
        self.client.login(username="reader1", password="Reader@2026")
        response = self.client.get(reverse("library:borrow", args=[self.book.pk]))
        self.assertEqual(response.status_code, 405)


class PermissionTests(BaseLibraryTest):
    def test_reader_cannot_open_manage_books(self):
        self.client.login(username="reader1", password="Reader@2026")
        response = self.client.get(reverse("library:manage_books"))
        self.assertEqual(response.status_code, 403)

    def test_librarian_can_open_manage_books(self):
        self.client.login(username="lib1", password="Lib@202600")
        response = self.client.get(reverse("library:manage_books"))
        self.assertEqual(response.status_code, 200)

    def test_reader_cannot_export(self):
        self.client.login(username="reader1", password="Reader@2026")
        response = self.client.get(reverse("analytics:export_books"))
        self.assertEqual(response.status_code, 403)

    def test_librarian_export_returns_xlsx(self):
        self.client.login(username="lib1", password="Lib@202600")
        response = self.client.get(reverse("analytics:export_books"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("spreadsheet", response["Content-Type"])
        self.assertTrue(response.content.startswith(b"PK"))

    def test_manual_borrow_page_renders(self):
        self.client.login(username="lib1", password="Lib@202600")
        response = self.client.get(reverse("library:manual_borrow"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "登记借书")

    def test_librarian_can_register_borrow_for_reader(self):
        self.client.login(username="lib1", password="Lib@202600")
        response = self.client.post(
            reverse("library:manual_borrow"),
            {"user": self.reader.pk, "book": self.book.pk, "note": "柜台办理"},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        record = BorrowRecord.objects.get(user=self.reader, book=self.book)
        self.assertEqual(record.handled_by, self.librarian)
        self.assertEqual(record.note, "柜台办理")


class ListViewTests(BaseLibraryTest):
    def test_search_matches_title(self):
        response = self.client.get(reverse("library:book_list"), {"q": "Python"})
        self.assertContains(response, "Python 编程")

    def test_search_no_result(self):
        response = self.client.get(reverse("library:book_list"), {"q": "不存在的书名"})
        self.assertNotContains(response, "Python 编程")
        self.assertContains(response, "没有找到匹配的图书")

    def test_available_filter_excludes_empty_stock(self):
        self.book.available_copies = 0
        self.book.save()
        response = self.client.get(reverse("library:book_list"), {"available": "1"})
        self.assertNotContains(response, "Python 编程")

    def test_my_borrows_only_shows_own_records(self):
        borrow_book(self.reader, self.book)
        self.client.login(username="reader2", password="Reader@2026")
        response = self.client.get(reverse("library:my_borrows"))
        self.assertNotContains(response, "Python 编程")

    def test_home_page_renders(self):
        response = self.client.get(reverse("library:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "校园图书借阅平台")

    def test_guest_home_uses_landing_page(self):
        """未登录访客看到的是入口页，不是工作台。"""
        response = self.client.get(reverse("library:home"))
        self.assertTemplateUsed(response, "landing.html")

    def test_landing_scene_comes_from_library(self):
        """入口页的图和诗必须来自场景库，不能是模板里写死的一句。"""
        response = self.client.get(reverse("library:home"))
        hero = response.context["hero"]
        titles = {line[0] for scene in SCENES for line in scene["lines"]}
        self.assertIn(hero["title"], titles)
        self.assertTrue(hero["image"].startswith("/static/img/scenes/"))
        self.assertContains(response, hero["title"])

    def test_landing_changes_on_next_visit(self):
        """连着访问两次，景或诗至少换一样。"""
        first = self.client.get(reverse("library:home")).context["hero"]
        second = self.client.get(reverse("library:home")).context["hero"]
        self.assertNotEqual(
            (first["title"], first["image"]),
            (second["title"], second["image"]),
        )

    def test_logged_in_home_uses_workbench(self):
        """登录后回首页应该直接进工作台布局。"""
        self.client.login(username="reader1", password="Reader@2026")
        response = self.client.get(reverse("library:home"))
        self.assertTemplateUsed(response, "home.html")


class SeedBorrowsTests(BaseLibraryTest):
    """演示借阅流水：造出来的数据要自洽，不能出现超借。"""

    def _run(self, **kwargs):
        call_command("seed_borrows", stdout=StringIO(), **kwargs)

    def test_command_creates_records_and_keeps_stock_consistent(self):
        self._run(records=12, months=3)

        self.assertEqual(BorrowRecord.objects.count(), 12)
        for book in Book.objects.all():
            active = book.borrow_records.filter(status=BorrowRecord.Status.BORROWED).count()
            self.assertEqual(book.available_copies, book.total_copies - active)
            self.assertGreaterEqual(book.available_copies, 0)

        # 同一读者同一本书只能有一条进行中的记录
        pairs = list(
            BorrowRecord.objects.filter(status=BorrowRecord.Status.BORROWED).values_list(
                "user_id", "book_id"
            )
        )
        self.assertEqual(len(pairs), len(set(pairs)))

    def test_records_land_in_recent_months(self):
        self._run(records=12, months=3)
        earliest = timezone.localdate().replace(day=1)
        for _ in range(2):
            earliest = (earliest - timedelta(days=1)).replace(day=1)
        self.assertFalse(BorrowRecord.objects.filter(borrowed_at__date__lt=earliest).exists())

    def test_fresh_clears_previous_records(self):
        self._run(records=6, months=2)
        self._run(records=4, months=2, fresh=True)
        self.assertEqual(BorrowRecord.objects.count(), 4)

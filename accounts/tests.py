"""账号与角色相关测试。"""

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Profile


class RegisterTests(TestCase):
    def test_register_creates_user_and_profile(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "newreader",
                "first_name": "新读者",
                "email": "new@example.com",
                "student_id": "2023999",
                "department": "计算机学院",
                "phone": "13900000000",
                "password1": "Str0ngPass!2026",
                "password2": "Str0ngPass!2026",
            },
        )
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(username="newreader")
        self.assertEqual(user.profile.student_id, "2023999")
        self.assertEqual(user.profile.role, Profile.Role.READER)

    def test_duplicate_email_rejected(self):
        User.objects.create_user("a", email="dup@example.com", password="Str0ngPass!2026")
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "b",
                "first_name": "B",
                "email": "dup@example.com",
                "password1": "Str0ngPass!2026",
                "password2": "Str0ngPass!2026",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFormError(response.context["form"], "email", "该邮箱已被注册。")

    def test_weak_password_rejected(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "weakuser",
                "first_name": "弱密码",
                "email": "weak@example.com",
                "password1": "12345678",
                "password2": "12345678",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="weakuser").exists())


class RoleViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.reader = User.objects.create_user("r1", password="Reader@2026")
        cls.librarian = User.objects.create_user(
            "lib", password="Lib@202600", is_staff=True
        )
        cls.other = User.objects.create_user("r2", password="Reader@2026")

    def test_dashboard_redirects_reader_to_my_borrows(self):
        self.client.login(username="r1", password="Reader@2026")
        response = self.client.get(reverse("accounts:dashboard"))
        self.assertRedirects(response, reverse("library:my_borrows"))

    def test_dashboard_redirects_librarian_to_analytics(self):
        self.client.login(username="lib", password="Lib@202600")
        response = self.client.get(reverse("accounts:dashboard"))
        self.assertRedirects(response, reverse("analytics:dashboard"))

    def test_reader_cannot_view_user_list(self):
        self.client.login(username="r1", password="Reader@2026")
        response = self.client.get(reverse("accounts:user_list"))
        self.assertEqual(response.status_code, 403)

    def test_librarian_can_toggle_reader_role(self):
        self.client.login(username="lib", password="Lib@202600")
        response = self.client.post(reverse("accounts:toggle_role", args=[self.other.pk]))
        self.assertEqual(response.status_code, 302)
        self.other.refresh_from_db()
        self.assertEqual(self.other.profile.role, Profile.Role.LIBRARIAN)
        self.assertTrue(self.other.is_staff)

    def test_cannot_change_own_role(self):
        self.client.login(username="lib", password="Lib@202600")
        self.client.post(reverse("accounts:toggle_role", args=[self.librarian.pk]))
        self.librarian.refresh_from_db()
        self.assertEqual(self.librarian.profile.role, Profile.Role.LIBRARIAN)

    def test_profile_page_requires_login(self):
        response = self.client.get(reverse("accounts:profile"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

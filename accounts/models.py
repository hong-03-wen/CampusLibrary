"""用户扩展信息：角色、学号、联系方式。"""

from django.conf import settings
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver


class Profile(models.Model):
    """与 Django 内置 User 一对一，存放业务需要的扩展字段。"""

    class Role(models.TextChoices):
        READER = "reader", "读者"
        LIBRARIAN = "librarian", "图书管理员"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
        verbose_name="用户",
    )
    role = models.CharField("角色", max_length=20, choices=Role.choices, default=Role.READER)
    student_id = models.CharField("学号/工号", max_length=20, blank=True)
    department = models.CharField("院系/部门", max_length=50, blank=True)
    phone = models.CharField("联系电话", max_length=20, blank=True)
    max_borrow = models.PositiveSmallIntegerField("可借数量", default=5)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        verbose_name = "用户资料"
        verbose_name_plural = "用户资料"

    def __str__(self) -> str:
        return f"{self.user.username}（{self.get_role_display()}）"

    @property
    def is_librarian(self) -> bool:
        return self.role == self.Role.LIBRARIAN or self.user.is_staff or self.user.is_superuser


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def ensure_profile(sender, instance, created, **kwargs):
    """新用户自动建资料；后台创建的 staff 用户自动设为管理员角色。"""
    if created:
        Profile.objects.create(
            user=instance,
            role=Profile.Role.LIBRARIAN if instance.is_staff else Profile.Role.READER,
        )
    else:
        Profile.objects.get_or_create(user=instance)

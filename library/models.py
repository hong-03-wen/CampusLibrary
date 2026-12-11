"""图书、分类与借阅记录模型。"""

from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone


class Category(models.Model):
    """图书分类，例如计算机、文学、历史。"""

    name = models.CharField("分类名称", max_length=50, unique=True)
    description = models.CharField("分类说明", max_length=200, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        verbose_name = "图书分类"
        verbose_name_plural = "图书分类"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def get_absolute_url(self) -> str:
        return reverse("library:book_list") + f"?category={self.pk}"


class Book(models.Model):
    """图书主数据。available_copies 随借还实时变化。"""

    title = models.CharField("书名", max_length=120)
    author = models.CharField("作者", max_length=80)
    isbn = models.CharField("ISBN", max_length=20, unique=True)
    publisher = models.CharField("出版社", max_length=80, blank=True)
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="books",
        verbose_name="分类",
    )
    description = models.TextField("内容简介", blank=True)
    cover = models.ImageField("封面", upload_to="covers/%Y/%m/", blank=True, null=True)
    total_copies = models.PositiveIntegerField("馆藏总量", default=1, validators=[MinValueValidator(1)])
    available_copies = models.PositiveIntegerField("可借数量", default=1)
    shelf_location = models.CharField("馆藏位置", max_length=50, blank=True)
    published_date = models.DateField("出版日期", blank=True, null=True)
    created_at = models.DateTimeField("入库时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        verbose_name = "图书"
        verbose_name_plural = "图书"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["title"]), models.Index(fields=["author"])]

    def __str__(self) -> str:
        return f"{self.title} / {self.author}"

    def get_absolute_url(self) -> str:
        return reverse("library:book_detail", args=[self.pk])

    def clean(self) -> None:
        if self.available_copies > self.total_copies:
            raise ValidationError({"available_copies": "可借数量不能大于馆藏总量。"})

    @property
    def is_available(self) -> bool:
        return self.available_copies > 0

    @property
    def cover_url(self) -> str:
        """封面地址：优先用后台上传的图，其次用 static/covers/<ISBN>.jpg。

        预置馆藏的封面跟着代码走，不占 media 空间，换一台机器部署也能直接显示。
        """
        if self.cover:
            return self.cover.url
        if self.isbn:
            rel_path = f"covers/{self.isbn}.jpg"
            if (Path(settings.BASE_DIR) / "static" / rel_path).exists():
                return static(rel_path)
        return ""

    @property
    def borrow_count(self) -> int:
        return self.borrow_records.count()

    @property
    def status_label(self) -> str:
        return "可借阅" if self.is_available else "已借完"


class BorrowRecord(models.Model):
    """借阅记录：一条记录对应一次借出到归还的完整生命周期。"""

    class Status(models.TextChoices):
        BORROWED = "borrowed", "借阅中"
        RETURNED = "returned", "已归还"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="borrow_records",
        verbose_name="借阅人",
    )
    book = models.ForeignKey(
        Book,
        on_delete=models.CASCADE,
        related_name="borrow_records",
        verbose_name="图书",
    )
    borrowed_at = models.DateTimeField("借出时间", default=timezone.now)
    due_at = models.DateField("应还日期")
    returned_at = models.DateTimeField("归还时间", blank=True, null=True)
    status = models.CharField(
        "状态", max_length=20, choices=Status.choices, default=Status.BORROWED
    )
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="handled_records",
        verbose_name="经办人",
        blank=True,
        null=True,
    )
    note = models.CharField("备注", max_length=200, blank=True)

    class Meta:
        verbose_name = "借阅记录"
        verbose_name_plural = "借阅记录"
        ordering = ["-borrowed_at"]
        constraints = [
            # 同一用户对同一本书只能有一条进行中的记录
            models.UniqueConstraint(
                fields=["user", "book"],
                condition=Q(status="borrowed"),
                name="unique_active_borrow",
            )
        ]

    def __str__(self) -> str:
        return f"{self.user.username} 借《{self.book.title}》"

    def save(self, *args, **kwargs):
        if not self.due_at:
            self.due_at = timezone.localdate() + timedelta(days=settings.BORROW_DAYS)
        super().save(*args, **kwargs)

    @property
    def is_overdue(self) -> bool:
        """未归还且已过应还日期即视为逾期。"""
        return self.status == self.Status.BORROWED and self.due_at < timezone.localdate()

    @property
    def days_left(self) -> int:
        """剩余天数，负数表示已逾期天数。"""
        return (self.due_at - timezone.localdate()).days

    @property
    def overdue_days(self) -> int:
        """已逾期天数，未逾期返回 0。"""
        return max(0, -self.days_left)

    @property
    def status_badge(self) -> str:
        if self.status == self.Status.RETURNED:
            return "已归还"
        return "已逾期" if self.is_overdue else "借阅中"

    @property
    def status_css(self) -> str:
        if self.status == self.Status.RETURNED:
            return "secondary"
        return "danger" if self.is_overdue else "success"

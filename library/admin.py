"""Django 自带后台的注册配置（作为站点后台的补充）。"""

from django.contrib import admin
from django.utils.html import format_html

from .models import Book, BorrowRecord, Category


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "description", "book_total", "created_at")
    search_fields = ("name",)

    @admin.display(description="图书数量")
    def book_total(self, obj):
        return obj.books.count()


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = (
        "title", "author", "category", "isbn",
        "total_copies", "available_copies", "status_tag", "updated_at",
    )
    list_filter = ("category", "created_at")
    search_fields = ("title", "author", "isbn", "publisher")
    list_editable = ("total_copies", "available_copies")
    readonly_fields = ("created_at", "updated_at")
    date_hierarchy = "created_at"

    @admin.display(description="状态")
    def status_tag(self, obj):
        color = "#1b7f5a" if obj.is_available else "#b3261e"
        return format_html('<span style="color:{};font-weight:600">{}</span>', color, obj.status_label)


@admin.register(BorrowRecord)
class BorrowRecordAdmin(admin.ModelAdmin):
    list_display = (
        "user", "book", "borrowed_at", "due_at", "status", "overdue_tag", "handled_by",
    )
    list_filter = ("status", "borrowed_at", "due_at")
    search_fields = ("user__username", "book__title")
    autocomplete_fields = ("book",)
    readonly_fields = ("borrowed_at", "returned_at")
    date_hierarchy = "borrowed_at"

    @admin.display(description="逾期")
    def overdue_tag(self, obj):
        if obj.is_overdue:
            return format_html('<span style="color:#b3261e">逾期 {} 天</span>', -obj.days_left)
        return "—"

"""模板上下文：导航栏需要的借阅数量与角色标记。"""

from django.utils import timezone

from accounts.permissions import is_librarian

from .models import BorrowRecord


def library_stats(request):
    """仅对已登录用户查询，避免匿名访问产生额外开销。"""
    if not request.user.is_authenticated:
        return {"nav_is_librarian": False}

    records = BorrowRecord.objects.filter(user=request.user, status=BorrowRecord.Status.BORROWED)
    return {
        "nav_active_borrows": records.count(),
        "nav_overdue_borrows": records.filter(due_at__lt=timezone.localdate()).count(),
        "nav_is_librarian": is_librarian(request.user),
    }

"""角色权限工具：把“是否图书管理员”的判断集中到一处。"""

from functools import wraps

from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied


def is_librarian(user) -> bool:
    """管理员判定：is_staff / is_superuser，或资料角色为 librarian。"""
    if not user.is_authenticated:
        return False
    if user.is_staff or user.is_superuser:
        return True
    profile = getattr(user, "profile", None)
    return bool(profile and profile.role == "librarian")


def librarian_required(view_func):
    """函数视图装饰器：未登录跳登录页，非管理员返回 403。"""

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            from django.contrib.auth.views import redirect_to_login

            return redirect_to_login(request.get_full_path())
        if not is_librarian(request.user):
            raise PermissionDenied("仅图书管理员可以执行该操作。")
        return view_func(request, *args, **kwargs)

    return _wrapped


class LibrarianRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """类视图混入：登录 + 管理员双重校验。"""

    def test_func(self) -> bool:
        return is_librarian(self.request.user)

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            raise PermissionDenied("仅图书管理员可以访问该页面。")
        return super().handle_no_permission()

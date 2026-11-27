"""注册、登录后分流、个人资料与用户管理。"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import ProfileForm, RegisterForm
from .models import Profile
from .permissions import is_librarian


def register(request):
    """读者自助注册；管理员账号由后台或演示数据命令创建。"""
    if request.user.is_authenticated:
        return redirect("accounts:dashboard")

    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "注册成功，请使用新账号登录。")
        return redirect("accounts:login")
    return render(request, "accounts/register.html", {"form": form})


@login_required
def dashboard(request):
    """按角色分流：管理员进统计后台，读者进我的借阅。"""
    if is_librarian(request.user):
        return redirect("analytics:dashboard")
    return redirect("library:my_borrows")


@login_required
def profile(request):
    profile_obj, _ = Profile.objects.get_or_create(user=request.user)
    records = request.user.borrow_records.select_related("book")
    context = {
        "profile": profile_obj,
        "total_borrowed": records.count(),
        "active_borrowed": records.filter(status="borrowed").count(),
        "returned_count": records.filter(status="returned").count(),
    }
    return render(request, "accounts/profile.html", context)


@login_required
def profile_edit(request):
    profile_obj, _ = Profile.objects.get_or_create(user=request.user)
    form = ProfileForm(request.POST or None, instance=profile_obj)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "个人资料已保存。")
        return redirect("accounts:profile")
    return render(request, "accounts/profile_edit.html", {"form": form})


@login_required
def user_list(request):
    """管理员查看用户，并可在读者/管理员之间切换角色。"""
    if not is_librarian(request.user):
        raise PermissionDenied("仅图书管理员可以管理用户。")

    keyword = request.GET.get("q", "").strip()
    users = (
        User.objects.select_related("profile")
        .annotate(
            active_borrows=Count(
                "borrow_records", filter=Q(borrow_records__status="borrowed")
            )
        )
        .order_by("-date_joined")
    )
    if keyword:
        users = users.filter(
            Q(username__icontains=keyword)
            | Q(first_name__icontains=keyword)
            | Q(email__icontains=keyword)
        )

    context = {
        "users": users,
        "keyword": keyword,
        "reader_count": Profile.objects.filter(role=Profile.Role.READER).count(),
        "librarian_count": Profile.objects.filter(role=Profile.Role.LIBRARIAN).count(),
    }
    return render(request, "accounts/user_list.html", context)


@login_required
@require_POST
def toggle_role(request, pk):
    """切换角色；禁止修改自己与超级管理员，避免把自己锁在门外。"""
    if not is_librarian(request.user):
        raise PermissionDenied("仅图书管理员可以调整角色。")

    target = get_object_or_404(User.objects.select_related("profile"), pk=pk)
    if target == request.user:
        messages.error(request, "不能修改自己的角色。")
        return redirect("accounts:user_list")
    if target.is_superuser:
        messages.error(request, "超级管理员角色不可在此修改。")
        return redirect("accounts:user_list")

    profile_obj, _ = Profile.objects.get_or_create(user=target)
    if profile_obj.role == Profile.Role.LIBRARIAN:
        profile_obj.role = Profile.Role.READER
        target.is_staff = False
        messages.success(request, f"{target.username} 已调整为读者。")
    else:
        profile_obj.role = Profile.Role.LIBRARIAN
        target.is_staff = True
        messages.success(request, f"{target.username} 已调整为图书管理员。")
    profile_obj.save(update_fields=["role", "updated_at"])
    target.save(update_fields=["is_staff"])
    return redirect("accounts:user_list")

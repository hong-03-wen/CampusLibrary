"""账号后台配置：把 Profile 内联到用户编辑页。"""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User

from .models import Profile


class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False
    verbose_name = "借阅资料"
    verbose_name_plural = "借阅资料"
    fk_name = "user"


class UserAdmin(BaseUserAdmin):
    inlines = (ProfileInline,)
    list_display = ("username", "get_full_name", "email", "role_display", "is_staff", "is_active")

    @admin.display(description="角色")
    def role_display(self, obj):
        profile = getattr(obj, "profile", None)
        return profile.get_role_display() if profile else "—"


admin.site.unregister(User)
admin.site.register(User, UserAdmin)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "student_id", "department", "max_borrow", "updated_at")
    list_filter = ("role", "department")
    search_fields = ("user__username", "user__first_name", "student_id")

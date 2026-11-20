"""账号相关表单：注册与资料编辑。"""

from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from .models import Profile

INPUT = "form-control"


class LoginForm(AuthenticationForm):
    """登录表单：统一套用 Bootstrap 样式与中文占位提示。"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({"class": INPUT, "placeholder": field.label})


class RegisterForm(UserCreationForm):
    """在 Django 内置注册表单上增加姓名、学号等字段。"""

    first_name = forms.CharField(label="姓名", max_length=30)
    email = forms.EmailField(label="邮箱", required=True)
    student_id = forms.CharField(label="学号/工号", max_length=20, required=False)
    department = forms.CharField(label="院系/部门", max_length=50, required=False)
    phone = forms.CharField(label="联系电话", max_length=20, required=False)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "email")

    # 让姓名、学号排在密码之前，符合填写习惯
    field_order = [
        "username", "first_name", "email", "student_id",
        "department", "phone", "password1", "password2",
    ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            css = "form-check-input" if isinstance(field.widget, forms.CheckboxInput) else INPUT
            field.widget.attrs.update({"class": css, "placeholder": field.label})
        self.fields["username"].help_text = "用于登录，建议使用学号，仅限字母、数字和 @/./+/-/_"
        self.fields["password1"].help_text = "至少 8 位，不能是纯数字或常见弱口令"
        self.fields["password2"].help_text = "请再次输入相同密码"

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("该邮箱已被注册。")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.first_name = self.cleaned_data["first_name"]
        if commit:
            user.save()
            profile = user.profile
            profile.student_id = self.cleaned_data.get("student_id", "")
            profile.department = self.cleaned_data.get("department", "")
            profile.phone = self.cleaned_data.get("phone", "")
            profile.save()
        return user


class ProfileForm(forms.ModelForm):
    """允许用户修改姓名、邮箱与联系方式；角色与借阅额度不在此处开放。"""

    first_name = forms.CharField(label="姓名", max_length=30, required=False)
    email = forms.EmailField(label="邮箱", required=True)

    class Meta:
        model = Profile
        fields = ("first_name", "email", "student_id", "department", "phone")
        widgets = {
            "student_id": forms.TextInput(attrs={"class": INPUT}),
            "department": forms.TextInput(attrs={"class": INPUT}),
            "phone": forms.TextInput(attrs={"class": INPUT}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields["first_name"].initial = self.instance.user.first_name
            self.fields["email"].initial = self.instance.user.email
        self.fields["first_name"].widget.attrs.update({"class": INPUT})
        self.fields["email"].widget.attrs.update({"class": INPUT})

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        exists = (
            User.objects.filter(email__iexact=email)
            .exclude(pk=self.instance.user_id)
            .exists()
        )
        if exists:
            raise forms.ValidationError("该邮箱已被其他账号使用。")
        return email

    def save(self, commit=True):
        profile = super().save(commit=commit)
        if commit:
            user = profile.user
            user.first_name = self.cleaned_data["first_name"]
            user.email = self.cleaned_data["email"]
            user.save(update_fields=["first_name", "email"])
        return profile

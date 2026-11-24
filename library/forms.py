"""图书与借阅相关表单。"""

from django import forms
from django.contrib.auth.models import User

from .models import Book, Category

BASE_INPUT = "form-control"


class BookForm(forms.ModelForm):
    class Meta:
        model = Book
        fields = (
            "title", "author", "isbn", "publisher", "category",
            "description", "cover", "total_copies", "available_copies",
            "shelf_location", "published_date",
        )
        widgets = {
            "title": forms.TextInput(attrs={"class": BASE_INPUT}),
            "author": forms.TextInput(attrs={"class": BASE_INPUT}),
            "isbn": forms.TextInput(attrs={"class": BASE_INPUT}),
            "publisher": forms.TextInput(attrs={"class": BASE_INPUT}),
            "category": forms.Select(attrs={"class": "form-select"}),
            "description": forms.Textarea(attrs={"class": BASE_INPUT, "rows": 4}),
            "cover": forms.ClearableFileInput(attrs={"class": BASE_INPUT}),
            "total_copies": forms.NumberInput(attrs={"class": BASE_INPUT, "min": 1}),
            "available_copies": forms.NumberInput(attrs={"class": BASE_INPUT, "min": 0}),
            "shelf_location": forms.TextInput(attrs={"class": BASE_INPUT}),
            "published_date": forms.DateInput(attrs={"class": BASE_INPUT, "type": "date"}),
        }

    def clean(self):
        cleaned = super().clean()
        total = cleaned.get("total_copies")
        available = cleaned.get("available_copies")
        if total is not None and available is not None and available > total:
            self.add_error("available_copies", "可借数量不能大于馆藏总量。")
        return cleaned

    def save(self, commit=True):
        book = super().save(commit=False)
        if book._state.adding and book.available_copies in (None, 0):
            book.available_copies = book.total_copies
        if commit:
            book.save()
            self.save_m2m()
        return book


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ("name", "description")
        widgets = {
            "name": forms.TextInput(attrs={"class": BASE_INPUT}),
            "description": forms.TextInput(attrs={"class": BASE_INPUT}),
        }


class ManualBorrowForm(forms.Form):
    """管理员代读者登记借书。"""

    user = forms.ModelChoiceField(
        label="借阅人",
        queryset=User.objects.none(),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    book = forms.ModelChoiceField(
        label="图书",
        queryset=Book.objects.none(),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    note = forms.CharField(
        label="备注", required=False, max_length=200,
        widget=forms.TextInput(attrs={"class": BASE_INPUT}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["user"].queryset = User.objects.filter(is_active=True).order_by("username")
        self.fields["book"].queryset = (
            Book.objects.filter(available_copies__gt=0)
            .select_related("category")
            .order_by("title")
        )
        self.fields["book"].label_from_instance = (
            lambda obj: f"《{obj.title}》 {obj.author}（可借 {obj.available_copies} 本）"
        )
        self.fields["user"].label_from_instance = (
            lambda obj: f"{obj.get_full_name() or obj.username}（{obj.username}）"
        )


class ReturnForm(forms.Form):
    """还书时可填写备注。"""

    note = forms.CharField(
        label="备注", required=False, max_length=200,
        widget=forms.TextInput(attrs={"class": BASE_INPUT, "placeholder": "可填写图书状态说明"}),
    )


class BorrowFilterForm(forms.Form):
    """借阅记录筛选。"""

    STATUS_CHOICES = (
        ("", "全部状态"),
        ("borrowed", "借阅中"),
        ("returned", "已归还"),
        ("overdue", "已逾期"),
    )
    status = forms.ChoiceField(
        label="状态", choices=STATUS_CHOICES, required=False,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    keyword = forms.CharField(
        label="关键词", required=False,
        widget=forms.TextInput(attrs={"class": BASE_INPUT, "placeholder": "用户名 / 书名"}),
    )

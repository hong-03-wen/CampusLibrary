"""图书浏览、借还书与后台管理视图。"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q, Sum
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    FormView,
    ListView,
    UpdateView,
)

from accounts.permissions import LibrarianRequiredMixin, is_librarian

from .forms import BookForm, BorrowFilterForm, CategoryForm, ManualBorrowForm, ReturnForm
from .hero import pick_scene
from .models import Book, BorrowRecord, Category
from .services import BorrowError, borrow_book, return_book


def _safe_next(request, fallback: str) -> str:
    """只允许跳回本站地址，防止开放重定向。"""
    target = request.POST.get("next") or request.GET.get("next")
    if target and url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return target
    return fallback


def home(request):
    """首页：未登录先看入口页，登录后直接进工作台式的馆藏概览。"""
    context = {
        "total_books": Book.objects.count(),
        "total_copies": Book.objects.aggregate(total=Sum("total_copies"))["total"] or 0,
        "total_categories": Category.objects.count(),
        "latest_books": Book.objects.select_related("category")[:10],
        "hot_books": Book.objects.annotate(borrow_total=Count("borrow_records")).order_by(
            "-borrow_total"
        )[:4],
    }
    if request.user.is_authenticated:
        return render(request, "home.html", context)

    # 每次进来换一张山、换一句诗
    context["hero"] = pick_scene(request)
    return render(request, "landing.html", context)


class BookListView(ListView):
    """图书列表：关键词、分类、可借状态、排序、分页。"""

    model = Book
    template_name = "library/book_list.html"
    context_object_name = "books"
    paginate_by = 9

    def get_queryset(self):
        queryset = Book.objects.select_related("category").annotate(
            borrow_total=Count("borrow_records")
        )

        keyword = self.request.GET.get("q", "").strip()
        if keyword:
            queryset = queryset.filter(
                Q(title__icontains=keyword)
                | Q(author__icontains=keyword)
                | Q(isbn__icontains=keyword)
                | Q(publisher__icontains=keyword)
            )

        category = self.request.GET.get("category", "").strip()
        if category.isdigit():
            queryset = queryset.filter(category_id=int(category))

        if self.request.GET.get("available") == "1":
            queryset = queryset.filter(available_copies__gt=0)

        sort_map = {"new": "-created_at", "title": "title", "popular": "-borrow_total"}
        return queryset.order_by(sort_map.get(self.request.GET.get("sort", "new"), "-created_at"))

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        params = self.request.GET.copy()
        params.pop("page", None)
        context.update(
            {
                "categories": Category.objects.annotate(book_count=Count("books")),
                "keyword": self.request.GET.get("q", ""),
                "selected_category": self.request.GET.get("category", ""),
                "available_only": self.request.GET.get("available") == "1",
                "sort": self.request.GET.get("sort", "new"),
                "query_string": params.urlencode(),
                "result_count": context["paginator"].count if context.get("paginator") else 0,
            }
        )
        if self.request.user.is_authenticated:
            context["my_active_book_ids"] = set(
                BorrowRecord.objects.filter(
                    user=self.request.user, status=BorrowRecord.Status.BORROWED
                ).values_list("book_id", flat=True)
            )
        return context


class BookDetailView(DetailView):
    model = Book
    template_name = "library/book_detail.html"
    context_object_name = "book"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        book = self.object
        context["related_books"] = (
            Book.objects.filter(category=book.category)
            .exclude(pk=book.pk)
            .select_related("category")[:4]
        )
        if self.request.user.is_authenticated:
            context["my_record"] = BorrowRecord.objects.filter(
                user=self.request.user,
                book=book,
                status=BorrowRecord.Status.BORROWED,
            ).first()
        return context


@login_required
@require_POST
def borrow(request, pk):
    """读者借书。"""
    book = get_object_or_404(Book, pk=pk)
    try:
        record = borrow_book(request.user, book)
    except BorrowError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(
            request, f"《{book.title}》借阅成功，请于 {record.due_at:%Y-%m-%d} 前归还。"
        )
    return HttpResponseRedirect(_safe_next(request, book.get_absolute_url()))


@login_required
@require_POST
def return_record(request, pk):
    """读者归还自己的书，管理员可代还任意记录。"""
    record = get_object_or_404(BorrowRecord.objects.select_related("book", "user"), pk=pk)
    if record.user_id != request.user.id and not is_librarian(request.user):
        raise PermissionDenied("只能归还自己的借阅记录。")

    operator = request.user if is_librarian(request.user) else None
    try:
        return_book(record, operator=operator)
    except BorrowError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, f"《{record.book.title}》已归还，感谢配合。")

    return HttpResponseRedirect(_safe_next(request, reverse("library:my_borrows")))


class MyBorrowListView(LoginRequiredMixin, ListView):
    """我的借阅：按状态筛选。"""

    model = BorrowRecord
    template_name = "library/my_borrows.html"
    context_object_name = "records"
    paginate_by = 10

    def get_queryset(self):
        queryset = BorrowRecord.objects.filter(user=self.request.user).select_related(
            "book", "book__category"
        )
        status = self.request.GET.get("status", "active")
        today = timezone.localdate()
        if status == "active":
            queryset = queryset.filter(status=BorrowRecord.Status.BORROWED)
        elif status == "overdue":
            queryset = queryset.filter(status=BorrowRecord.Status.BORROWED, due_at__lt=today)
        elif status == "returned":
            queryset = queryset.filter(status=BorrowRecord.Status.RETURNED)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["status"] = self.request.GET.get("status", "active")
        active = BorrowRecord.objects.filter(
            user=self.request.user, status=BorrowRecord.Status.BORROWED
        )
        context["active_count"] = active.count()
        context["overdue_count"] = active.filter(due_at__lt=timezone.localdate()).count()
        profile = getattr(self.request.user, "profile", None)
        context["borrow_limit"] = profile.max_borrow if profile else 5

        params = self.request.GET.copy()
        params.pop("page", None)
        context["query_string"] = params.urlencode()
        return context


# ------------------------- 管理员：图书与分类 -------------------------


class ManageBookListView(LibrarianRequiredMixin, ListView):
    """后台图书管理列表，包含编辑与删除入口。"""

    model = Book
    template_name = "library/manage_books.html"
    context_object_name = "books"
    paginate_by = 15

    def get_queryset(self):
        queryset = Book.objects.select_related("category").annotate(
            borrow_total=Count("borrow_records")
        )
        keyword = self.request.GET.get("q", "").strip()
        if keyword:
            queryset = queryset.filter(
                Q(title__icontains=keyword)
                | Q(author__icontains=keyword)
                | Q(isbn__icontains=keyword)
            )
        category = self.request.GET.get("category", "")
        if category.isdigit():
            queryset = queryset.filter(category_id=int(category))
        return queryset.order_by("-updated_at")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["categories"] = Category.objects.all()
        context["keyword"] = self.request.GET.get("q", "")
        context["selected_category"] = self.request.GET.get("category", "")
        params = self.request.GET.copy()
        params.pop("page", None)
        context["query_string"] = params.urlencode()
        return context


class BookCreateView(LibrarianRequiredMixin, SuccessMessageMixin, CreateView):
    model = Book
    form_class = BookForm
    template_name = "library/book_form.html"
    success_url = reverse_lazy("library:manage_books")
    success_message = "图书《%(title)s》已入库。"


class BookUpdateView(LibrarianRequiredMixin, SuccessMessageMixin, UpdateView):
    model = Book
    form_class = BookForm
    template_name = "library/book_form.html"
    success_url = reverse_lazy("library:manage_books")
    success_message = "图书信息已更新。"


class BookDeleteView(LibrarianRequiredMixin, DeleteView):
    model = Book
    template_name = "library/book_confirm_delete.html"
    success_url = reverse_lazy("library:manage_books")


class CategoryListView(LibrarianRequiredMixin, ListView):
    model = Category
    template_name = "library/category_list.html"
    context_object_name = "categories"

    def get_queryset(self):
        return Category.objects.annotate(book_count=Count("books")).order_by("name")


class CategoryCreateView(LibrarianRequiredMixin, SuccessMessageMixin, CreateView):
    model = Category
    form_class = CategoryForm
    template_name = "library/category_form.html"
    success_url = reverse_lazy("library:category_list")
    success_message = "分类「%(name)s」已创建。"


class CategoryUpdateView(LibrarianRequiredMixin, SuccessMessageMixin, UpdateView):
    model = Category
    form_class = CategoryForm
    template_name = "library/category_form.html"
    success_url = reverse_lazy("library:category_list")
    success_message = "分类已更新。"


class CategoryDeleteView(LibrarianRequiredMixin, DeleteView):
    model = Category
    template_name = "library/category_confirm_delete.html"
    success_url = reverse_lazy("library:category_list")

    def form_valid(self, form):
        # 分类下仍有图书时禁止删除，避免误伤馆藏
        if self.object.books.exists():
            messages.error(self.request, "该分类下仍有图书，无法删除。请先转移或删除图书。")
            return redirect("library:category_list")
        return super().form_valid(form)


# ------------------------- 管理员：借阅记录 -------------------------


class BorrowRecordListView(LibrarianRequiredMixin, ListView):
    model = BorrowRecord
    template_name = "library/borrow_records.html"
    context_object_name = "records"
    paginate_by = 15

    def get_queryset(self):
        queryset = BorrowRecord.objects.select_related("user", "book").order_by("-borrowed_at")
        form = BorrowFilterForm(self.request.GET)
        if form.is_valid():
            status = form.cleaned_data.get("status")
            keyword = form.cleaned_data.get("keyword", "").strip()
            if status == "borrowed":
                queryset = queryset.filter(status=BorrowRecord.Status.BORROWED)
            elif status == "returned":
                queryset = queryset.filter(status=BorrowRecord.Status.RETURNED)
            elif status == "overdue":
                queryset = queryset.filter(
                    status=BorrowRecord.Status.BORROWED, due_at__lt=timezone.localdate()
                )
            if keyword:
                queryset = queryset.filter(
                    Q(user__username__icontains=keyword)
                    | Q(user__first_name__icontains=keyword)
                    | Q(book__title__icontains=keyword)
                )
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filter_form"] = BorrowFilterForm(self.request.GET or None)
        active = BorrowRecord.objects.filter(status=BorrowRecord.Status.BORROWED)
        context["stat_active"] = active.count()
        context["stat_overdue"] = active.filter(due_at__lt=timezone.localdate()).count()
        context["stat_returned"] = BorrowRecord.objects.filter(
            status=BorrowRecord.Status.RETURNED
        ).count()
        params = self.request.GET.copy()
        params.pop("page", None)
        context["query_string"] = params.urlencode()
        return context


class ManualBorrowView(LibrarianRequiredMixin, FormView):
    """管理员代读者登记借书。"""

    form_class = ManualBorrowForm
    template_name = "library/manual_borrow.html"
    success_url = reverse_lazy("library:borrow_records")

    def form_valid(self, form):
        try:
            record = borrow_book(
                form.cleaned_data["user"],
                form.cleaned_data["book"],
                operator=self.request.user,
            )
        except BorrowError as exc:
            form.add_error(None, str(exc))
            return self.form_invalid(form)
        if form.cleaned_data.get("note"):
            record.note = form.cleaned_data["note"]
            record.save(update_fields=["note"])
        messages.success(
            self.request,
            f"已为 {record.user.username} 登记借阅《{record.book.title}》。",
        )
        return redirect(self.success_url)


@login_required
def return_confirm(request, pk):
    """管理员还书确认页（GET 展示 / POST 执行）。"""
    if not is_librarian(request.user):
        raise PermissionDenied("仅图书管理员可以办理还书。")
    record = get_object_or_404(BorrowRecord.objects.select_related("book", "user"), pk=pk)
    form = ReturnForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        try:
            return_book(record, operator=request.user, note=form.cleaned_data.get("note", ""))
        except BorrowError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, f"《{record.book.title}》已登记归还。")
        return redirect("library:borrow_records")

    return render(request, "library/return_confirm.html", {"record": record, "form": form})

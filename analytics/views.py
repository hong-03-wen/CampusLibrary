"""统计仪表盘与 Excel 导出。"""

from datetime import timedelta
from io import BytesIO

from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Sum
from django.db.models.functions import TruncMonth
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from accounts.permissions import is_librarian
from library.models import Book, BorrowRecord, Category


def _month_range(months: int = 6):
    """返回最近 N 个月的 (year, month) 列表，含当月。"""
    today = timezone.localdate().replace(day=1)
    result = []
    for offset in range(months - 1, -1, -1):
        # 逐月回退：用 28 号规避月末问题
        month = today
        for _ in range(offset):
            month = (month - timedelta(days=1)).replace(day=1)
        result.append(month)
    return result


@login_required
def dashboard(request):
    """管理员统计看板：核心指标 + 四张图表。"""
    if not is_librarian(request.user):
        raise PermissionDenied("仅图书管理员可以查看统计看板。")

    today = timezone.localdate()
    active = BorrowRecord.objects.filter(status=BorrowRecord.Status.BORROWED)

    months = _month_range(6)
    monthly_counts = {
        row["month"].strftime("%Y-%m"): row["total"]
        for row in BorrowRecord.objects.filter(borrowed_at__date__gte=months[0])
        .annotate(month=TruncMonth("borrowed_at"))
        .values("month")
        .annotate(total=Count("id"))
        .order_by("month")
    }

    category_rows = list(
        Category.objects.annotate(total=Count("books")).order_by("-total", "name")
    )
    top_books = list(
        Book.objects.annotate(total=Count("borrow_records"))
        .filter(total__gt=0)
        .order_by("-total")[:5]
    )

    chart_data = {
        "months": [m.strftime("%Y-%m") for m in months],
        "monthly": [monthly_counts.get(m.strftime("%Y-%m"), 0) for m in months],
        "categories": [row.name for row in category_rows],
        "category_counts": [row.total for row in category_rows],
        "top_titles": [book.title for book in top_books],
        "top_counts": [book.total for book in top_books],
        "status": {
            "labels": ["借阅中", "已逾期", "已归还"],
            "values": [
                active.filter(due_at__gte=today).count(),
                active.filter(due_at__lt=today).count(),
                BorrowRecord.objects.filter(status=BorrowRecord.Status.RETURNED).count(),
            ],
        },
    }

    context = {
        "total_books": Book.objects.count(),
        "total_copies": Book.objects.aggregate(total=Sum("total_copies"))["total"] or 0,
        "available_copies": Book.objects.aggregate(total=Sum("available_copies"))["total"] or 0,
        "reader_count": User.objects.filter(is_active=True, profile__role="reader").count(),
        "active_count": active.count(),
        "overdue_count": active.filter(due_at__lt=today).count(),
        "returned_count": BorrowRecord.objects.filter(
            status=BorrowRecord.Status.RETURNED
        ).count(),
        "chart_data": chart_data,
        "recent_records": BorrowRecord.objects.select_related("user", "book")[:8],
        "hot_books": top_books,
    }
    return render(request, "analytics/dashboard.html", context)


def _style_sheet(ws, headers, widths):
    """统一表头样式、列宽、冻结首行与筛选。"""
    header_fill = PatternFill("solid", fgColor="0F4C5C")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    thin = Side(style="thin", color="D9E2E8")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    ws.append(headers)
    for index, width in enumerate(widths, start=1):
        cell = ws.cell(row=1, column=index)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border
        ws.column_dimensions[get_column_letter(index)].width = width
    ws.row_dimensions[1].height = 24
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}1"


def _excel_response(workbook: Workbook, filename: str) -> HttpResponse:
    stream = BytesIO()
    workbook.save(stream)
    response = HttpResponse(
        stream.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@login_required
def export_books(request):
    """导出全部图书清单。"""
    if not is_librarian(request.user):
        raise PermissionDenied("仅图书管理员可以导出数据。")

    wb = Workbook()
    ws = wb.active
    ws.title = "图书清单"
    headers = ["序号", "书名", "作者", "ISBN", "分类", "出版社", "馆藏总量", "可借数量", "馆藏位置", "入库时间"]
    _style_sheet(ws, headers, [6, 30, 18, 18, 12, 20, 10, 10, 14, 14])

    books = Book.objects.select_related("category").order_by("category__name", "title")
    for index, book in enumerate(books, start=1):
        ws.append(
            [
                index,
                book.title,
                book.author,
                book.isbn,
                book.category.name,
                book.publisher,
                book.total_copies,
                book.available_copies,
                book.shelf_location,
                timezone.localtime(book.created_at).strftime("%Y-%m-%d %H:%M"),
            ]
        )

    filename = f"books_{timezone.localdate():%Y%m%d}.xlsx"
    return _excel_response(wb, filename)


@login_required
def export_borrows(request):
    """导出借阅流水，可选按状态筛选。"""
    if not is_librarian(request.user):
        raise PermissionDenied("仅图书管理员可以导出数据。")

    status = request.GET.get("status", "")
    records = BorrowRecord.objects.select_related("user", "book").order_by("-borrowed_at")
    if status == "borrowed":
        records = records.filter(status=BorrowRecord.Status.BORROWED)
    elif status == "returned":
        records = records.filter(status=BorrowRecord.Status.RETURNED)
    elif status == "overdue":
        records = records.filter(
            status=BorrowRecord.Status.BORROWED, due_at__lt=timezone.localdate()
        )

    wb = Workbook()
    ws = wb.active
    ws.title = "借阅记录"
    headers = ["序号", "借阅人", "学号", "书名", "借出时间", "应还日期", "归还时间", "状态", "是否逾期"]
    _style_sheet(ws, headers, [6, 14, 14, 30, 18, 12, 18, 10, 10])

    for index, record in enumerate(records, start=1):
        ws.append(
            [
                index,
                record.user.get_full_name() or record.user.username,
                getattr(getattr(record.user, "profile", None), "student_id", ""),
                record.book.title,
                timezone.localtime(record.borrowed_at).strftime("%Y-%m-%d %H:%M"),
                record.due_at.strftime("%Y-%m-%d"),
                timezone.localtime(record.returned_at).strftime("%Y-%m-%d %H:%M")
                if record.returned_at
                else "",
                record.get_status_display(),
                "是" if record.is_overdue else "否",
            ]
        )

    filename = f"borrows_{timezone.localdate():%Y%m%d}.xlsx"
    return _excel_response(wb, filename)

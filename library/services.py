"""借还书业务逻辑。

把“校验 + 改库存 + 写记录”放在一个事务里，避免并发下超借。
"""

from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from .models import Book, BorrowRecord


class BorrowError(Exception):
    """借还书业务校验失败，视图捕获后提示用户。"""


def _borrow_limit(user) -> int:
    profile = getattr(user, "profile", None)
    return getattr(profile, "max_borrow", None) or settings.BORROW_LIMIT_DEFAULT


@transaction.atomic
def borrow_book(user, book: Book, operator=None) -> BorrowRecord:
    """借书：扣减库存并创建记录。"""
    locked = Book.objects.select_for_update().get(pk=book.pk)

    if BorrowRecord.objects.filter(
        user=user, book=locked, status=BorrowRecord.Status.BORROWED
    ).exists():
        raise BorrowError("你已借阅这本书，归还后才能再次借阅。")

    active_count = BorrowRecord.objects.filter(
        user=user, status=BorrowRecord.Status.BORROWED
    ).count()
    limit = _borrow_limit(user)
    if active_count >= limit:
        raise BorrowError(f"每人最多同时借阅 {limit} 本，请先归还部分图书。")

    if locked.available_copies <= 0:
        raise BorrowError("该图书已全部借出，请稍后再试。")

    locked.available_copies = F("available_copies") - 1
    locked.save(update_fields=["available_copies", "updated_at"])
    locked.refresh_from_db(fields=["available_copies"])

    try:
        return BorrowRecord.objects.create(
            user=user,
            book=locked,
            due_at=timezone.localdate() + timedelta(days=settings.BORROW_DAYS),
            handled_by=operator,
        )
    except IntegrityError as exc:  # 并发下唯一约束兜底
        raise BorrowError("借阅请求发生冲突，请刷新后重试。") from exc


@transaction.atomic
def return_book(record: BorrowRecord, operator=None, note: str = "") -> BorrowRecord:
    """还书：回补库存并更新记录状态。"""
    locked_record = (
        BorrowRecord.objects.select_for_update()
        .select_related("book")
        .get(pk=record.pk)
    )
    if locked_record.status == BorrowRecord.Status.RETURNED:
        raise BorrowError("该借阅记录已经归还，无需重复操作。")

    book = Book.objects.select_for_update().get(pk=locked_record.book_id)
    # 库存不允许超过馆藏总量（防御异常数据）
    book.available_copies = min(book.available_copies + 1, book.total_copies)
    book.save(update_fields=["available_copies", "updated_at"])

    locked_record.status = BorrowRecord.Status.RETURNED
    locked_record.returned_at = timezone.now()
    if operator is not None:
        locked_record.handled_by = operator
    if note:
        locked_record.note = note
    locked_record.save(update_fields=["status", "returned_at", "handled_by", "note"])
    return locked_record

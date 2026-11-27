"""图书应用路由。"""

from django.urls import path

from . import views

app_name = "library"

urlpatterns = [
    path("", views.home, name="home"),
    path("books/", views.BookListView.as_view(), name="book_list"),
    path("books/<int:pk>/", views.BookDetailView.as_view(), name="book_detail"),
    path("books/<int:pk>/borrow/", views.borrow, name="borrow"),
    path("records/<int:pk>/return/", views.return_record, name="return"),
    path("my-borrows/", views.MyBorrowListView.as_view(), name="my_borrows"),
    # 后台：图书
    path("manage/books/", views.ManageBookListView.as_view(), name="manage_books"),
    path("manage/books/add/", views.BookCreateView.as_view(), name="book_add"),
    path("manage/books/<int:pk>/edit/", views.BookUpdateView.as_view(), name="book_edit"),
    path("manage/books/<int:pk>/delete/", views.BookDeleteView.as_view(), name="book_delete"),
    # 后台：分类
    path("manage/categories/", views.CategoryListView.as_view(), name="category_list"),
    path("manage/categories/add/", views.CategoryCreateView.as_view(), name="category_add"),
    path(
        "manage/categories/<int:pk>/edit/",
        views.CategoryUpdateView.as_view(),
        name="category_edit",
    ),
    path(
        "manage/categories/<int:pk>/delete/",
        views.CategoryDeleteView.as_view(),
        name="category_delete",
    ),
    # 后台：借阅记录
    path("manage/borrows/", views.BorrowRecordListView.as_view(), name="borrow_records"),
    path("manage/borrows/new/", views.ManualBorrowView.as_view(), name="manual_borrow"),
    path(
        "manage/borrows/<int:pk>/return/",
        views.return_confirm,
        name="return_confirm",
    ),
]

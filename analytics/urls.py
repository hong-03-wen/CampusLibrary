"""统计与导出路由。"""

from django.urls import path

from . import views

app_name = "analytics"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("export/books/", views.export_books, name="export_books"),
    path("export/borrows/", views.export_borrows, name="export_borrows"),
]

"""按 ISBN 抓取图书封面，存到 static/covers/。

线上不跑这个命令，封面文件跟着代码走（static/ 会被打进部署包）。
只用于课程演示，封面版权归各出版社所有。

用法：
    python manage.py fetch_covers
    python manage.py fetch_covers --force   # 已存在的也重新抓
"""

import re
import time
import urllib.error
import urllib.request
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from library.models import Book

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)
COVER_DIR = Path(settings.BASE_DIR) / "static" / "covers"
OG_IMAGE = re.compile(r'<meta\s+property="og:image"\s+content="([^"]+)"')


def _get(url: str, referer: str | None = None, binary: bool = False):
    headers = {"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"}
    if referer:
        headers["Referer"] = referer
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read() if binary else response.read().decode("utf-8", "ignore")


class Command(BaseCommand):
    help = "按 ISBN 从豆瓣抓取图书封面到 static/covers/。"

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="覆盖已存在的封面")
        parser.add_argument("--sleep", type=float, default=1.5, help="每本之间的间隔秒数")

    def handle(self, *args, **options):
        COVER_DIR.mkdir(parents=True, exist_ok=True)
        ok, skipped, failed = [], [], []

        for book in Book.objects.order_by("id"):
            target = COVER_DIR / f"{book.isbn}.jpg"
            if target.exists() and not options["force"]:
                skipped.append(book.title)
                continue

            try:
                page = _get(f"https://book.douban.com/isbn/{book.isbn}/")
                match = OG_IMAGE.search(page)
                if not match:
                    raise ValueError("页面里没有 og:image")
                image = _get(match.group(1), referer="https://book.douban.com/", binary=True)
                if len(image) < 3000:
                    raise ValueError(f"图片过小（{len(image)} 字节）")
                target.write_bytes(image)
                ok.append(f"{book.title}（{len(image) // 1024} KB）")
            except (urllib.error.URLError, ValueError, OSError) as exc:
                failed.append(f"{book.title}：{exc}")

            time.sleep(options["sleep"])

        self.stdout.write(self.style.SUCCESS(f"抓取成功 {len(ok)} 本"))
        for line in ok:
            self.stdout.write(f"  + {line}")
        if skipped:
            self.stdout.write(f"已存在跳过 {len(skipped)} 本")
        if failed:
            self.stdout.write(self.style.WARNING(f"失败 {len(failed)} 本"))
            for line in failed:
                self.stdout.write(f"  - {line}")

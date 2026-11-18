"""开发环境：DEBUG 打开，使用本地 SQLite。"""

from .base import *  # noqa: F401,F403

DEBUG = True

ALLOWED_HOSTS = ["127.0.0.1", "localhost", "0.0.0.0"]

# 开发环境允许 http 下的表单提交
CSRF_COOKIE_SECURE = False
SESSION_COOKIE_SECURE = False

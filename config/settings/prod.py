"""生产环境：用于 PythonAnywhere 等线上部署。

启动方式：DJANGO_SETTINGS_MODULE=config.settings.prod
敏感配置全部从环境变量 / .env 读取，不写进代码仓库。
"""

import os

from .base import *  # noqa: F401,F403
from .base import env_bool, env_list

DEBUG = False

# 线上必须显式配置；默认值只覆盖本机与 PythonAnywhere 子域名
ALLOWED_HOSTS = env_list(
    "DJANGO_ALLOWED_HOSTS",
    "localhost,127.0.0.1,.pythonanywhere.com",
)

CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS", "")

# 安全响应头：PythonAnywhere 默认提供 HTTPS
SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", False)
SESSION_COOKIE_SECURE = env_bool("DJANGO_SECURE_COOKIES", True)
CSRF_COOKIE_SECURE = env_bool("DJANGO_SECURE_COOKIES", True)
SECURE_HSTS_SECONDS = int(os.getenv("DJANGO_HSTS_SECONDS", "0"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = SECURE_HSTS_SECONDS > 0
SECURE_HSTS_PRELOAD = SECURE_HSTS_SECONDS > 0
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# 静态文件由 PythonAnywhere 的 Static files 映射提供，使用默认存储即可
# （不用 Manifest 存储，避免漏收集文件导致 500）

# 线上日志输出到控制台，便于在 PythonAnywhere 的 error log 中排查
LOGGING["handlers"]["console"]["level"] = "WARNING"  # noqa: F405
LOGGING["root"]["level"] = "WARNING"  # noqa: F405

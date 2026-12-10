"""全局模板上下文。

Django 自带的 django.template.context_processors.debug 只有在请求来源 IP
命中 INTERNAL_IPS 时才会把 debug 置为 True，本地用局域网地址访问时拿不到。
这里直接读 settings.DEBUG，语义更明确：本地开发显示调试信息，线上不显示。
"""

from django.conf import settings


def debug_flags(request):
    return {"debug": settings.DEBUG}

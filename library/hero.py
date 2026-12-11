"""入口页的"景 + 诗"。

每次访问挑一组，写完记在 session 里，下一次换一张、换一句 —— 不做花哨的
轮播，只是让同一扇窗每次推开看到的山不一样。

诗只选五言、七言，保证标题在一行之内；竖排那句是给右侧留白的，不参与内容。
"""

import random

from django.templatetags.static import static

# key 只用于 session 记忆，不渲染到页面
SCENES = [
    {
        "key": "dawn",
        "image": "img/scenes/alpine-dawn.jpg",
        "focus": "center 42%",
        "lines": [
            ("窗含西岭千秋雪", "杜甫《绝句》"),
            ("雪消门外千山绿", "欧阳修《春日西湖寄谢法曹歌》"),
            ("日暮苍山远", "刘长卿《逢雪宿芙蓉山主人》"),
        ],
        "vertical": "书山有路勤为径",
    },
    {
        "key": "night",
        "image": "img/scenes/snow-night.jpg",
        "focus": "center 58%",
        "lines": [
            ("夜深知雪重", "白居易《夜雪》"),
            ("星垂平野阔", "杜甫《旅夜书怀》"),
            ("月明羌笛戍楼间", "高适《塞上听吹笛》"),
        ],
        "vertical": "三更灯火五更鸡",
    },
    {
        "key": "peak",
        "image": "img/scenes/everest.jpg",
        "focus": "center 46%",
        "lines": [
            ("会当凌绝顶", "杜甫《望岳》"),
            ("千山鸟飞绝", "柳宗元《江雪》"),
            ("白雪却嫌春色晚", "韩愈《春雪》"),
        ],
        "vertical": "立身以立学为先",
    },
    {
        "key": "valley",
        "image": "img/scenes/valley.jpg",
        "focus": "center 52%",
        "lines": [
            ("空山新雨后", "王维《山居秋暝》"),
            ("行到水穷处", "王维《终南别业》"),
            ("岭上多白云", "陶弘景《诏问山中何所有》"),
        ],
        "vertical": "读书之乐乐如何",
    },
]


def pick_scene(request):
    """挑一组景与诗，尽量不与上一次重复。

    依赖 session 记录上次的 key；没有 session（比如模板渲染在无请求上下文时）
    就纯随机，不报错。
    """
    session = getattr(request, "session", None)
    last_key = session.get("hero_scene") if session is not None else None
    last_line = session.get("hero_line") if session is not None else None

    pool = [s for s in SCENES if s["key"] != last_key] or SCENES
    scene = random.choice(pool)

    lines = [line for line in scene["lines"] if line[0] != last_line] or scene["lines"]
    title, source = random.choice(lines)

    if session is not None:
        session["hero_scene"] = scene["key"]
        session["hero_line"] = title

    return {
        "image": static(scene["image"]),
        "focus": scene["focus"],
        "title": title,
        "source": source,
        "vertical": scene["vertical"],
        # 五言比七言短，字号可以放大一点，撑住同样的版面
        "short": len(title) <= 5,
    }

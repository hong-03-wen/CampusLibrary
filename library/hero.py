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
        # 一整面岩壁压在暗云里，只被斜阳照亮一角 —— 四张里体量最重的一张。
        # 它本身就黑，遮罩再按满强度打上去就糊成一团，所以放轻一档。
        "key": "rock",
        "image": "img/scenes/rock-dusk.jpg",
        "focus": "center 46%",
        "veil": "0.84",
        "lines": [
            ("数峰无语立斜阳", "王禹偁《村行》"),
            ("千岩万壑路不定", "李白《梦游天姥吟留别》"),
            ("行到水穷处", "王维《终南别业》"),
        ],
        "vertical": "山色有无中",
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
        # 遮罩强度系数：默认 1，图本身够黑的场景调低，避免压成死黑
        "veil": scene.get("veil", "1"),
        "title": title,
        "source": source,
        "vertical": scene["vertical"],
        # 五言比七言短，字号可以放大一点，撑住同样的版面
        "short": len(title) <= 5,
    }

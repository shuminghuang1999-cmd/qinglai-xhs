"""产品逻辑自测：三大系列 × 课程/路线两类单品，C 系列全部是路线；组合路线计入路线产品。

用法：
    python scripts/logic_check.py          # 检查 posts.json，有问题退出码 1
    python scripts/logic_check.py --text "一段文案"

规则来源：products.json + references/产品矩阵_系列与单品.md
audit.py 与 make_manifest.py 都会调用 check_posts()，有 error 直接失败。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POSTS = ROOT / "posts.json"
PRODUCTS = ROOT / "products.json"


def load_products():
    return json.loads(PRODUCTS.read_text(encoding="utf-8"))


def walk(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk(v, f"{path}[{i}]")
    elif isinstance(obj, str):
        yield path, obj


# 全局禁用：旧口径数字、编排残留、易混淆的系列称呼
GLOBAL_BLOCK = [
    (r"(?<![A-Za-z])[ABC]\s*线", "系列不写 X 线，统一写 X 系列"),
    (r"产品线", "写「系列」不写「产品线」"),
    (r"团队研学与职工疗休养", "C 系列对外统一叫「团建活动」"),
    (r"党政团建|党建团建", "高风险原名不进文案"),
    (r"专题课可以不在会议室", "C 系列没有课程，旧标题残留"),
    (r"5000\s*元/场", "B 系列总经理授课为 6000 元/场"),
    (r"54\s*天建成", "手册为开业 54 天创收 2000 万元，不是建成"),
    (r"投资\s*2200", "手册无此数字"),
    (r"品牌私域", "手册无此课程"),
    (r"30\s*人以内", "手册无此限制"),
    (r"最低按\s*10\s*人", "手册无此限制（10 人成团只属 A 经典路线）"),
    (r"龙之梦|田园嘉乐比|茶歇", "手册无此点位/安排"),
    (r"深蓝公园", "手册 12.15 未列此项目"),
    (r"10\s*条路线|十条路线", "旧口径：现为 13 条路线产品"),
    (r"7\s*条路线|七条路线", "旧口径：A 系列 3 条 / B 系列 5 条 / C 系列 5 条"),
    (r"9\s*个点位|九个点位", "旧口径：A 经典路线为八个点位"),
    (r"1000\s*名?青年", "旧口径：三年吸引 1500 名青年"),
]

# 按主题追加的禁词
THEME_BLOCK = {
    "c": [
        (r"专题课|专题授课|案例教学|一堂课|课程收获|课程清单", "C 系列全部是路线，不设课程"),
        (r"10\s*人成团", "10 人成团只属 A 经典路线"),
        (r"观光车", "C 系列路线不含观光车口径"),
    ],
    "a": [
        (r"专题授课|专题课", "A 系列课程叫案例教学（座谈分享）"),
        (r"分享交流\s*1800", "A 系列统一叫案例教学 1800 元/场"),
    ],
    "b": [
        (r"案例教学|1800\s*元", "B 系列课程为专题授课（2000 元/场起），无案例教学 1800"),
    ],
}

THEME_TO_SERIES = {"a": "A", "b": "B", "c": "C"}


def _check_series_labels(post, products, errors):
    theme = post.get("theme")
    naming = products["naming"]
    if theme in THEME_TO_SERIES:
        s = THEME_TO_SERIES[theme]
        if post.get("top_label") != naming["series_label"][s]:
            errors.append({"path": "top_label", "rule": f"应为「{naming['series_label'][s]}」", "text": str(post.get("top_label"))})
        if post.get("foot_label") != naming["foot_label"][s]:
            errors.append({"path": "foot_label", "rule": f"应为「{naming['foot_label'][s]}」", "text": str(post.get("foot_label"))})


def _check_counts(post, products, errors):
    theme = post.get("theme")
    totals = products["totals"]
    series = products["series"]
    if theme in THEME_TO_SERIES:
        s = THEME_TO_SERIES[theme]
        exp_r, exp_c = series[s]["route_count"], series[s]["course_count"]
    else:
        exp_r, exp_c = totals["routes"], totals["courses"]
    facts = post.get("cover", {}).get("facts", [])
    for f in facts:
        m = re.fullmatch(r"\s*(\d+)\s*条路线\s*", f)
        if m and int(m.group(1)) != exp_r:
            errors.append({"path": "cover.facts", "rule": f"路线数应为 {exp_r}", "text": f})
        m = re.fullmatch(r"\s*(\d+)\s*门课(?:程)?\s*", f)
        if m and int(m.group(1)) != exp_c:
            errors.append({"path": "cover.facts", "rule": f"课程数应为 {exp_c}", "text": f})
    allowed_r = set(products.get("allowed_counts", {}).get("routes", []))
    allowed_c = set(products.get("allowed_counts", {}).get("courses", []))
    for path, s in walk(post):
        for m in re.finditer(r"(\d+)\s*条(?:组合)?路线", s):
            n = int(m.group(1))
            if allowed_r and n not in allowed_r and n not in (1, 2, 4):
                errors.append({"path": path, "rule": f"路线数 {n} 不在允许口径 {sorted(allowed_r)}", "text": s})
        for m in re.finditer(r"(\d+)\s*门课", s):
            n = int(m.group(1))
            if allowed_c and n not in allowed_c:
                errors.append({"path": path, "rule": f"课程数 {n} 不在允许口径 {sorted(allowed_c)}", "text": s})


def check_posts(posts=None, products=None):
    posts = posts if posts is not None else json.loads(POSTS.read_text(encoding="utf-8"))
    products = products if products is not None else load_products()
    errors = []
    for i, post in enumerate(posts, 1):
        tag = f"post{i}"
        _check_series_labels(post, products, errors)
        _check_counts(post, products, errors)
        theme = post.get("theme")
        for path, s in walk(post):
            for rx, why in GLOBAL_BLOCK:
                if re.search(rx, s):
                    errors.append({"path": f"{tag}:{path}", "rule": why, "text": s[:80]})
            for rx, why in THEME_BLOCK.get(theme, []):
                if re.search(rx, s):
                    errors.append({"path": f"{tag}:{path}", "rule": why, "text": s[:80]})
            # C 系列单条标题不能借用 A 系列名
            if theme == "c" and path == ".title" and "余村蝶变" in s:
                errors.append({"path": f"{tag}:title", "rule": "C 系列标题不借用「余村蝶变」", "text": s})
            # 吉里谷只用于师资身份，不作为行程点位
            if "吉里谷" in s and "吉里谷主理人" not in s:
                errors.append({"path": f"{tag}:{path}", "rule": "吉里谷仅可作师资身份，不作为 B 系列行程点位", "text": s[:80]})
            # 云村民体验必须带冬季不可体验提示
            if "云村民" in s and "58" in s and "冬季" not in s:
                errors.append({"path": f"{tag}:{path}", "rule": "云村民体验 58 元/人须注明冬季不可体验", "text": s[:80]})
    return errors


def check_text(text):
    """单段文本只查全局禁词，用于临时校对。"""
    out = []
    for rx, why in GLOBAL_BLOCK:
        if re.search(rx, text):
            out.append((why, rx))
    return out


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--text":
        hits = check_text(sys.argv[2])
        for why, _ in hits:
            print("[BLOCK]", why)
        print("逻辑自测（单段）：", "通过" if not hits else f"{len(hits)} 处问题")
        sys.exit(0 if not hits else 1)
    errors = check_posts()
    for e in errors:
        print("   [LOGIC]", e["path"], "|", e["rule"], "|", e["text"])
    print(f"产品逻辑自测：{len(errors)} 处问题")
    sys.exit(0 if not errors else 1)


if __name__ == "__main__":
    main()

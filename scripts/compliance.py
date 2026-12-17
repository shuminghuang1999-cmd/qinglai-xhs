"""发布合规自测：政治/党建类高风控表述 + 广告法极限词。

用法：
    python scripts/compliance.py            # 只检查 posts.json，有问题退出码 1
    python scripts/compliance.py --fix      # 按词表把风险词替换成安全表述并写回 posts.json
    python scripts/compliance.py --text "要检查的一段文案"

设计原则：
1. 小红书对「党性」「党日」「党课」「党员」「党政」「党校」等组织化、运动式表述限流或下架风险高；
   对外文案统一改用「红色研学 / 主题活动 / 团队活动 / 现场教学 / 专题课 / 专题学习 / 单位团体」等
   描述体验与内容的词，不写组织身份、职务、政治口号。
2. 事实口径仍以 references/产品手册_2026-12-15.md 为准；本模块只改「说法」，不改数字。
3. audit.py 与 make_manifest.py 都会调用 check_texts()，有 block 级命中直接失败。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POSTS = ROOT / "posts.json"

# (正则, 替换, 说明) —— 顺序敏感，先长词后短词
REPLACEMENTS: list[tuple[str, str, str]] = [
    (r"主题党日去哪办？", "单位办主题活动？", "标题口语化，避开党日"),
    (r"主题党日", "主题活动", "党日→主题活动"),
    (r"党日活动", "主题活动", "党日→主题活动"),
    (r"党员活动", "团队活动", "党员身份→团队"),
    (r"党性教育", "专题教育", "党性→专题"),
    (r"党性学习", "专题学习", "党性→专题"),
    (r"党校主体班", "研修班", "党校→研修班"),
    (r"党校教师", "高校教师", "党校→高校教师"),
    (r"党校", "院校", "党校→院校"),
    (r"党政机关", "单位团体", "党政机关→单位团体"),
    (r"基层党组织", "团队组织", "党组织→团队组织"),
    (r"支部计划", "单位年度计划", "支部→单位"),
    (r"党政团建", "团队研学", "党政→团队"),
    (r"党政·国企·工会", "单位·国企·工会", "党政→单位"),
    (r"党政", "单位", "党政→单位"),
    (r"干部培训", "团队研修", "干部→团队"),
    (r"现场党课", "现场教学", "党课→现场教学"),
    (r"党课", "专题课", "党课→专题课"),
    (r"党建营", "一日营", "党建营→一日营"),
    (r"党建团建", "团队研学", "党建团建→团队研学"),
    (r"党建活动", "主题活动", "党建活动→主题活动"),
    (r"党建任务", "团队活动安排", "党建任务→团队活动"),
    (r"党建", "红色研学", "党建→红色研学"),
    (r"两山理论", "两山理念", "两山理论→两山理念（官方也常用）"),
    (r"全国[「“]?改革先锋[」”]?", "转型亲历者", "政治荣誉头衔→亲历者"),
    (r"改革先锋", "亲历者", "政治荣誉头衔→亲历者"),
    (r"前余村党支部书记", "余村老村干部", "职务→身份"),
    (r"余村党支部书记、主任", "余村村干部", "职务→村干部"),
    (r"余村党支部书记", "余村村干部", "职务→村干部"),
    (r"余村党支部副书记", "余村村干部", "职务→村干部"),
    (r"村党支部副书记", "村干部", "职务→村干部"),
    (r"党支部书记", "村干部", "职务→村干部"),
    (r"党支部副书记", "村干部", "职务→村干部"),
    (r"党支部", "村集体", "党组织→村集体"),
    (r"优秀党务工作者", "基层工作者", "党务→基层"),
    (r"前书记", "老村干部", "职务→身份"),
    (r"现任书记", "现任村干部", "职务→身份"),
    (r"副书记", "村干部", "职务→身份"),
    (r"书记", "村干部", "职务→身份"),
    (r"全国人大代表、?", "村干部，", "政治身份→村干部"),
    (r"全国人大代表", "村干部", "政治身份→村干部"),
    (r"原村支书", "老村干部", "村支书→村干部"),
    (r"村支书", "村干部", "村支书→村干部"),
    (r"新四军", "红色历史", "具体军队番号→红色历史"),
    (r"学思想", "学理念", "思想→理念"),
    (r"总书记", "重要论述", "领导人称谓→重要论述"),
    (r"习近平", "重要论述", "领导人姓名→重要论述"),
    (r"总理批示", "有关方面肯定", "领导人批示→有关方面肯定"),
    (r"考察", "参访", "官方考察→参访"),
    (r"调研", "走访", "调研→走访"),
]

# 替换后仍不允许出现的词（block 级）
BLOCK_WORDS = [
    "党性", "党日", "党课", "党员", "党政", "党建", "党校", "干部培训",
    "改革先锋", "人大代表", "新四军", "总书记", "习近平", "总理批示",
    "不忘初心", "主题教育", "意识形态", "巡视", "巡察", "入党", "党委",
    "党支部", "党组织", "书记", "政治", "思想", "政权", "政府机关",
]

# 诱导互动 / 以福利换互动（小红书明确判违规：诱导点赞、收藏、关注、评论）
# 命中即 block，不自动替换，必须人工改写为「需要的私信我」等非交换式表达。
INDUCE_RULES: list[tuple[str, str]] = [
    (r"三连|一键三连|互关|互粉|互赞", "诱导互动：三连 / 互关互赞"),
    (r"(点|加|求|记得|记得先)?关注(我|账号|作者|一下|后|即可|领取|有礼)", "诱导关注"),
    (r"关注.{0,8}(点赞|收藏|评论|领取|领|送|发你|抽奖|有礼)", "关注后给福利"),
    (r"(点赞|收藏|转发).{0,8}(关注|评论|领取|领|送|抽奖|有礼)", "以福利换点赞 / 收藏 / 转发"),
    (r"(评论区?|留言区?|文末).{0,8}(扣|留言|回复|打)", "评论区扣关键词诱导互动"),
    (r"(扣|打)\s*[「“\"'【]\s*(入乡|报名|1|666|领取|领|要)", "扣关键词诱导互动"),
    (r"0元领|白嫖|大礼包|抽奖|转发.{0,4}领|领取福利|福利领取|免费资料|免费赠", "以免费福利诱导互动"),
    (r"私信自动|自动发你|自动回复.{0,8}(文件|资料|PDF)", "自动化营销感（建议人工回复）"),
]

# 广告法 / 平台对「绝对化」敏感，但不改事实，只给 warn
SOFT_RULES: list[tuple[str, str]] = [
    (r"全国首个|全国最大|全国唯一|全球首个|世界首个|国内首个", "绝对化：全国/全球首个、最大（建议改「首批」「较早」「样本」或补限定语）"),
    (r"最[高新强优佳好大美]|顶级|国家级|世界级|唯一|首家|第一(?![步反应天条次轮回批章节页阶段种个门线])", "绝对化用语（广告法风险，建议弱化）"),
    (r"100%|百分百|保证|承诺", "承诺性用语（平台禁「承诺效果」）"),
    (r"\d+\s*天\s*\d+\s*晚|热线|联系电话|微信号|加微|VX|vx", "站外引流/联系方式（如需引导统一写「私信报名」）"),
]

TAG_RULES = {
    "#党日活动": "#主题活动",
    "#主题党日": "#主题活动",
    "#党课": "#专题课",
    "#现场党课": "#现场教学",
    "#党员活动": "#团队活动",
    "#党建活动": "#红色研学",
    "#党建": "#红色研学",
    "#两山理论发源地": "#两山理念发源地",
    "#企事业单位": "#企业团队",
    "#党政": "#团队研学",
}

SKIP_KEYS = {"folder", "type", "theme", "series", "style", "no", "kind"}
IMAGE_RE = re.compile(r"^[^\s]+\.(?:jpe?g|png|webp)$", re.I)


def sanitize(text: str) -> str:
    for pattern, repl, _ in REPLACEMENTS:
        text = re.sub(pattern, repl, text)
    return text


def scan_text(text: str) -> dict:
    blocks = [w for w in BLOCK_WORDS if w in text]
    induce = []
    for pattern, note in INDUCE_RULES:
        for m in re.finditer(pattern, text):
            hit = m.group(0).strip()
            if hit and {"hit": hit, "note": note} not in induce:
                induce.append({"hit": hit, "note": note})
    soft = []
    for pattern, note in SOFT_RULES:
        for m in re.finditer(pattern, text):
            soft.append({"hit": m.group(0), "note": note})
    return {"block": blocks, "induce": induce, "soft": soft}


def _iter_strings(obj, path=""):
    if isinstance(obj, str):
        if IMAGE_RE.match(obj):
            return
        yield path, obj
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _iter_strings(v, f"{path}[{i}]")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k in SKIP_KEYS or k == "tags":
                continue
            yield from _iter_strings(v, f"{path}.{k}")


def check_post(post: dict) -> dict:
    errors, softs = [], []
    for path, text in _iter_strings(post, f"#{post.get('no')}"):
        r = scan_text(text)
        if r["block"]:
            errors.append({"path": path, "hit": r["block"], "text": text[:80]})
        for it in r["induce"]:
            errors.append({"path": path, "hit": [it["hit"]], "note": it["note"], "text": text[:80]})
        for s in r["soft"]:
            softs.append({"path": path, **s, "text": text[:80]})
    for tag in post.get("tags", []):
        r = scan_text(tag)
        if r["block"] or tag in TAG_RULES and TAG_RULES[tag] != tag:
            errors.append({"path": f"#{post.get('no')}.tags", "hit": r["block"] or [tag], "text": tag})
    return {"errors": errors, "soft": softs}


def check_posts(posts: list[dict]) -> dict:
    errs, soft = [], []
    for p in posts:
        res = check_post(p)
        errs.extend(res["errors"])
        soft.extend(res["soft"])
    return {"errors": errs, "soft": soft}


def fix_posts(path: Path = POSTS) -> dict:
    posts = json.loads(path.read_text(encoding="utf-8"))
    for p in posts:
        def walk(o):
            if isinstance(o, str):
                return sanitize(o) if not IMAGE_RE.match(o) else o
            if isinstance(o, list):
                return [walk(v) for v in o]
            if isinstance(o, dict):
                out = {}
                for k, v in o.items():
                    if k in SKIP_KEYS:
                        out[k] = v
                    else:
                        out[k] = walk(v)
                return out
            return o

        new = walk(p)
        tags = []
        for t in new.get("tags", []):
            t = TAG_RULES.get(t, t)
            if t not in tags:
                tags.append(t)
        new["tags"] = tags
        p.clear()
        p.update(new)
    path.write_text(json.dumps(posts, ensure_ascii=False, indent=2), encoding="utf-8")
    return check_posts(posts)


def _main(argv):
    if "--text" in argv:
        text = argv[argv.index("--text") + 1]
        print(json.dumps(scan_text(text), ensure_ascii=False, indent=2))
        return 0
    path = POSTS
    if "--posts" in argv:
        path = Path(argv[argv.index("--posts") + 1])
    posts = json.loads(path.read_text(encoding="utf-8"))
    if "--fix" in argv:
        result = fix_posts(path)
        print("已按合规词表改写 posts.json")
    else:
        result = check_posts(posts)
    print(f"合规自测：block {len(result['errors'])} 处，warn {len(result['soft'])} 处")
    for e in result["errors"][:60]:
        tag = "INDUCE" if e.get("note") else "BLOCK"
        print(f"  [{tag}]", e["path"], e["hit"], e.get("note", ""), "|", e["text"])
    for s in result["soft"][:60]:
        print("  [warn] ", s["path"], s["hit"], s["note"], "|", s["text"])
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv[1:]))

"""环境自检：别人拿到 skill 后先跑这一条，确认能直接出图。

用法：python scripts/doctor.py

检查项：
  1. Python 依赖（pymupdf / pillow）
  2. Chromium 内核浏览器（Edge / Chrome / Chromium / Brave）
  3. 中文字体（只影响总览图，不影响正文渲染）
  4. 素材完整性：posts.json 引用的每张图是否在 assets/docx，党建版底图是否在 assets/bg
  5. 口径文件是否齐全（产品手册 / 产品矩阵 / 合规口径 / 版式规范）
  6. posts.meta.json 的 style 是否合法

全部通过打印 READY，并给出下一步命令；有问题逐条给出修法。
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

OK, BAD = "  [OK]  ", "  [!!]  "
problems = []


def check(label, ok, fix=""):
    print((OK if ok else BAD) + label)
    if not ok and fix:
        print("         → " + fix)
    if not ok:
        problems.append(label)
    return ok


# 1 依赖
try:
    import pymupdf  # noqa: F401
    check("Python 依赖 pymupdf", True)
except Exception:
    check("Python 依赖 pymupdf", False, "pip install pymupdf")

try:
    import PIL  # noqa: F401
    check("Python 依赖 pillow", True)
except Exception:
    check("Python 依赖 pillow", False, "pip install pillow")

# 2 浏览器
try:
    from browser import find_browser, find_font, browser_hint
except Exception as exc:  # pragma: no cover
    check("scripts/browser.py 可用", False, str(exc))
    find_browser = find_font = lambda: None  # noqa: E731
    browser_hint = lambda: ""  # noqa: E731

edge = find_browser()
check(f"Chromium 内核浏览器：{edge or '未找到'}", bool(edge), browser_hint())

font = find_font()
print((OK if font else "  [--]  ") + f"中文字体：{font or '未找到（只影响总览图，正文不受影响）'}")

# 3 数据与素材
posts_path = ROOT / "posts.json"
if check("posts.json 存在", posts_path.exists(), "缺少数据文件，skill 不完整"):
    posts = json.loads(posts_path.read_text(encoding="utf-8"))
    IMG = re.compile(r"\.(?:jpe?g|png)$", re.I)

    def collect(obj, out):
        if isinstance(obj, str):
            if IMG.search(obj) and obj not in out:
                out.append(obj)
        elif isinstance(obj, dict):
            for v in obj.values():
                collect(v, out)
        elif isinstance(obj, list):
            for v in obj:
                collect(v, out)
        return out

    used = collect(posts, [])
    docx = ROOT / "assets" / "docx"
    bg = ROOT / "assets" / "bg"
    missing = [u for u in used if not (docx / u).exists()]
    check(f"posts.json 引用图片 {len(used)} 张，全部在 assets/docx", not missing,
          "缺：" + "、".join(missing) + "（把图放进 assets/docx/，或改 posts.json 里的文件名）")

    need_bg = [Path(u).stem + ".jpg" for u in used]
    missing_bg = [b for b in need_bg if not (bg / b).exists()]
    check(f"党建版内页底图 {len(set(need_bg))} 张，全部在 assets/bg", not missing_bg,
          "缺：" + "、".join(sorted(set(missing_bg))) + "（用 assets/photos 同名图压暗模糊生成，或不用 party 皮肤）")

# 4 口径文件
for name in ["产品手册_2026-12-15.md", "产品矩阵_系列与单品.md", "合规口径.md",
             "文案与标签口径.md", "版式规范.md", "数据字段.md", "发布与改稿.md"]:
    check(f"references/{name}", (ROOT / "references" / name).exists())
check("products.json", (ROOT / "products.json").exists())

# 5 皮肤
meta_path = ROOT / "posts.meta.json"
if meta_path.exists():
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    style = meta.get("style", "party")
    check(f"默认皮肤 style={style}", style in ("party", "clipboard", "handbook"),
          "只能是 party / clipboard / handbook")
    for p in json.loads((ROOT / "posts.json").read_text(encoding="utf-8")):
        s = p.get("style")
        if s and s not in ("party", "clipboard", "handbook"):
            check(f"{p.get('folder')} 的 style={s}", False, "只能是 party / clipboard / handbook")

# 6 零克查词登录态（不阻塞出图）
lk_profile = Path(os.environ.get("XHS_LINGKE_PROFILE", Path.home() / ".workbuddy" / "lingke_profile"))
if lk_profile.exists():
    print(OK + "零克查词登录态：已初始化（失效就重跑 python scripts/lingke_check.py --login）")
else:
    print("  [--] 零克查词登录态：未初始化（发布前检测前跑 python scripts/lingke_check.py --login）")

print()
if problems:
    print(f"未就绪：{len(problems)} 项需要处理（见上）")
    raise SystemExit(1)

print("READY —— 可以直接出图：")
print("  python scripts/render_core.py     # posts.json → 每篇 index.html")
print("  python scripts/export_images.py   # → 整篇 PDF + 1080×1440 PNG")
print("  python scripts/audit.py           # 合规 + 产品逻辑 + 版式校验")
print("  python scripts/make_manifest.py   # 发布清单.json + 暂存目录")

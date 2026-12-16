"""一键出图：按风格渲染 → 出图 → 校验。

用法：
    python 一键出图.py 党建版            # 10 篇全出
    python 一键出图.py 手册风 01 09 10   # 只出指定篇（两位编号）
    python 一键出图.py 全部              # 三套皮肤依次跑一遍

输出：每篇在 <风格>_<篇名>/images/ 下生成 1080×1440 PNG 与整篇 PDF。
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LABELS = {"党建版": "party", "剪贴板": "clipboard", "手册风": "handbook"}


def run_style(label, only):
    data = ROOT / f"测试_{label}" / "posts.json"
    if not data.exists():
        raise SystemExit(f"找不到数据文件：{data}")
    env = dict(os.environ, XHS_POSTS=str(data))
    steps = [
        ("渲染 HTML", [sys.executable, "scripts/render_core.py"]),
        ("导出图片", [sys.executable, "scripts/export_images.py", *only]),
        ("合规＋逻辑＋版式校验", [sys.executable, "scripts/audit.py"]),
    ]
    for name, cmd in steps:
        print(f"\n==== {label}｜{name} ====", flush=True)
        code = subprocess.run(cmd, cwd=ROOT, env=env).returncode
        if code != 0:
            raise SystemExit(f"{label}｜{name} 失败（退出码 {code}）")
    print(f"\n{label} 完成：图片在 {ROOT}\\<风格>_<篇名>\\images\\")


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        raise SystemExit(1)
    if args[0] == "全部":
        for label in LABELS:
            run_style(label, [])
        return
    label = args[0]
    if label not in LABELS:
        print(__doc__)
        raise SystemExit(1)
    only = [a for a in args[1:] if a.isdigit()]
    run_style(label, only)


if __name__ == "__main__":
    main()

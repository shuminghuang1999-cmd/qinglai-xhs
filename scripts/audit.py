"""版式校验：逐篇在无头浏览器里加载 index.html，查溢出、压线、重叠、缺图。

用法：python scripts/audit.py
"""
from pathlib import Path
import json
import os
import sys
import re
import subprocess
import urllib.parse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from browser import find_browser, browser_hint  # noqa: E402

ROOT = Path(os.environ.get("XHS_ROOT", Path(__file__).resolve().parents[1])).resolve()
EDGE = find_browser()
AUDIT = Path(__file__).resolve().parent / "audit" / "audit.html"


def posts():
    """与 render_core 一致：优先读 XHS_POSTS 指向的数据文件。"""
    path = Path(os.environ.get("XHS_POSTS", ROOT / "posts.json"))
    return json.loads(path.read_text(encoding="utf-8"))


def folders():
    data = posts()
    if data:
        return [p["folder"] for p in data]
    return sorted([p.name for p in ROOT.iterdir() if p.is_dir() and re.match(r"^\d\d_", p.name)])


def run(folder):
    page = (ROOT / folder / "index.html").as_uri()
    url = AUDIT.as_uri() + "?dir=" + urllib.parse.quote(folder) + "&src=" + urllib.parse.quote(page, safe="")
    result = subprocess.run(
        [str(EDGE), "--headless=new", "--disable-gpu", "--allow-file-access-from-files",
         "--virtual-time-budget=8000", "--dump-dom", url],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    match = re.search(r'<pre id="result">(.*?)</pre>', result.stdout, re.S)
    if not match:
        return {"dir": folder, "error": "no result block", "raw": result.stdout[-400:]}
    payload = match.group(1).replace("&quot;", '"').replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    try:
        return json.loads(payload)
    except Exception as exc:
        return {"dir": folder, "error": f"parse {exc}", "payload": payload[:400]}


def compliance_check():
    sys_path = str(Path(__file__).resolve().parent)
    if sys_path not in sys.path:
        sys.path.insert(0, sys_path)
    import compliance
    res = compliance.check_posts(posts())
    print(f"合规自测  block={len(res['errors'])}  warn={len(res['soft'])}")
    for e in res["errors"][:30]:
        print("   [BLOCK]", e["path"], e["hit"], "|", e["text"])
    for w in res["soft"][:20]:
        print("   [warn] ", w["path"], w["hit"], "|", w["text"])
    return len(res["errors"])


def logic_check():
    sys_path = str(Path(__file__).resolve().parent)
    if sys_path not in sys.path:
        sys.path.insert(0, sys_path)
    import logic_check as lc
    errs = lc.check_posts(posts())
    print(f"产品逻辑自测  issues={len(errs)}")
    for e in errs[:30]:
        print("   [LOGIC]", e["path"], "|", e["rule"], "|", e["text"])
    return len(errs)


def main():
    if not EDGE:
        raise SystemExit(browser_hint())
    total = compliance_check() + logic_check()
    for folder in folders():
        data = run(folder)
        issues = data.get("issues") or []
        total += len(issues)
        print(f"{folder}  pages={data.get('pages')}  issues={len(issues)}" + (f"  ERR={data.get('error')}" if data.get("error") else ""))
        for issue in issues[:40]:
            print("   ", json.dumps(issue, ensure_ascii=False))
    print("TOTAL ISSUES", total)


if __name__ == "__main__":
    main()

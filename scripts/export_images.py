"""把每篇 index.html 导出为整篇 PDF，再逐页渲染成 1080×1440 PNG。

先跑 render_core.py 生成 index.html，再跑本脚本出图。
"""
from pathlib import Path
import re
import subprocess
import sys

import pymupdf
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_core import POSTS, BRAND  # noqa: E402
from browser import find_browser, find_font, browser_hint  # noqa: E402

import os
ROOT = Path(os.environ.get("XHS_ROOT", Path(__file__).resolve().parent.parent)).resolve()
EDGE = find_browser()
FONT_PATH = find_font()


def load_font(size):
    if FONT_PATH:
        try:
            return ImageFont.truetype(FONT_PATH, size)
        except Exception:
            pass
    return ImageFont.load_default()


def safe_name(text, fallback):
    text = text.replace("/", "／")
    text = re.sub(r'[\\:*?"<>|]', "", text).strip()
    text = re.sub(r"\s+", "", text)
    return text[:18] or fallback


def export_pdf(post):
    if not EDGE:
        raise SystemExit(browser_hint())
    folder = ROOT / post["folder"]
    pdf = folder / f"图文_{post['no']:02d}.pdf"
    url = "file:///" + (folder / "index.html").as_posix()
    result = subprocess.run(
        [
            str(EDGE), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
            f"--print-to-pdf={pdf.as_posix()}", url,
        ],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if not pdf.exists():
        raise RuntimeError(f"PDF export failed: {post['folder']}\n{result.stderr[-600:]}")
    return pdf


def render_images(post, pdf):
    folder = ROOT / post["folder"]
    images = folder / "images"
    images.mkdir(exist_ok=True)
    keep = set()
    doc = pymupdf.open(pdf)
    expected = len(post["slides"]) + 1
    if doc.page_count != expected:
        raise RuntimeError(f"{post['folder']} page count {doc.page_count}, expected {expected}")
    names = ["封面"]
    names += [slide["title"] for slide in post["slides"]]
    paths = []
    for i, page in enumerate(doc):
        pix = page.get_pixmap(dpi=96, alpha=False)
        path = images / f"{i + 1:02d}_{safe_name(names[i], str(i + 1))}.png"
        pix.save(path)
        paths.append(path)
        keep.add(path.name)
    for old in sorted(images.glob("*.png")):
        if old.name not in keep:
            old.unlink()
    return paths


def contact_sheet(post, images):
    margin = 24
    col_w, col_h = 250, 370
    cols = min(4, len(images))
    rows = (len(images) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * col_w + margin * 2, rows * col_h + 64), "#dedcd4")
    draw = ImageDraw.Draw(canvas)
    font = load_font(17)
    draw.text((margin, 20), f"{post['no']:02d}  {post['title']} ｜ {len(images)} 张", fill="#173d32", font=font)
    for i, path in enumerate(images):
        im = Image.open(path).convert("RGB")
        im.thumbnail((col_w - 18, col_h - 50))
        x = margin + (i % cols) * col_w + (col_w - 18 - im.width) // 2
        y = 48 + (i // cols) * col_h
        canvas.paste(im, (x, y))
        draw.text((margin + (i % cols) * col_w + 8, y + im.height + 8), f"{i + 1:02d}", fill="#333333", font=font)
    out = ROOT / post["folder"] / "预览_总览.jpg"
    canvas.save(out, quality=92)
    return out


def cover_board(posts):
    covers = []
    for post in posts:
        im = Image.open(ROOT / post["folder"] / "images" / "01_封面.png").convert("RGB")
        im.thumbnail((250, 333))
        covers.append((post, im))
    cols, rows = 4, 2
    cell_w, cell_h = 270, 425
    canvas = Image.new("RGB", (cols * cell_w + 32, rows * cell_h + 78), "#e3e0d7")
    draw = ImageDraw.Draw(canvas)
    font = load_font(18)
    small = load_font(15)
    draw.text((18, 18), f"{BRAND} · 图文 {len(covers)} 篇", fill="#173d32", font=font)
    for i, (post, im) in enumerate(covers):
        x = 16 + (i % cols) * cell_w + (cell_w - im.width) // 2
        y = 60 + (i // cols) * cell_h
        canvas.paste(im, (x, y))
        head = f"{post['no']:02d}｜{post['kind']}｜"
        body = post["title"]
        draw.text((16 + (i % cols) * cell_w, y + im.height + 7), head, fill="#7b7f74", font=small)
        draw.text((16 + (i % cols) * cell_w, y + im.height + 26), body[:11], fill="#202620", font=small)
        draw.text((16 + (i % cols) * cell_w, y + im.height + 45), body[11:22], fill="#202620", font=small)
    out = ROOT / "封面总览.jpg"
    canvas.save(out, quality=92)
    return out


def main():
    only = [a for a in sys.argv[1:] if a.isdigit()]
    posts = [p for p in POSTS if not only or f"{p['no']:02d}" in only]
    all_images = {}
    for post in posts:
        print("EXPORT", post["folder"])
        pdf = export_pdf(post)
        images = render_images(post, pdf)
        sheet = contact_sheet(post, images)
        all_images[post["folder"]] = images
        print("  pages", len(images), "pdf", round(pdf.stat().st_size / 1024 / 1024, 2), "MB", "sheet", sheet.name)
    if not only:
        board = cover_board(POSTS)
        print("COVER BOARD", board)


if __name__ == "__main__":
    main()

"""生成发布清单.json，并把每篇图片复制到短路径暂存目录（文件名 01.png..）。

暂存目录由环境变量 XHS_STAGE 指定，缺省为系统盘下的 xhs 目录。
发布脚本读 发布清单.json 与暂存目录，改文案后重跑本脚本即可。
"""
import json
import os
import pathlib
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from render_core import POSTS  # noqa: E402
import compliance  # noqa: E402
import logic_check  # noqa: E402

def _default_stage():
    """暂存目录：Windows 用系统盘根目录下的 xhs，macOS / Linux 用 ~/xhs。"""
    drive = os.environ.get("SystemDrive")
    if drive:
        return os.path.join(drive + os.sep, "xhs")
    return os.path.join(os.path.expanduser("~"), "xhs")


DEFAULT_STAGE = _default_stage()


def main():
    root = pathlib.Path(os.environ.get("XHS_ROOT", pathlib.Path(__file__).resolve().parent.parent)).resolve()
    gate = compliance.check_posts(POSTS)
    if gate["errors"]:
        print(f"合规自测未通过：block {len(gate['errors'])} 处（先跑 python scripts/compliance.py --fix）")
        for e in gate["errors"][:20]:
            print("  [BLOCK]", e["path"], e["hit"], "|", e["text"])
        raise SystemExit(1)
    print(f"合规自测通过：block 0，warn {len(gate['soft'])}")
    logic_errs = logic_check.check_posts(POSTS)
    if logic_errs:
        print(f"产品逻辑自测未通过：{len(logic_errs)} 处（先看 references/产品矩阵_系列与单品.md）")
        for e in logic_errs[:20]:
            print("  [LOGIC]", e["path"], "|", e["rule"], "|", e["text"])
        raise SystemExit(1)
    print("产品逻辑自测通过：0 处问题")
    print("提醒：发布前还要过零克查词 → python scripts/lingke_check.py --all（首次先 --login）")
    base = pathlib.Path(os.environ.get("XHS_STAGE", DEFAULT_STAGE))
    out = []
    for post in POSTS:
        no = post["no"]
        body = "\n\n".join(post["caption"])
        tags = " ".join(post["tags"])
        title = post["title"]
        if len(title) > 20:
            raise SystemExit(f"{no:02d} 标题超 20 字：{title}（{len(title)}）")
        images = sorted((root / post["folder"] / "images").glob("*.png"))
        out.append({
            "no": no,
            "folder": post["folder"],
            "images_dir": str(base / f"{no:02d}"),
            "image_count": len(images),
            "title": title,
            "title_used": title,
            "title_len": len(title),
            "body": body,
            "body_len": len(body),
            "tags": tags,
            "tags_list": list(post["tags"]),
            "full": body + "\n\n" + tags,
            "full_len": len(body) + len(tags) + 2,
        })
        dst = base / f"{no:02d}"
        dst.mkdir(parents=True, exist_ok=True)
        for i, src in enumerate(images, 1):
            shutil.copy2(src, dst / f"{i:02d}.png")
        keep = {f"{i:02d}.png" for i in range(1, len(images) + 1)}
        extra = [f for f in sorted(dst.glob("*.png")) if f.name not in keep]
        for old in extra:
            old.unlink()

    (root / "发布清单.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    for o in out:
        flag = "OK" if o["full_len"] <= 1000 else "OVER"
        print(f"{o['no']:02d} 图{o['image_count']:2d} 标题{o['title_len']:2d}字 正文{o['body_len']:4d} 含标签{o['full_len']:4d} {flag}  {o['title']}")


if __name__ == "__main__":
    main()

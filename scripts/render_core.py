"""小红书图文渲染内核：POSTS 数据 → 每篇 index.html（1080×1440 页面）。

数据不在本文件里。POSTS 由同目录的 posts.json 提供，字段说明见 references/数据字段.md。
"""
from html import escape
import json
import os
from pathlib import Path

ROOT = Path(os.environ.get("XHS_ROOT", Path(__file__).resolve().parent.parent)).resolve()
ASSETS = Path(os.environ.get("XHS_ASSETS", ROOT / "assets" / "docx")).resolve()
BG = Path(os.environ.get("XHS_BG", ROOT / "assets" / "bg")).resolve()
FONT = "'PingFang SC','Microsoft YaHei','Noto Sans CJK SC',sans-serif"
SERIF = "'Songti SC','STSong','SimSun',serif"


def load_posts(path=None):
    path = Path(path or os.environ.get("XHS_POSTS", ROOT / "posts.json"))
    return json.loads(path.read_text(encoding="utf-8"))


POSTS = load_posts()

# 品牌与系列名来自 posts.meta.json，缺省用青来学院口径
_META = {}
_meta_path = ROOT / "posts.meta.json"
if _meta_path.exists():
    _META = json.loads(_meta_path.read_text(encoding="utf-8"))
BRAND = _META.get("brand", "青来学院 · 余村研学")
SERIES_LABEL = _META.get("series_label", {
    "A": "A 余村蝶变", "B": "B 青年入乡",
    "C": "C 党建团建与职工疗休养", "MIX": "A·B·C 全线",
})

def esc(text):
    return escape(str(text))


def tagify(tags):
    return " ".join(tags)


def strip_html(slide):
    photo = slide.get("photo")
    if not photo:
        return ""
    src, cap = photo
    side = slide.get("photo_side", "现场实拍")
    return (
        f'<figure class="page-strip"><img src="{image_path(src)}" alt="{esc(cap)}">'
        f'<figcaption><span>{esc(cap)}</span><span>{esc(side)}</span></figcaption></figure>'
    )


IMG_RE = __import__("re").compile(r"\.(?:jpe?g|png)$", __import__("re").I)


def _collect_images(obj, out):
    if isinstance(obj, str):
        if IMG_RE.search(obj) and obj not in out:
            out.append(obj)
    elif isinstance(obj, dict):
        for v in obj.values():
            _collect_images(v, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _collect_images(v, out)
    return out


def page_bg_html(post, index):
    pool = []
    _collect_images(post["cover"].get("image"), pool)
    for sl in post["slides"]:
        _collect_images(sl, pool)
    if not pool:
        return ""
    src = pool[(index - 2) % len(pool)]
    stem = Path(src).stem
    return f'<div class="page-bg"><img src="{bg_path(stem + ".jpg")}" alt=""></div>'


def decorate(html, slide, post=None, index=2):
    if post is not None and "inner-page" in html:
        bg = page_bg_html(post, index)
        if bg:
            html = html.replace('<div class="side-rail"></div>', bg + '<div class="side-rail"></div>', 1)
    if not slide.get("photo"):
        return html
    height = slide.get("photo_h", 300)
    html = html.replace('<section class="slide', f'<section style="--strip-h:{height}px" class="slide', 1)
    strip = strip_html(slide)
    marker = '<footer class="page-footer">'
    if marker in html:
        return html.replace(marker, strip + marker, 1)
    return html.replace('</section>', strip + '</section>', 1)


def _rel(target):
    """每篇 index.html 都在 ROOT/<folder>/ 下一层，素材路径统一以 ../ 起头；素材在项目外时退回 file://。"""
    try:
        return "../" + target.relative_to(ROOT).as_posix()
    except ValueError:
        return target.as_uri()


def image_path(filename):
    return _rel(ASSETS / filename)


def bg_path(filename):
    return _rel(BG / filename)


def page_footer(post, index, total):
    return (
        '<footer class="page-footer">'
        f'<span class="foot-brand">{esc(BRAND)}</span>'
        f'<span class="foot-mid">{esc(post["kind"])}图文 / {esc(post["foot_label"])}</span>'
        f'<span class="foot-num">{index:02d} / {total:02d}</span>'
        '</footer>'
    )


def page_top(post, series_label=None):
    return (
        '<header class="page-top">'
        f'<span class="top-brand">{esc(BRAND)}</span>'
        f'<span class="top-series">{esc(series_label or post["top_label"])}</span>'
        '</header>'
    )


def head_block(kicker, title, sub):
    return (
        '<div class="inner-head">'
        f'<p class="kicker">{esc(kicker)}</p>'
        f'<h2>{title}</h2>'
        f'<p class="inner-sub">{esc(sub)}</p>'
        '</div>'
    )


def cover_html(post):
    c = post["cover"]
    facts = "".join(f'<span><i></i>{esc(f)}</span>' for f in c["facts"])
    size = f' style="font-size:{c["hook_size"]}px"' if c.get("hook_size") else ""
    st = []
    if c.get("pos"):
        st.append(f'object-position:{c["pos"]}')
    if c.get("zoom"):
        z = float(str(c["zoom"]).strip("%")) / 100
        origin = c.get("pos") or "center"
        st.append(f'transform:scale({z});transform-origin:{origin}')
    if c.get("bright"):
        st.append(f'filter:brightness({c["bright"]}) saturate(1.04)')
    pos = f' style="{";".join(st)}"' if st else ""
    return f'''
<section class="slide cover theme-{post["theme"]}">
  <figure class="cover-bg"><img src="{image_path(c["image"])}" alt="{esc(c["alt"])}"{pos}></figure>
  <div class="cover-shade"></div>
  <div class="cover-topline">
    <span class="brand">{esc(BRAND)}</span>
    <span class="badge">{esc(c["badge"])}</span>
  </div>
  <div class="cover-wrap">
    <p class="cover-kicker">{esc(c["kicker"])}</p>
    <h1 class="cover-title"{size}>{c["hook"]}</h1>
    <p class="cover-sub">{esc(c["sub"])}</p>
    <div class="cover-facts">{facts}</div>
  </div>
  {page_footer(post, 1, len(post["slides"]) + 1)}
</section>'''


def cards_html(post, slide, index):
    cards = []
    for pos, card in enumerate(slide["cards"], 1):
        if card.get("thumb"):
            side = f'<div class="card-thumb"><img src="{image_path(card["thumb"])}" alt="{esc(card["title"])}"></div>'
            cls = "info-card has-thumb"
        else:
            side = f'<div class="card-index">{pos:02d}</div>'
            cls = "info-card"
        cards.append(f'''
    <article class="{cls}">
      <div class="card-tag">{esc(card["tag"])}</div>
      <div class="card-main">
        <h3>{esc(card["title"])}</h3>
        <p>{esc(card["body"])}</p>
        <div class="card-meta">{esc(card["meta"])}</div>
      </div>
      {side}
    </article>''')
    aside = ""
    if slide.get("aside"):
        label, text = slide["aside"]
        aside = f'\n    <div class="cards-aside"><span>{esc(label)}</span><p>{esc(text)}</p></div>'
    return f'''
<section class="slide theme-{post["theme"]} inner-page">
  <div class="side-rail"></div>
  {page_top(post)}
  {head_block(slide["kicker"], slide["title"], slide["sub"])}
  <main class="cards">{''.join(cards)}{aside}</main>
  {page_footer(post, index, len(post["slides"]) + 1)}
</section>'''


def route_item(item):
    if isinstance(item, (list, tuple)):
        head, sub = item
        return f'<li><div class="route-copy"><strong>{esc(head)}</strong><small>{esc(sub)}</small></div></li>'
    return f'<li><div class="route-copy"><strong>{esc(item)}</strong></div></li>'


def routes_html(post, slide, index):
    groups = []
    row = slide.get("row_min", 80)
    for group in slide["groups"]:
        items = "".join(route_item(item) for item in group["items"])
        groups.append(f'''
    <div class="route-group" style="flex:{len(group["items"])};min-height:calc(56px + {len(group["items"]) * row}px)">
      <div class="route-band">
        <span class="band-letter">{esc(group["letter"])}</span>
        <span class="band-name">{esc(group["title"])}</span>
        <span class="band-count">{esc(group["count"])}</span>
      </div>
      <ul class="route-items">{items}</ul>
    </div>''')
    return f'''
<section class="slide theme-{post["theme"]} inner-page">
  <div class="side-rail"></div>
  {page_top(post)}
  {head_block(slide["kicker"], slide["title"], slide["sub"])}
  <main class="route-groups{' compact' if slide.get("photo") else ''}">{''.join(groups)}</main>
  {page_footer(post, index, len(post["slides"]) + 1)}
</section>'''


def time_html(post, slide, index):
    rows = []
    for pos, (duration, title, meta) in enumerate(slide["times"], 1):
        rows.append(f'''
    <article class="time-row">
      <div class="time-no">{pos:02d}</div>
      <div class="time-duration">{esc(duration)}</div>
      <div class="time-copy"><h3>{esc(title)}</h3><p>{esc(meta)}</p></div>
    </article>''')
    return f'''
<section class="slide theme-{post["theme"]} inner-page">
  <div class="side-rail"></div>
  {page_top(post)}
  {head_block(slide["kicker"], slide["title"], slide["sub"])}
  <main class="time-list">{''.join(rows)}</main>
  {page_footer(post, index, len(post["slides"]) + 1)}
</section>'''


def schedule_html(post, slide, index):
    rows = []
    for time, title, detail, note in slide["rows"]:
        rows.append(f'''
    <div class="schedule-row">
      <div class="schedule-time">{esc(time)}</div>
      <div class="schedule-copy"><h3>{esc(title)}</h3><p>{esc(detail)}</p></div>
      <div class="schedule-note">{esc(note)}</div>
    </div>''')
    dense = " dense" if len(slide["rows"]) > 6 else ""
    return f'''
<section class="slide theme-{post["theme"]} inner-page">
  <div class="side-rail"></div>
  {page_top(post)}
  {head_block(slide["kicker"], slide["title"], slide["sub"])}
  <main class="schedule{dense}">
    <div class="schedule-head"><span>时间</span><span>行程与内容</span><span>备注</span></div>
    {''.join(rows)}
  </main>
  <p class="inner-note">{esc(slide["note"])}</p>
  {page_footer(post, index, len(post["slides"]) + 1)}
</section>'''


def phases_html(post, slide, index):
    left = "".join(f'<li>{esc(x)}</li>' for x in slide["left_lines"])
    right = "".join(f'<li>{esc(x)}</li>' for x in slide["right_lines"])
    return f'''
<section class="slide theme-{post["theme"]} inner-page">
  <div class="side-rail"></div>
  {page_top(post)}
  {head_block(slide["kicker"], slide["title"], slide["sub"])}
  <main class="phase-board">
    <section class="phase half"><span class="phase-label">AM</span><h3>{esc(slide["left_title"])}</h3><ul>{left}</ul><p class="phase-meta">{esc(slide.get("left_meta", ""))}</p></section>
    <section class="phase half"><span class="phase-label">PM</span><h3>{esc(slide["right_title"])}</h3><ul>{right}</ul><p class="phase-meta">{esc(slide.get("right_meta", ""))}</p></section>
  </main>
  <p class="inner-note">{esc(slide["note"])}</p>
  {page_footer(post, index, len(post["slides"]) + 1)}
</section>'''


def day_html(post, slide, index):
    rows = []
    for time, title, detail in slide["days"]:
        rows.append(f'''
    <div class="day-row">
      <div class="day-time">{esc(time)}</div>
      <div class="day-copy"><h3>{esc(title)}</h3><p>{esc(detail)}</p></div>
    </div>''')
    return f'''
<section class="slide theme-{post["theme"]} inner-page">
  <div class="side-rail"></div>
  {page_top(post)}
  {head_block(slide["kicker"], slide["title"], slide["sub"])}
  <main class="day-list">{''.join(rows)}</main>
  <p class="inner-note">{esc(slide["note"])}</p>
  {page_footer(post, index, len(post["slides"]) + 1)}
</section>'''


def overview_html(post, slide, index):
    days = []
    for pos, day in enumerate(slide["days"], 1):
        points = "".join(f'<li>{esc(x)}</li>' for x in day["points"])
        if day.get("thumb"):
            side = f'<div class="day-thumb"><img src="{image_path(day["thumb"])}" alt="{esc(day["title"])}"></div>'
            cls = "overview-day has-thumb"
        else:
            side = f'<div class="overview-index">{pos:02d}</div>'
            cls = "overview-day"
        days.append(f'''
    <section class="{cls}">
      <div class="overview-badge">{esc(day["day"])}</div>
      <div class="overview-copy"><h3>{esc(day["title"])}</h3><ul>{points}</ul></div>
      {side}
    </section>''')
    return f'''
<section class="slide theme-{post["theme"]} inner-page">
  <div class="side-rail"></div>
  {page_top(post)}
  {head_block(slide["kicker"], slide["title"], slide["sub"])}
  <main class="overview-list">{''.join(days)}</main>
  {page_footer(post, index, len(post["slides"]) + 1)}
</section>'''


def cta_html(post, slide, index):
    steps = "".join(f'<li><span>{pos:02d}</span>{esc(step)}</li>' for pos, step in enumerate(slide["steps"], 1))
    return f'''
<section class="slide theme-{post["theme"]} inner-page cta-page">
  <div class="side-rail"></div>
  {page_top(post)}
  {head_block(slide["kicker"], slide["title"], slide["sub"])}
  <main class="cta-wrap">
    <ol class="cta-steps">{steps}</ol>
    <div class="cta-card">
      <span class="cta-eyebrow">下一步</span>
      <strong>{esc(slide["badge"])}</strong>
      <p>团队定制 · 路线咨询 · 商务合作</p>
    </div>
  </main>
  <p class="cta-note">{esc(slide["note"])}</p>
  {page_footer(post, index, len(post["slides"]) + 1)}
</section>'''


def gallery_html(post, slide, index):
    shots = []
    for src, label, cap in slide["shots"]:
        shots.append(f'''
    <figure class="shot">
      <img src="{image_path(src)}" alt="{esc(cap)}">
      <figcaption><span class="shot-tag">{esc(label)}</span><span class="shot-cap">{esc(cap)}</span></figcaption>
    </figure>''')
    return f'''
<section class="slide theme-{post["theme"]} inner-page">
  <div class="side-rail"></div>
  {page_top(post)}
  {head_block(slide["kicker"], slide["title"], slide["sub"])}
  <main class="gallery">{''.join(shots)}</main>
  <p class="inner-note">{esc(slide["note"])}</p>
  {page_footer(post, index, len(post["slides"]) + 1)}
</section>'''


def outcome_html(post, slide, index):
    cards = []
    for pos, (head, body, thumb) in enumerate(slide["got"], 1):
        media = f'<div class="gain-media"><img src="{image_path(thumb)}" alt="{esc(head)}"></div>'
        cards.append(f'''
    <article class="gain">
      {media}
      <div class="gain-body">
        <span class="gain-no">带走 {pos:02d}</span>
        <h3>{esc(head)}</h3>
        <p>{esc(body)}</p>
      </div>
    </article>''')
    items = "".join(f'<li>{esc(x)}</li>' for x in slide["learn"])
    return f'''
<section class="slide theme-{post["theme"]} inner-page">
  <div class="side-rail"></div>
  {page_top(post)}
  {head_block(slide["kicker"], slide["title"], slide["sub"])}
  <main class="outcome">
    <section class="gain-grid">{''.join(cards)}</section>
    <section class="learn-band">
      <span class="learn-label">这一趟<br>学到什么</span>
      <ul class="learn-list">{items}</ul>
    </section>
  </main>
  <p class="inner-note">{esc(slide["note"])}</p>
  {page_footer(post, index, len(post["slides"]) + 1)}
</section>'''


def faculty_html(post, slide, index):
    people = []
    for name, role, line, course in slide["people"]:
        people.append(f'''
    <article class="teacher">
      <div class="teacher-mark">{esc(name[:1])}</div>
      <div class="teacher-main">
        <h3>{esc(name)}<span class="teacher-role">{esc(role)}</span></h3>
        <p class="teacher-line">{esc(line)}</p>
        <div class="teacher-course">{esc(course)}</div>
      </div>
    </article>''')
    more = ""
    if slide.get("more"):
        more = f'\n    <div class="faculty-more"><span>可按主题邀请</span><p>{esc(slide["more"])}</p></div>'
    return f'''
<section class="slide theme-{post["theme"]} inner-page">
  <div class="side-rail"></div>
  {page_top(post)}
  {head_block(slide["kicker"], slide["title"], slide["sub"])}
  <main class="faculty">
    <div class="teacher-grid">{''.join(people)}</div>
    <div class="faculty-aside"><span>{esc(slide["aside"][0])}</span><p>{esc(slide["aside"][1])}</p></div>{more}
  </main>
  {page_footer(post, index, len(post["slides"]) + 1)}
</section>'''


def service_html(post, slide, index):
    svc = []
    for pos, (head, body) in enumerate(slide["services"], 1):
        svc.append(f'''
      <li>
        <span class="svc-no">{pos:02d}</span>
        <div><h3>{esc(head)}</h3><p>{esc(body)}</p></div>
      </li>''')
    std = "".join(
        f'<div class="std-row"><span>{esc(label)}</span><strong>{esc(value)}</strong></div>'
        for label, value in slide["standards"]
    )
    return f'''
<section class="slide theme-{post["theme"]} inner-page">
  <div class="side-rail"></div>
  {page_top(post)}
  {head_block(slide["kicker"], slide["title"], slide["sub"])}
  <main class="service">
    <section class="svc-col">
      <p class="svc-head">服务内容</p>
      <ul class="svc-list">{''.join(svc)}</ul>
    </section>
    <section class="std-col">
      <p class="std-head">执行标准</p>
      {std}
    </section>
  </main>
  <p class="inner-note">{esc(slide["note"])}</p>
  {page_footer(post, index, len(post["slides"]) + 1)}
</section>'''


RENDERERS = {
    "cards": cards_html,
    "routes": routes_html,
    "time": time_html,
    "schedule": schedule_html,
    "phases": phases_html,
    "day": day_html,
    "overview": overview_html,
    "cta": cta_html,
    "gallery": gallery_html,
    "outcome": outcome_html,
    "faculty": faculty_html,
    "service": service_html,
}


CSS = r'''
*{box-sizing:border-box}
html,body{margin:0;padding:0;background:#d2d1ca;color:#111}
body{font-family:'PingFang SC','Microsoft YaHei','Noto Sans CJK SC',sans-serif;-webkit-print-color-adjust:exact;print-color-adjust:exact}
:root{
  --paper:#0e1712;--paper-deep:#16221b;--ink:#ffffff;--muted:rgba(255,255,255,.70);
  --line:rgba(255,255,255,.22);--soft:rgba(255,255,255,.12);--pink:#f27c9e;--pink-ink:#f7b8c9;
  --accent:#f27c9e;--tint:rgba(255,255,255,.10);
}
.theme-a,.theme-b,.theme-c,.theme-mix{--accent:#f27c9e;--tint:rgba(255,255,255,.10)}
.slide{--strip-h:0px;position:relative;width:1080px;height:1440px;margin:22px auto;background:var(--paper);overflow:hidden;color:var(--ink)}
.side-rail{position:absolute;left:0;top:0;bottom:0;width:14px;background:var(--accent)}
.page-top{position:absolute;left:76px;right:66px;top:42px;display:flex;justify-content:space-between;align-items:center;padding-bottom:16px;border-bottom:1px solid var(--line);font-size:21px;font-weight:700;letter-spacing:.065em}
.top-brand{color:var(--ink)}
.top-series{color:var(--accent)}
.page-footer{position:absolute;left:76px;right:66px;bottom:34px;display:grid;grid-template-columns:1.2fr 1fr auto;align-items:end;gap:20px;padding-top:12px;border-top:1px solid var(--line);font-size:20px;color:var(--muted);letter-spacing:.05em}
.foot-brand{color:var(--accent);font-weight:800}
.foot-mid{text-align:center}
.foot-num{font-family:'Georgia',serif;color:var(--ink);font-size:22px;letter-spacing:.02em}
.kicker{font-size:21px;line-height:1.4;font-weight:800;letter-spacing:.14em;color:var(--accent)}
.cover{position:relative;display:block;padding:0;overflow:hidden;background:#101a15}
.cover-bg{position:absolute;left:0;top:0;right:0;bottom:0;margin:0;overflow:hidden}
.cover-bg img{display:block;width:100%;height:100%;object-fit:cover;filter:saturate(1.05) contrast(1.06)}
.cover-shade{position:absolute;left:0;top:0;right:0;bottom:0;background:linear-gradient(180deg,rgba(11,20,16,.72) 0%,rgba(11,20,16,.16) 22%,rgba(11,20,16,.34) 40%,rgba(11,20,16,.78) 58%,rgba(11,20,16,.93) 78%,rgba(11,20,16,.97) 100%)}
.cover-wrap{position:absolute;left:0;right:0;bottom:126px;padding:0 66px 0 76px;color:#fff}
.cover-topline{position:absolute;left:76px;right:66px;top:46px;display:flex;justify-content:space-between;align-items:center;padding-bottom:16px;border-bottom:1px solid rgba(255,255,255,.30)}
.brand{font-size:21px;font-weight:800;letter-spacing:.06em;color:var(--accent)}
.cover .brand{color:#fff;text-shadow:0 2px 10px rgba(0,0,0,.4)}
.badge{display:inline-block;padding:8px 14px;background:var(--pink);color:#1b1b1b;font-size:20px;line-height:1.2;font-weight:900;letter-spacing:.02em}
.cover-kicker{margin:0;font-size:26px;font-weight:900;letter-spacing:.06em;color:#fff;text-shadow:0 2px 10px rgba(0,0,0,.45)}
.cover-kicker:before{content:"";display:inline-block;width:22px;height:4px;margin-right:12px;vertical-align:6px;background:var(--pink)}
.cover-title{margin:18px 0 0;font-size:104px;line-height:1.04;letter-spacing:-.05em;font-weight:900;max-width:930px;text-shadow:0 6px 30px rgba(0,0,0,.32)}
.cover-sub{width:820px;margin:24px 0 0;font-size:31px;line-height:1.6;font-weight:500;letter-spacing:.005em;color:rgba(255,255,255,.95);text-shadow:0 2px 14px rgba(0,0,0,.4)}
.cover-facts{display:flex;gap:12px;margin-top:28px;flex-wrap:wrap}
.cover-facts span{display:inline-flex;align-items:center;gap:9px;padding:10px 15px;border:1px solid rgba(255,255,255,.55);background:rgba(255,255,255,.95);color:#16241c;font-size:23px;font-weight:850;line-height:1.25}
.cover-facts i{display:block;width:7px;height:7px;background:var(--pink);border-radius:50%}
.cover .page-footer{left:76px;right:66px;bottom:28px;padding-top:12px;color:rgba(255,255,255,.74);border-top:1px solid rgba(255,255,255,.24)}
.cover .page-footer .foot-num{color:#fff}
.inner-page{padding:0}
.inner-head{position:absolute;left:76px;right:66px;top:113px}
.inner-head h2{max-width:900px;margin:15px 0 0;font-size:60px;line-height:1.16;letter-spacing:-.045em;font-weight:900}
.inner-sub{max-width:840px;margin:14px 0 0;font-size:29px;line-height:1.55;color:var(--muted)}
.inner-head:after{content:"";display:block;width:100%;height:1px;background:var(--line);margin-top:23px}
.inner-note{position:absolute;left:76px;right:66px;bottom:calc(79px + var(--strip-h));margin:0;padding-top:11px;border-top:1px solid var(--line);font-size:24px;line-height:1.5;color:var(--muted)}
/* page photo strip */
.page-strip{position:absolute;left:0;right:0;bottom:140px;height:var(--strip-h);margin:0;overflow:hidden;background:var(--tint);border-top:2px solid var(--ink);border-bottom:1px solid var(--line)}
.page-strip img{display:block;width:100%;height:100%;object-fit:cover;object-position:center 32%;filter:saturate(.94) contrast(1.02)}
.page-strip figcaption{position:absolute;left:76px;right:66px;bottom:0;display:flex;justify-content:space-between;padding:11px 0;font-size:20px;line-height:1.3;font-weight:700;color:var(--ink);background:rgba(244,239,226,.94);border-top:1px solid var(--line)}
.page-strip figcaption span:last-child{color:var(--accent)}
/* cards with photo */
.info-card.has-thumb{grid-template-columns:94px 1fr 196px}
.card-thumb{position:relative;overflow:hidden;border-left:1px solid var(--ink);background:var(--paper-deep)}
.card-thumb img{display:block;width:100%;height:100%;object-fit:cover;filter:saturate(.94)}
.overview-day.has-thumb{grid-template-columns:122px 1fr 168px}
.day-thumb{position:relative;overflow:hidden;border-left:1px solid var(--ink);background:var(--paper-deep)}
.day-thumb img{display:block;width:100%;height:100%;object-fit:cover;filter:saturate(.94)}
/* cards */
.cards{position:absolute;left:76px;right:66px;top:399px;bottom:calc(150px + var(--strip-h));display:flex;flex-direction:column;justify-content:flex-start;gap:16px}
.info-card{flex:1 1 0;display:grid;grid-template-columns:94px 1fr 48px;align-items:stretch;border:1.5px solid var(--ink);background:rgba(255,255,255,.18);min-height:190px;max-height:322px}
.cards-aside{flex:0 0 auto;margin-top:auto;display:flex;gap:18px;align-items:baseline;padding:20px 22px;background:var(--tint);border-top:2px solid var(--ink);border-bottom:1px solid var(--line)}
.cards-aside span{flex:0 0 auto;font-size:21px;font-weight:900;letter-spacing:.08em;color:var(--accent)}
.cards-aside p{margin:0;font-size:27px;line-height:1.55;color:#28322b}
.card-tag{display:flex;align-items:center;justify-content:center;padding:12px;background:var(--accent);color:#fff;font-size:29px;font-weight:900;line-height:1.1;text-align:center}
.card-main{padding:19px 24px;display:flex;flex-direction:column;justify-content:center;min-width:0}
.card-main h3{margin:0;font-size:36px;line-height:1.28;font-weight:900}
.card-main p{margin:9px 0 0;font-size:28px;line-height:1.55;color:#28322b}
.card-meta{margin-top:11px;font-size:25px;line-height:1.4;color:var(--accent);font-weight:750}
.card-index{display:flex;align-items:flex-start;justify-content:center;padding-top:18px;font-family:Georgia,serif;font-size:21px;color:var(--muted)}
/* route groups */
.route-groups{position:absolute;left:76px;right:66px;top:372px;bottom:calc(148px + var(--strip-h));display:flex;flex-direction:column;border-top:2px solid var(--ink);overflow:hidden}
.route-group{display:flex;flex-direction:column;flex:1;min-height:0}
.route-band{display:flex;align-items:baseline;gap:13px;padding:12px 10px;background:var(--tint);border-bottom:1px solid var(--ink)}
.route-group:not(:first-child) .route-band{margin-top:11px}
.route-groups.compact .route-band{padding:9px 10px}
.route-groups.compact .route-items li{padding:9px 10px}
.band-letter{font-family:Georgia,serif;font-size:31px;font-weight:700;color:var(--accent);line-height:1}
.band-name{font-size:30px;line-height:1.3;font-weight:850}
.band-count{margin-left:auto;font-size:22px;color:var(--muted);font-weight:800;letter-spacing:.04em}
.route-items{display:flex;flex-direction:column;flex:1;min-height:0;margin:0;padding:0;list-style:none}
.route-items li{display:flex;align-items:flex-start;gap:14px;flex:1;padding:11px 10px;border-bottom:1px solid var(--soft);font-size:28px;line-height:1.42}
.route-items li:before{content:"";flex:0 0 auto;width:8px;height:8px;margin-top:11px;background:var(--pink)}
.route-copy{display:flex;flex-direction:column;gap:5px;min-width:0}
.route-copy strong{font-size:28px;line-height:1.4;font-weight:750}
.route-copy small{font-size:24px;line-height:1.45;color:var(--muted);font-weight:500}
.route-group:last-child .route-items li:last-child{border-bottom:0}
/* time */
.time-list{position:absolute;left:76px;right:66px;top:400px;bottom:calc(148px + var(--strip-h));display:flex;flex-direction:column;border-top:2px solid var(--ink)}
.time-row{display:grid;grid-template-columns:56px 166px 1fr;align-items:center;flex:1;border-bottom:1px solid var(--line);gap:20px;padding:11px 0}
.time-no{font-family:Georgia,serif;font-size:21px;color:var(--muted)}
.time-duration{font-size:37px;font-weight:900;line-height:1.2;color:var(--accent)}
.time-copy h3{margin:0;font-size:29px;line-height:1.35;font-weight:800}
.time-copy p{margin:5px 0 0;font-size:25px;line-height:1.4;color:var(--muted)}
/* schedule */
.schedule{position:absolute;left:76px;right:66px;top:366px;bottom:calc(152px + var(--strip-h));border-top:2px solid var(--ink)}
.schedule-head,.schedule-row{display:grid;grid-template-columns:162px 1fr 126px;gap:16px}
.schedule-head{padding:10px 0;border-bottom:1px solid var(--ink);font-size:21px;font-weight:800;letter-spacing:.06em;color:var(--accent)}
.schedule-row{min-height:112px;align-items:start;padding:14px 0;border-bottom:1px solid var(--soft)}
.schedule-time{font-size:25px;line-height:1.4;font-weight:850;color:var(--accent);font-variant-numeric:tabular-nums}
.schedule-copy h3{margin:0;font-size:29px;line-height:1.3;font-weight:850}
.schedule-copy p{margin:5px 0 0;font-size:25px;line-height:1.47;color:#303832}
.schedule-note{font-size:22px;line-height:1.38;text-align:right;color:var(--muted)}
.schedule.dense .schedule-row{min-height:89px;padding:10px 0}
.schedule.dense .schedule-copy h3{font-size:28px}
.schedule.dense .schedule-copy p{font-size:24px;line-height:1.38}
.schedule.dense .schedule-time,.schedule.dense .schedule-note{font-size:22px}
/* phases */
.phase-board{position:absolute;left:76px;right:66px;top:395px;bottom:calc(178px + var(--strip-h));display:grid;grid-template-columns:1fr 1fr;border:1.5px solid var(--ink)}
.phase{padding:28px 26px 24px;min-width:0;display:flex;flex-direction:column}
.phase+.phase{border-left:1px solid var(--ink)}
.phase-label{display:inline-block;align-self:flex-start;padding:6px 9px;background:var(--accent);color:#fff;font-family:Georgia,serif;font-size:20px;letter-spacing:.1em}
.phase h3{margin:24px 0 0;font-size:38px;line-height:1.3;font-weight:900}
.phase ul{flex:1;margin:0;padding:0;list-style:none;display:flex;flex-direction:column;justify-content:center}
.phase li{position:relative;margin:0 0 24px;padding-left:22px;font-size:29px;line-height:1.55;color:#263028}
.phase li:last-child{margin-bottom:0}
.phase-meta{margin:auto 0 0;padding-top:16px;border-top:1px solid var(--line);font-size:24px;line-height:1.5;color:var(--muted)}
.phase li:before{content:"";position:absolute;left:0;top:10px;width:7px;height:7px;background:var(--pink);border-radius:50%}
/* day */
.day-list{position:absolute;left:76px;right:66px;top:374px;bottom:calc(152px + var(--strip-h));display:flex;flex-direction:column;border-top:2px solid var(--ink)}
.day-row{display:grid;grid-template-columns:178px 1fr;gap:18px;align-items:center;flex:1;border-bottom:1px solid var(--line);padding:9px 0;min-height:0}
.day-time{font-size:22px;line-height:1.35;font-weight:850;color:var(--accent);font-variant-numeric:tabular-nums}
.day-copy h3{margin:0;font-size:29px;line-height:1.32;font-weight:850}
.day-copy p{margin:4px 0 0;font-size:24px;line-height:1.4;color:var(--muted)}
/* overview */
.overview-list{position:absolute;left:76px;right:66px;top:390px;bottom:calc(148px + var(--strip-h));display:flex;flex-direction:column;gap:10px}
.overview-day{flex:1;display:grid;grid-template-columns:122px 1fr 38px;border:1.5px solid var(--ink);min-height:0}
.overview-badge{display:flex;align-items:center;justify-content:center;padding:12px;border-right:1px solid var(--ink);background:var(--accent);color:#fff;font-family:Georgia,serif;font-size:25px;line-height:1.2;letter-spacing:.03em;text-align:center}
.overview-copy{padding:13px 19px;display:flex;flex-direction:column;justify-content:center;min-width:0}
.overview-copy h3{margin:0 0 7px;font-size:30px;line-height:1.3;font-weight:900}
.overview-copy ul{margin:0;padding:0;list-style:none;display:grid;grid-template-columns:1fr 1fr;gap:5px 17px}
.overview-copy li{position:relative;padding-left:12px;font-size:24px;line-height:1.42;color:#303832}
.overview-copy li:before{content:"·";position:absolute;left:0;color:var(--accent);font-weight:900}
.overview-index{padding-top:13px;text-align:center;font-family:Georgia,serif;font-size:20px;color:var(--muted)}
/* cta */
.cta-wrap{position:absolute;left:76px;right:66px;top:398px;bottom:calc(185px + var(--strip-h));display:grid;grid-template-columns:1.22fr .78fr;gap:17px}
.cta-steps{display:flex;flex-direction:column;justify-content:space-between;gap:9px;margin:0;padding:0;list-style:none}
.cta-steps li{display:grid;grid-template-columns:58px 1fr;align-items:center;flex:1;border-top:1px solid var(--ink);font-size:28px;line-height:1.45;font-weight:700}
.cta-steps li span{font-family:Georgia,serif;font-size:21px;font-weight:400;color:var(--accent)}
.cta-card{display:flex;flex-direction:column;justify-content:space-between;padding:30px 26px;background:var(--accent);color:#fff}
.cta-eyebrow{font-size:20px;letter-spacing:.16em;opacity:.75}
.cta-card strong{font-size:37px;line-height:1.38;font-weight:900}
.cta-card strong{margin:14px 0 18px;font-size:39px;line-height:1.3;font-weight:900}
.cta-card p{font-size:24px;line-height:1.55;opacity:.82}
.cta-note{position:absolute;left:76px;right:66px;bottom:calc(80px + var(--strip-h));margin:0;padding-top:11px;border-top:1px solid var(--line);font-size:24px;line-height:1.5;color:var(--muted)}
.badge,.cover-facts span,.card-tag,.phase-label,.overview-badge,.cta-card{box-shadow:none}
/* gallery 四宫格剪影 */
.gallery{position:absolute;left:76px;right:66px;top:392px;bottom:160px;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));grid-template-rows:repeat(2,minmax(0,1fr));gap:14px}
.shot{position:relative;margin:0;overflow:hidden;background:var(--tint);border:1.5px solid var(--ink);min-height:0}
.shot img{position:absolute;left:0;right:0;top:0;width:100%;height:calc(100% - 66px);object-fit:cover;filter:saturate(.95) contrast(1.03)}
.shot figcaption{position:absolute;left:0;right:0;bottom:0;height:66px;display:flex;align-items:center;gap:9px;padding:0 10px;background:var(--tint);border-top:1px solid var(--ink)}
.shot-tag{flex:0 0 auto;padding:4px 8px;background:var(--accent);color:#fff;font-size:20px;line-height:1.25;font-weight:900;letter-spacing:.02em}
.shot-cap{font-size:20px;line-height:1.24;font-weight:700;color:#20291f}
/* outcome 课程收获 */
.outcome{position:absolute;left:76px;right:66px;top:392px;bottom:160px;display:grid;grid-template-columns:1fr 322px;gap:16px}
.gain-grid{display:flex;flex-direction:column;gap:14px;min-height:0}
.gain{flex:1 1 0;display:grid;grid-template-columns:158px 1fr;border:1.5px solid var(--ink);background:rgba(255,255,255,.2);min-height:0}
.gain-media{position:relative;overflow:hidden;border-right:1px solid var(--ink);background:var(--paper-deep)}
.gain-media img{position:absolute;inset:0;display:block;width:100%;height:100%;object-fit:cover;filter:saturate(.94)}
.gain-body{padding:20px 22px;display:flex;flex-direction:column;justify-content:center;min-width:0}
.gain-no{font-size:20px;font-weight:900;letter-spacing:.1em;color:var(--accent)}
.gain-body h3{margin:10px 0 0;font-size:34px;line-height:1.28;font-weight:900}
.gain-body p{margin:9px 0 0;font-size:25px;line-height:1.55;color:#28322b}
.learn-band{display:flex;flex-direction:column;padding:26px 24px 22px;background:var(--tint);border-top:3px solid var(--ink);border-bottom:1px solid var(--line);min-height:0}
.learn-label{font-size:22px;line-height:1.45;font-weight:900;letter-spacing:.1em;color:var(--accent);padding-bottom:14px;border-bottom:1px solid var(--line)}
.learn-list{display:flex;flex-direction:column;justify-content:center;flex:1 1 auto;gap:19px;margin:0;padding:0;list-style:none}
.learn-list li{position:relative;padding-left:31px;font-size:27px;line-height:1.5;color:#222c24;font-weight:650}
.learn-list li:before{content:"";position:absolute;left:0;top:8px;width:15px;height:8px;border-left:2.5px solid var(--accent);border-bottom:2.5px solid var(--accent);transform:rotate(-45deg)}
/* faculty 讲师 */
.faculty{position:absolute;left:76px;right:66px;top:392px;bottom:148px;display:flex;flex-direction:column;gap:14px}
.teacher-grid{display:flex;flex-direction:column;gap:14px;flex:1 1 auto;min-height:0}
.teacher{flex:1 1 0;display:grid;grid-template-columns:130px 1fr;align-items:stretch;border:1.5px solid var(--ink);background:rgba(255,255,255,.2);min-height:0}
.teacher-mark{display:flex;align-items:center;justify-content:center;background:var(--accent);color:#fff;font-size:64px;line-height:1;font-weight:900;letter-spacing:-.04em}
.teacher-main{padding:18px 22px;display:flex;flex-direction:column;justify-content:center;min-width:0}
.teacher h3{margin:0;display:flex;align-items:baseline;flex-wrap:wrap;gap:14px;font-size:38px;line-height:1.22;font-weight:900;letter-spacing:-.02em}
.teacher-role{font-size:22px;line-height:1.4;font-weight:800;color:var(--accent);letter-spacing:0}
.teacher-line{margin:9px 0 0;font-size:25px;line-height:1.5;color:#28322b}
.teacher-course{margin:11px 0 0;padding-top:10px;border-top:1px solid var(--line);font-size:21px;line-height:1.4;color:var(--muted);font-weight:650}
.faculty-aside{flex:0 0 auto;display:flex;gap:16px;align-items:baseline;padding:16px 20px;background:var(--tint);border-top:2px solid var(--ink);border-bottom:1px solid var(--line)}
.faculty-aside span{flex:0 0 auto;font-size:21px;font-weight:900;letter-spacing:.08em;color:var(--accent)}
.faculty-aside p{margin:0;font-size:22px;line-height:1.5;color:#28322b}
.faculty-more{flex:0 0 auto;display:flex;gap:16px;align-items:baseline;padding:15px 20px;border:1px solid var(--line);background:rgba(255,255,255,.16)}
.faculty-more span{flex:0 0 auto;font-size:21px;font-weight:900;letter-spacing:.06em;color:var(--muted)}
.faculty-more p{margin:0;font-size:22px;line-height:1.5;color:#3a443c}
/* service 配套与标准 */
.service{position:absolute;left:76px;right:66px;top:392px;bottom:160px;display:grid;grid-template-columns:1.12fr .88fr;gap:18px}
.svc-col{display:flex;flex-direction:column;min-height:0}
.svc-head,.std-head{margin:0 0 0;padding-bottom:12px;border-bottom:2px solid var(--ink);font-size:22px;font-weight:900;letter-spacing:.14em;color:var(--accent)}
.svc-list{display:flex;flex-direction:column;flex:1 1 auto;min-height:0;margin:0;padding:0;list-style:none}
.svc-list li{display:grid;grid-template-columns:52px 1fr;gap:14px;align-items:center;flex:1;padding:14px 0;border-bottom:1px solid var(--line)}
.svc-no{font-family:Georgia,serif;font-size:21px;color:var(--muted)}
.svc-list h3{margin:0;font-size:30px;line-height:1.3;font-weight:900}
.svc-list p{margin:7px 0 0;font-size:25px;line-height:1.5;color:#28322b}
.std-col{display:flex;flex-direction:column;padding:26px 24px 22px;background:var(--accent);color:#fff;min-height:0}
.std-col .std-head{color:#fff;border-bottom-color:rgba(255,255,255,.4)}
.std-row{display:flex;flex-direction:column;justify-content:center;flex:1;padding:12px 0;border-bottom:1px solid rgba(255,255,255,.22)}
.std-row:last-child{border-bottom:0}
.std-row span{font-size:21px;line-height:1.3;letter-spacing:.09em;opacity:.72;font-weight:700}
.std-row strong{margin:6px 0 0;font-size:28px;line-height:1.4;font-weight:850}
/* ============ 深色满版：内页与封面统一 ============ */
.page-bg{position:absolute;left:0;top:0;right:0;bottom:0;overflow:hidden;background:#0b120e}
.page-bg img{display:block;width:100%;height:100%;object-fit:cover;object-position:center 44%;filter:brightness(.92) saturate(.95);transform:scale(1.04)}
.page-bg:after{content:"";position:absolute;left:0;top:0;right:0;bottom:0;background:linear-gradient(180deg,rgba(9,16,13,.50) 0%,rgba(9,16,13,.66) 24%,rgba(9,16,13,.88) 44%,rgba(9,16,13,.95) 62%,rgba(9,16,13,.97) 100%)}
.inner-head:after{background:rgba(255,255,255,.30)}
.card-tag,.overview-badge{background:linear-gradient(180deg,rgba(242,124,158,.95),rgba(242,124,158,.78));color:#2a1118;border-right:1px solid rgba(255,255,255,.16)}
.phase-label,.shot-tag{color:#2a1118}
.info-card{border:1px solid rgba(255,255,255,.22);background:rgba(255,255,255,.07)}
.cards-aside{background:rgba(255,255,255,.09);border-top:2px solid var(--pink);border-bottom:1px solid rgba(255,255,255,.14)}
.cards-aside span,.svc-head,.std-head{color:var(--pink)}
.cards-aside p,.card-main p,.phase li,.overview-copy li,.gain-body p,.teacher-line,.faculty-aside p,.svc-list p,.schedule-copy p{color:rgba(255,255,255,.82)}
.teacher-mark{background:rgba(255,255,255,.09);color:#fff;border-right:1px solid rgba(255,255,255,.18)}
.cta-card,.std-col{background:linear-gradient(165deg,rgba(242,124,158,.46),rgba(242,124,158,.18));border:1px solid rgba(242,124,158,.60);color:#fff}
.std-col .std-head{color:#fff;border-bottom-color:rgba(255,255,255,.35)}
.page-strip{background:#111c16;border-top:2px solid var(--pink);border-bottom:1px solid rgba(255,255,255,.16)}
.page-strip figcaption{background:rgba(10,18,14,.84);color:#fff;border-top:1px solid rgba(255,255,255,.18)}
.page-strip figcaption span:last-child{color:var(--pink)}
.shot{border:1px solid rgba(255,255,255,.20);background:rgba(255,255,255,.06)}
.shot figcaption{background:rgba(10,18,14,.86);border-top:1px solid rgba(255,255,255,.16)}
.shot-cap{color:#fff}
.gain,.teacher{border:1px solid rgba(255,255,255,.20);background:rgba(255,255,255,.07)}
.gain-media,.card-thumb,.day-thumb{background:#16221b;border-color:rgba(255,255,255,.16)}
.overview-day{border:1px solid rgba(255,255,255,.20)}
.overview-badge{border-right:1px solid rgba(255,255,255,.18)}
.phase-board{border:1px solid rgba(255,255,255,.22)}
.phase+.phase{border-left:1px solid rgba(255,255,255,.18)}
.route-groups,.time-list,.schedule,.day-list{border-top:2px solid rgba(255,255,255,.30)}
.route-band{border-bottom:1px solid rgba(255,255,255,.22);background:rgba(255,255,255,.09)}
.route-items li{border-bottom:1px solid rgba(255,255,255,.14)}
.schedule-head{border-bottom:1px solid rgba(255,255,255,.30)}
.schedule-row{border-bottom:1px solid rgba(255,255,255,.14)}
.time-row,.day-row{border-bottom:1px solid rgba(255,255,255,.14)}
.learn-band{border-top:3px solid var(--pink);border-bottom:1px solid rgba(255,255,255,.16);background:rgba(255,255,255,.09)}
.learn-list li{color:rgba(255,255,255,.86)}
.cta-steps li{border-top:1px solid rgba(255,255,255,.22)}
.svc-head,.std-head{border-bottom:2px solid rgba(255,255,255,.30)}
.svc-list li{border-bottom:1px solid rgba(255,255,255,.14)}
.faculty-aside{background:rgba(255,255,255,.09);border-top:2px solid var(--pink);border-bottom:1px solid rgba(255,255,255,.14)}
.faculty-more{background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.16)}
.faculty-more p{color:rgba(255,255,255,.74)}
.teacher-course{color:rgba(255,255,255,.62)}
.card-index,.time-no,.svc-no,.overview-index{color:rgba(255,255,255,.52)}
.side-rail{background:var(--pink)}
.top-brand{color:#fff}
.foot-brand{color:var(--pink)}
.foot-num{color:#fff}
@page{size:11.25in 15in;margin:0}
@media print{
  html,body{background:#fff;margin:0;padding:0}
  .slide{margin:0;break-after:page;page-break-after:always}
  .slide:last-child{break-after:auto;page-break-after:auto}
}
'''


def build_post(post):
    slides = [cover_html(post)]
    total = len(post["slides"]) + 1
    for i, slide in enumerate(post["slides"], 2):
        slides.append(decorate(RENDERERS[slide["type"]](post, slide, i), slide, post, i))
    html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(post["title"])}｜小红书图文</title>
<style>{CSS}</style>
</head>
<body>
{"".join(slides)}
</body>
</html>'''
    out = ROOT / post["folder"]
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(html, encoding="utf-8")
    return out, total


def build_caption_file(post):
    pages = len(post["slides"]) + 1
    lines = [
        f"# {post['no']:02d}｜{post['kind']}｜{post['title']}",
        "",
        f"**类型：** {post['kind']}图文  ",
        f"**系列：** {SERIES_LABEL.get(post['series'], post['series'])}  ",
        f"**图片：** {pages} 张（封面＋{pages - 1} 页内页，1080×1440，按 01→{pages:02d} 顺序上传）  ",
        f"**建议标题：** {post['title']}  ",
        f"**备选标题：** {' / '.join(post['alt_titles'])}",
        "",
        "## 正文",
        "",
        "\n\n".join(post["caption"]),
        "",
        "## 标签",
        "",
        tagify(post["tags"]),
        "",
    ]
    return "\n".join(lines)


def write_master(posts, meta=None):
    """汇总全部篇目的标题、正文、标签到一份 Markdown，供发布时逐篇取用。"""
    meta = meta or {}
    total_pages = sum(len(p["slides"]) + 1 for p in posts)
    lines = [
        f"# {meta.get('name', '小红书图文')}发布包",
        "",
        f"共 {len(posts)} 篇，合计 {total_pages} 张图，每张 1080×1440（3:4）。",
        "",
    ]
    for note in meta.get("notes", []):
        lines += [note, ""]
    for post in posts:
        lines += ["---", "", build_caption_file(post), "",
                  f"**图片目录：** `{post['folder']}/images/`", ""]
    (ROOT / "发布文案.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    meta = {}
    meta_path = ROOT / "posts.meta.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    built = []
    for post in POSTS:
        out, total = build_post(post)
        built.append((post, out, total))
        print(f"{post['folder']}: {total} slides")
    write_master(POSTS, meta)
    print(f"Built {len(built)} posts, {sum(x[2] for x in built)} slides")


if __name__ == "__main__":
    main()

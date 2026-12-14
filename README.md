# qinglai-xhs

青来学院小红书图文工作流。从选题与产品资料出发，产出 1080×1440 封面＋内页套图、标题、正文、话题标签，并按平台规则发布或修改已发布笔记。

## 安装

把整个目录放进 skills 目录即可：

```bash
# 用户级
cp -r qinglai-xhs ~/.workbuddy/skills/

# 或项目级
cp -r qinglai-xhs <项目>/.workbuddy/skills/
```

依赖：`pymupdf`、`pillow`，以及一个 Chromium 内核浏览器（默认 Edge）。

```bash
pip install pymupdf pillow
```

## 用法

在项目根目录准备 `posts.json`（数据）、`posts.meta.json`（品牌与系列名，可省）、`assets/docx/`（图片素材）、`assets/bg/`（背景图，可省）。

```bash
export XHS_ROOT=$(pwd)

python scripts/render_core.py      # posts.json → 每篇 index.html
python scripts/export_images.py    # → 整篇 PDF + 1080×1440 PNG
python scripts/make_manifest.py    # → 发布清单.json + 暂存目录
python scripts/audit.py            # 版式校验
```

`export_images.py` 可带篇号只导出部分：`python scripts/export_images.py 01 03`。

## 环境变量

| 变量 | 作用 | 缺省 |
|---|---|---|
| `XHS_ROOT` | 项目根目录 | 脚本上级目录 |
| `XHS_ASSETS` | 图片素材目录 | `$XHS_ROOT/assets/docx` |
| `XHS_BG` | 背景图目录 | `$XHS_ROOT/assets/bg` |
| `XHS_POSTS` | 数据文件 | `$XHS_ROOT/posts.json` |
| `XHS_BROWSER` | 导出用的浏览器 | Edge |
| `XHS_FONT` | 总览图字体 | 微软雅黑 |
| `XHS_STAGE` | 发布暂存目录 | 系统盘 `xhs` |

## 目录

```
SKILL.md                    工作流总述
posts.json                  示例数据：8 篇 72 张
posts.meta.json             品牌与系列名
scripts/
  render_core.py            渲染内核，12 种内页渲染器 + 全部 CSS
  export_images.py          HTML → PDF → PNG，含总览图与封面看板
  make_manifest.py          发布清单与暂存目录
  audit.py                  版式校验
  audit/audit.html          校验页
  publish/                  Windows 系统级操作脚本
references/
  版式规范.md               画布、配色、字号基线、封面结构、12 种渲染器
  文案与标签口径.md         标题、正文、标签、独有事实
  发布与改稿.md             发布动作、话题点选、改已发布笔记
  数据字段.md               posts.json 全部字段
```

## 三个不可退让

1. **话题必须点选，不能键入**。正文里打 `#关键词` 只会得到黑字，进不了话题页。
2. **封面大字写事实钩子**，用「具体变化＋数字」，不写抽象问句。
3. **正文必须落独有事实**，否则判断标准换成任何一个村都成立。

## 验证记录

在示例数据上跑通全链路：8 篇 72 张，尺寸 1080×1440，版式校验 0 问题，发布清单 8 条且标题、正文长度全部在限内。

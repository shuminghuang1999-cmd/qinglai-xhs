# qinglai-xhs

青来学院小红书图文工作流。从选题与产品资料出发，产出 1080×1440 封面＋内页套图、标题、正文、话题标签，含**发布合规自测**（规避党性/党课/党日/党员/党政/党建等限流词与诱导互动话术）、**零克查词发布前检测**与**产品逻辑自测**（三大系列 × 课程/路线两类单品；A 3 课 3 线、B 4 课 5 线、C 0 课 5 线；组合路线计入路线；C 系列全部是路线），支持**三套视觉皮肤**（党建版·原风格 / 剪贴板·手账感 / 手册风·12.15 产品手册版式），并按平台规则发布或修改已发布笔记。

## 快速开始（别人拿到就能出图）

仓库已自带全部素材与产品口径，**不需要自备图片，也不需要产品册原件**——克隆下来即可出图。

```bash
git clone https://github.com/shuminghuang1999-cmd/qinglai-xhs.git
cd qinglai-xhs
pip install -r requirements.txt        # pymupdf + pillow
python scripts/doctor.py               # 环境自检：依赖 / 浏览器 / 素材 / 口径文件
python 一键出图.py 党建版               # 一键：渲染 → 出图 → 校验（也可选 剪贴板 / 手册风 / 全部）
```

分步跑：

```bash
python scripts/render_core.py          # posts.json → 每篇 index.html
python scripts/export_images.py        # → 整篇 PDF + 1080×1440 PNG
python scripts/audit.py                # 合规 + 产品逻辑 + 版式校验
```

`doctor.py` 全绿即表示可以直接出图；有任何一项不通过，它会直接告诉你缺什么、怎么补。

放进 WorkBuddy skills 目录：

```bash
cp -r qinglai-xhs ~/.workbuddy/skills/
```

### 运行环境

- **Python 3.9+**，依赖 `pymupdf`、`pillow`（`requirements.txt`）。
- **一个 Chromium 内核浏览器**：Edge / Chrome / Chromium / Brave 都行。Windows 默认找 Edge，macOS / Linux 自动探测常见安装位置与 `PATH`；找不到时用环境变量指定：`export XHS_BROWSER=/path/to/chrome`。
- **字体**：正文用系统自带中文字体（PingFang / 微软雅黑 / Noto Sans CJK 都会自动匹配）；总览图字体可用 `XHS_FONT` 指定，缺省自动探测。
- **发布脚本**（`scripts/publish/`）是 Windows 专用的系统级操作脚本；macOS / Linux 可以出图与校验，发布需手动上传。

## 已封装的素材与口径

- `assets/docx/`：本地高清实拍 28 张（原手册素材，posts.json 直接引用文件名）
- `assets/photos/`：12.15 手册高清实拍 14 张（`manifest.json` 标注内容、用途、分辨率与来源页）
- `assets/bg/`：480×640 压暗模糊背景（党建版内页底图，按素材同名取用）
- `references/产品手册_2026-12-15.md`：最新产品口径（近 40 家企业 / 1500 名青年 / 四日五日疗休养按团询价等）
- `references/产品矩阵_系列与单品.md` + `products.json`：三大系列 × 课程/路线单品、数量口径、命名规则、常见逻辑错误
- `references/12.15产品手册.pdf`：手册原件（16 页）
- `references/合规口径.md`：风险词表、替换规则、warn 级极限词
- `references/版式规范.md`：三套皮肤（党建版 / 剪贴板 / 手册风）与 12 种渲染器

## 用法

```bash
export XHS_ROOT=$(pwd)

python scripts/compliance.py --fix   # 风险词校正（只改说法不改数字）
python scripts/compliance.py         # block 必须为 0
python scripts/logic_check.py        # 产品逻辑必须 0 处问题
python scripts/render_core.py        # posts.json → 每篇 index.html
python scripts/export_images.py      # → 整篇 PDF + 1080×1440 PNG
python scripts/make_manifest.py      # → 发布清单.json + 暂存目录（合规或逻辑未过会拒绝）
python scripts/audit.py              # 合规自测 + 产品逻辑自测 + 版式校验
python scripts/lingke_check.py --all # 零克查词复检（首次先跑 --login 登录一次）
```

零克查词（[lingkechaci.com](https://www.lingkechaci.com/review)）检测每次发出前的标题＋正文：第一次 `python scripts/lingke_check.py --login` 在打开的浏览器里登录一次；之后 `--posts 03` / `--all` / `--file 文案.txt` / `--text "标题\n正文"` 都会用同一个 profile 自动检查，结果截图存 `reports/lingke/`。

`export_images.py` 可带篇号只导出部分：`python scripts/export_images.py 01 03`。

### 三套视觉皮肤（同一份文案与素材，只换皮肤）

在 `posts.json` 每篇写 `"style": "party"`（党建版，默认）/ `"clipboard"`（剪贴板）/ `"handbook"`（手册风），或改 `posts.meta.json` 的 `style` 设全局默认。三套共用同一份文案与素材，只换皮肤。要产品手册的视觉语言用 `handbook`。

仓库已备好三套可直接跑的数据：`测试_党建版/posts.json`、`测试_剪贴板/posts.json`、`测试_手册风/posts.json`（内容相同，风格与输出目录名不同）。用 `python 一键出图.py <风格>` 跑，或手动 `XHS_POSTS=测试_手册风/posts.json python scripts/render_core.py`。

| style | 名称 | 气质 |
|---|---|---|
| `party` | 党建版（原风格） | 满版实拍大图压暗＋白字＋青来粉，冷静、克制、强转化 |
| `clipboard` | 剪贴板（手账感，非手册风） | 系列色纸面（A 绿/B 蓝/C 橙/合集粉）＋贴纸标题条＋白卡黑描边＋照片白框胶带 |
| `handbook` | 手册风（12.15 产品手册版式） | 白底细波点＋系列色块标题对＋英文斜体副标＋橙色斜切标签＋多边形照片系列色描边＋浅灰不规则色块＋圆形头像丝带＋黄色便利贴 |

同一页（01 合集 · 三大系列）三套皮肤并排：

![三风格同一页对比](docs/三风格_同一页对比.jpg)

| 党建版 `party` | 剪贴板 `clipboard` | 手册风 `handbook` |
|---|---|---|
| ![党建版](docs/style-party.jpg) | ![剪贴板](docs/style-clipboard.jpg) | ![手册风](docs/style-handbook.jpg) |

整篇 10 页的三风格对照（01 合集）：

![三风格对比 01 上](docs/三风格对比_01_上.jpg)

![三风格对比 01 下](docs/三风格对比_01_下.jpg)

> **要「产品手册的样子」用 `handbook`。** 剪贴板只借了手册的系列色，版式骨架仍是原 skill 的卡片＋描边＋硬投影体系，看起来是青来学院自己的风格。手册风是逐页对照 12.15 产品手册重做的：白底细波点、系列色块标题对（实心＋描边）、竖线＋中文大字＋英文斜体副标、橙色斜切标签、药丸标签、不规则多边形照片配系列色描边、浅灰不规则色块、圆形头像配丝带、黄色便利贴、细线表格、半调网点底纹。元素对照表见 `references/版式规范.md`。

## 环境变量

| 变量 | 作用 | 缺省 |
|---|---|---|
| `XHS_ROOT` | 项目根目录 | 脚本上级目录 |
| `XHS_ASSETS` | 图片素材目录 | `$XHS_ROOT/assets/docx` |
| `XHS_BG` | 背景图目录 | `$XHS_ROOT/assets/bg` |
| `XHS_POSTS` | 数据文件 | `$XHS_ROOT/posts.json` |
| `XHS_BROWSER` | 导出用的浏览器 | 自动探测 Edge / Chrome / Chromium / Brave |
| `XHS_FONT` | 总览图字体 | 自动探测系统中文字体 |
| `XHS_STAGE` | 发布暂存目录 | Windows 系统盘 `xhs`，其他系统 `~/xhs` |

## 目录

```
SKILL.md                    工作流总述
posts.json                  示例数据：10 篇 90 张（已按 12.15 手册更新事实并通过合规与产品逻辑自测）
posts.meta.json             品牌、系列名、默认风格与说明
products.json               产品矩阵：A/B/C 系列的课程与路线单品、数量
assets/                     本地高清照片 + 手册高清实拍 + 压暗背景（全部随仓库，克隆即用）
references/12.15产品手册.pdf   产品手册原件（16 页，含完整产品与价格）
references/
  产品手册_2026-12-15.md     最新口径（唯一事实源）
  产品矩阵_系列与单品.md     三大系列×课程/路线单品、命名与数量口径
  文案与标签口径.md          标题、正文、标签白名单、价格口径
  合规口径.md                高风险词→发布用词、自测方式
  版式规范.md                画布、配色、党建版/剪贴板/手册风三套皮肤、12 种渲染器
docs/                       三套皮肤对比图（README 直接引用）
  发布与改稿.md              发布动作、话题点选、改已发布笔记
  数据字段.md                posts.json 全部字段
scripts/
  doctor.py                 环境自检（拿到 skill 先跑这条）
  browser.py                跨平台找 Chromium 内核浏览器与中文字体
  render_core.py            渲染内核（含三套 CSS 皮肤）
  export_images.py          HTML → PDF → PNG，含总览图与封面看板
  make_manifest.py          发布清单与暂存目录
  compliance.py             合规词表、替换、扫描（含诱导互动规则）
  lingke_check.py           零克查词发布前检测（真实页面检测，截图留档）
  logic_check.py            产品逻辑自测
  audit.py                  合规自测 + 产品逻辑 + 版式校验
  audit/audit.html          校验页
  publish/                  Windows 系统级操作脚本
```

## 三个不可退让

1. **话题必须点选，不能键入**。正文里打 `#关键词` 只会得到黑字，进不了话题页。
2. **封面大字要让人一眼看懂这篇给什么**，不写空泛问句。默认「具体变化＋数字」；认知铺垫类选题可以用带具体主体的问句，但 `facts` 里要留一个数字锚点。
3. **正文必须落独有事实**，否则判断标准换成任何一个村都成立；对外不写组织身份与党内职务。
4. **公开内容不做诱导互动、发前过零克查词**：标题/正文/标签/置顶评论不写关注/点赞/收藏/三连/评论扣关键词/转发领取/免费大礼包；结尾统一「需要的私信我」；私信一对一可引导三连领取、可提活动定制咨询；每次发出前跑 `python scripts/lingke_check.py`。

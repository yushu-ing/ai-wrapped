# AI Wrapped 8.7.0 · 视觉、交互与导出规范

文档沿用原文件名，方便旧链接继续访问。v8.7.0 贯彻「一页讲清一个强洞察、通透开放无套娃框、大白话一眼读懂」原则，所有数据直接浮于星海渐变底色之上，仅用字体层级、极细分隔线与光带表达信息，总页数按实际数据自适应 **10–23 页**（常见 **13–19 页**）。

## 版心与字形

- 版心宽 480 个设计像素。3:4 高 640，9:16 高约 853。桌面全景从 960 像素起排成双栏。故事页随可用高度缩放，保留系统安全区。排版在入场、字体就绪、语言变化和尺寸变化时测量。
- 离线内嵌 **8 套 SIL OFL 1.1 开源字体 WOFF2 子集**（均依 OFL 保留字体名规则重命名，完整上游声明见 [FONTS-NOTICE.txt](../assets/fonts/FONTS-NOTICE.txt) 与 [OFL.txt](../assets/fonts/OFL.txt)）：
  1. **Wrapped Display**（`wrapped-display.woff2`，Smiley Sans Oblique 2.0.1）：主标题、大数字、月份与口头禅；缺字依次回退至本机 Smiley Sans、SmileySans-Oblique、DeYiHei 与系统无衬线字体。
  2. **Wrapped Tall**（`wrapped-tall.woff2`，Six Caps）：超窄竖排海报标题与珍藏卡编号。
  3. **Wrapped Poster**（`wrapped-poster.woff2`，Big Shoulders Display Bold）：粗体海报数据与卡面主标。
  4. **Wrapped Editorial**（`wrapped-editorial.woff2`，Instrument Serif）：英文编辑衬线标题与刊头。
  5. **Wrapped Aero**（`wrapped-aero.woff2`，Chakra Petch Bold）：科技/航太/硬件主题卡面与刻度。
  6. **Wrapped Mono**（`wrapped-mono.woff2`，Space Mono Bold）：等宽时间戳、编号与账单数字。
  7. **Wrapped Song**（`wrapped-song.woff2`，Noto Serif SC Bold）：中文雕版宋体寄语与典雅标题。
  8. **Wrapped Brush**（`wrapped-brush.woff2`，Ma Shan Zheng）：书法笔触与国风主题卡面。
  长段落采用系统无衬线字体。
- 维护者可在仓库根目录用安装了 fontTools、Brotli 和 jieba 的 Python 执行 `python3 tools/subset_display.py /path/to/SmileySans-Oblique.ttf`。构建不读取聊天或编辑稿。随字体保留 [SIL OFL 1.1](../assets/fonts/OFL.txt)。读者与报告生成者不需要这些开发依赖。
- 星海蓝、松石绿、暮夜紫、绒红是主色。夜色、地平线和强调色由 `MONTH_THEMES` 定义。正文亮白，主数字奶油金 `#FBE9A6`。避免茶褐色遮罩和成排的卡框、徽章与小字。
- 每个数据量级保留自己的格式。整数有千分位，紧凑数字保留「万」「亿」与小数。单位和小数点固定，滚轮只替换数字字形。可选中文标题用 ` · ` 分为主、副两行。

## 故事顺序（v8.7.0 自适应 10–23 页，常见 13–19 页）

页码和总数由实际渲染的章节计算（8 页必选 + 0–3 页条件数据页 + 0–1 页 `before-active` + 1–12 页活跃月）。以下为数据完整时的 2026 标准序列（无数据的进阶章节自动跳过；所有空白月折叠进 1 页 `before-active`；活跃月各占 1 页，点底部锚点条就地切入双语新闻全文）。

| 顺序 | 单卡 ID | 内容与口径 |
| --- | --- | --- |
| 01 | `opening` | 最早的用户提问及安全摘录，3D 翻面查看首次偏爱或最长对话（开场副标题并入 `#intro-theater` 幕布）。 |
| 02 | `numbers` | **总览 × 人机字海硬刚**：顶部 4-KPI 速览条（活跃天/对话/消息/AI 款数）+ 真人输出 vs AI 回复字数倍率、双色能量条、《三体》/A4 纸折算与过滤注入量脚注。 |
| 03 | `apps` | **年度搭档 × 模型主权**：4090 黑胶转盘 + Top 工具榜 + 每日模型主权色带 & Top 3 清洗后模型名 + Claude 封号雷达。 |
| 04* | `families` | **阵营迁徙**（条件解锁）：自适应月/周/日堆叠条 + 8 家族单色矢量图标与图例聚焦，展示模型家族占比演变与主力换挡次数。 |
| 05* | `spend` | **年度账单**（条件解锁）：开放无框大字号账单 + 「约等于 X 个月 $200 顶配订阅」换算 + 细线模型占比明细 + 提问/账单反差提示。 |
| 06* | `orchestration` | **多 AI 并行协作**（条件解锁）：直观双条光带对比「人类一天 24h vs AI 巅峰日」+ 无框 Top 3 跨模型协作榜 + 底部 3 项开放式大数字。 |
| 07 | `clock` | 24 小时全部消息曲线（叠加**夜间静默睡眠带**阴影）、12 栋夜间楼群（22:00–05:30）与凌晨引文（00:00–05:30 用户提问）。 |
| 08 | `heatmap` | **全年星光声纹 Canvas**（365 天星海频率波形 + 金色星标峰值，支持滑动查看任意一天）+ 365/366 天双排热力图 + 连击与重逢。 |
| 09 | `words` | 仅统计用户提问中的年度口头禅与高频词。 |
| 10 | `mixtape` | **#01 年度最长单聊焦点 + 每日直读柱状图**（直显累计时长、往返消息、每日轮数与峰值日期，支持悬停/点击查占比）+ `#02–#05` 按 #01 比例缩放的高能长聊榜。 |
| 11* | `before-active` | **2026 科技快进**（有空白月时渲染 1 页）：折叠所有无本机记录的 2026 空白月科技头条（>6 月自动双栏紧凑网格），附「直达首个活跃月」按钮。 |
| 12–N | `month-MM` | **每个活跃月 1 页**：轮换六种构图，底部内嵌当月新闻锚点条（含星舰 F12–F16 与短命项目回响徽章），点「月报 ↗」就地翻入 `<template id="edition-month-MM">` 完整双语月报。 |
| 末页 | `share-card` | **16 款 2026 主题盲盒珍藏卡 × 4090 3D 雕塑卡背（压轴终章）**：物理撕包动画、3D 翻面、离线 `1080×1440` 正/背面下载、Safari 兼容剪贴板分享，底栏提供「宇数出品」与「20 秒拍飞 403 解压小游戏（`#swat-modal`）」按需入口。 |

## 十二个月的版式

以自然月取模，间隔数月或全年有数据都使用相同映射。每张个人海报有四项指标、逐日消息曲线、应用占比、主题与真实高光。应用最多显示前四项和「其他」。每张月卡以一条高光收尾，长手记只放在 Markdown。跨过空月比较时标为「较上个活跃月」。

| 月份 | 个人海报 | 新闻全文 |
| --- | --- | --- |
| 01 / 07 | `hero-stat` 左侧主数字，右侧三项摘要 | `breaking-dispatch` 红色栏目与引文 |
| 02 / 08 | `orbital-ring` 按消息比例分段的发光圆环 | `feature-hero` 主题品牌大图与标题并列 |
| 03 / 09 | `cinematic-bleed` 宽幅月景和双栏数字 | `dual-logo-clash` 双品牌对照 |
| 04 / 10 | `asymmetric-poster` 纵向月景、主题引文和独立占比条 | `timeline-update` 沿时间轴阅读事件 |
| 05 / 11 | `wave-sprint` 大幅逐日面积图与峰值日期 | `clean-minimal-reader` 突出标记的导语 |
| 06 / 12 | `gala-climax` 居中累计字数与发光色带 | `spotlight` 居中标题与蓝色柔光 |

[月报资料](chronicle-2026.md)只应用到 2026 年，其他年份可在编辑稿补充新闻。顶部活跃月份栏始终直达对应活跃月；空白月快进页（`before-active`）提供「直达首个活跃月」按钮。

### 双轨月卡与按需展开双语新闻（v8.7.0）

`month-MM` 是每个活跃月的唯一入口，不再为活跃月单独拆出独立的 `news-MM` 下一页；所有无本机记录的 2026 空白月统一折叠进 1 页 `before-active`（科技快进总览，超过 6 个空白月自动切换双栏紧凑网格）。个人月卡展示当月个人数据、主题与一条高光，底部内嵌当月双语新闻锚点条（包含星舰 F12–F16 状态与短命项目回响徽章）。

- 在活跃月卡点击底部新闻锚点条的「月报 ↗」，原地展开 `<template id="edition-month-MM">` 完整双语月报全文（每期包含两段正文与关键荧光笔高亮，下半年内置月报附当月两则科技大事要点），点「← 返回个人月卡」或按 Esc 立即回到原月卡与原页码，保持当前语言不变。
- 自定义短讯（`months.MM.chronicle`）会替换整月内置报道与配图；传 `false` 则不渲染该月新闻锚点条与全文模板。
- 全文阅读采用瓷白 `#FAFBFD`、深墨 `#0D1530` 与亮黄 `#FFE854` 高亮。中文月份采用得意黑大字，英文使用完整月份名并预留长词宽度。新闻无精确发生日时只标月。减少动态效果与静态导出（`--edition full` / `?card=month-MM&edition=full`）直接呈现完整排版。
- 初次打开统一为中文。工具栏切换整份报告的语言，含图表标签、悬停提示、月报全文和读屏说明。引文、署名与项目名保留原文。可在编辑稿提供英文文案，缺省时使用统计概述。

### 上半年新闻配图

2026 年一月用 OpenClaw 项目横幅（2:1），二月用 Codex CLI 后续版本的产品截图（12:7），三月用 Hermes Agent 像素横幅（16:7），四月用 NASA 阿尔忒弥斯 2 号公共领域月球背面实拍（16:9），五月用 Steve Jurvetson 的星舰第 5 飞点火资料图（12:7）。六月用品牌大标志与得意黑标题。两种语言共用同一份图像。自定义短讯或其他年份不引用配图。

配图按原有宽高比完整显示，入场动画最多放大到原始版心宽度。静态导出与减少动态效果保留完整构图。二月与五月保留资料图注。配图署名及来源见[月报资料](chronicle-2026.md)，导出器把 [NOTICE.txt](../assets/news/NOTICE.txt) 写入相应 PNG 的 iTXt 版权字段。

热力图每格 14 个设计单位、步长 17。每半年按实际首日的星期对齐，最长可达 28 列。年初和年末的空位不补计数。单格提示显示日期与消息数。短屏优先保留热力图、月历和连击，高屏再展示久别重逢，Markdown 始终保存这条回访记录。

## 交互与运动（v8.7.0 克制转场 × 交互 Canvas）

- 故事支持左右和上下两个轴。滚轮或触控板锁定主轴，一次手势的惯性尾段只触发一次翻页。鼠标和触摸拖动可预览邻页。
- 转场收敛为克制的双文法：叙事流统一采用 `push-left` 顺滑横推，核心高潮页（`numbers`、`orchestration`、`share-card`）采用 `warp-zoom` 透视聚焦，移除花哨的 7 种杂乱转场与 `#transition-stage` / `#whale-stage` 叠层。
- 保留 1 套纯离线原创 2D Canvas 引擎：`paintActivityPulse`（365 天星光频率声纹）；`orchestration` 与 `mixtape` 均采用纯 CSS/DOM 比例光带与直读柱状图直出，更清爽易读且 60fps 零模糊。在 `prefers-reduced-motion: reduce` 与 `?card=` 静态 PNG 导出模式下均自动直出静态终帧。
- 单个 `#webgl-stage` 实现 WebGL2/WebGL1 离线星空；阅读月报全文或无 GPU 时自动让位或降级。

## 离线素材与导出（v8.7.0 精简减重）

脚本将实际使用的 SVG、图片、8 套字体和精简后的 4 段 4090 视频（总计仅 ~543 KB，较 v7.1 的 2.52 MB 砍掉 ~78% 视频体积）各内嵌一次；已彻底删除 `starship_catch`、`starship_orbit_3d`、`crown_monolith`、`prism_aurora`、`deepseek_whale_girl.webp` 等 9 个重资产，并重新压制 `almanac.webp`（35 KB）与 `dawn.webp`（13 KB）。

| 高清静帧 | 循环 | 位置 |
| --- | --- | --- |
| `art/hero_horizon.jpg` | `cinema3d/hero_horizon_loop.mp4` | 开场幕布背景 |
| `art/vinyl_orb.jpg` | `cinema3d/crystal_vinyl_loop.mp4` | 开场唱片与搭档榜冠军黑胶 |
| `art/midnight_sky.jpg` | `cinema3d/night_moon_sky_loop.mp4` | 夜间楼群 |
| `art/card_pack_bg.jpg` | `cinema3d/card_pack_open.mp4` | 末页盲盒物理撕包动画 |

- `?card=<id>` 直接定位静态卡片。`side=B` 查看开场或珍藏卡背面，`edition=full` 查看活跃月完整双语月报，`lang=en`/`lang=zh` 覆盖语言。
- `export_cards.py` 使用本机 Chrome、Chromium 或 Edge，校验 PNG 尺寸与非空画面后输出 `card`（1080 × 1440）、`story`（1080 × 1920）或 `poster`（1280 × 960）。`--cards core` 导出核心精选页，`--cards months` 导出所有活跃月，`--cards all` 导出全部已渲染页。

## 怎样验证

从仓库根目录运行 `python3 -m unittest discover -s tests -v`。浏览器测试需要本机 Chrome 和 Playwright，可先用 `python3 tests/render_fixture.py ./my-ai-wrapped/test-report` 生成不含真实对话的样本。

- `node tests/check_layout.cjs ./my-ai-wrapped/test-report/index.html` 检查单卡、全文、双语、全景和故事视口，按模拟的 60 Hz 和 120 Hz 时间戳验证动画时长。这个测试不衡量硬件帧率。
- `node tests/check_motion.cjs ./my-ai-wrapped/test-report/index.html` 检查真实 WebGL 像素与无 GPU 降级、4 段 4090 视频的播放/遮挡与离屏暂停、克制双文法翻页（`push-left` / `warp-zoom`）、双语新闻锚点展开与返回、双语切换、交互图表（阵营图例、星光声纹、最长深聊柱图、3D 卡背）及减少动态效果回退。

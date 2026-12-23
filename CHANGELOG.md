# Changelog

All notable changes to `ai-wrapped-skill` will be documented in this file.

## [4.0.0] - 2026-12-23

### 更新内容
- 全面升级至 **AI Wrapped 4.0（网易云真实配色校准 × RTX 4090 Blender Cycles 3D 光追视效）**：
  - **4 组 Blender 4.3.2 Cycles OptiX 光追 3D 视效与 60fps 无缝循环**：在 RTX 4090 上建模并渲染 4 组 128-sample 静态高精底图与 180 帧 60fps 无缝 H.264 循环（`hero_horizon` 暮海星光地平线、`crystal_vinyl` 180g 网易云黑胶与哑光红标金环、`night_moon_sky` 弦月夜紫星空、`prism_aurora` 液态丝绸极光画框），全部去重内嵌进单个 `index.html`（总计仅 ~1.7 MB，完全离线零外链）。
  - **全量网易云配色校准 & 清除茶垢色**：彻底移除 10 月与微章/卡片背面的灰褐茶垢色（`#24150d` / `#713a21` / `#775109` / `#fae6cf`），12 个月与所有主题页统一对齐网易云音乐年度报告的星海皇室蓝、哑光松石绿、暮夜紫靛与绒红珠光体系；开场录制黑胶同步升级为 3D 红标黑胶。
- 新增 `--no-video` 渲染选项：默认内嵌 60fps 光追循环，按需可切纯静态高精图模式。

### 修改内容
- 新增 `skills/ai-wrapped/assets/cinema3d/{hero_horizon,crystal_vinyl,night_moon_sky,prism_aurora}_loop.mp4`（4 组 60fps 循环合计 353 KB），同步替换 `skills/ai-wrapped/assets/art/` 4 张 128-sample Cycles 光追静帧（合计 122 KB）。
- `render_wrapped.py`：更新 `MONTH_THEMES`、`APP_COLORS` 与 `embedded_cinema_loops()`；通过单个去重 `<script id="cinema-3d" type="application/json">` 注入循环视频，避免封面与开场重复打包。
- `report.css` & `report.js`：增加 `.cinema-bg` 零闪烁淡入层与 `IntersectionObserver` 联动 `Blob URL` 懒加载播控（离屏即停、零 GPU 浪费）；`?card=` 导出模式与 `prefers-reduced-motion` 自动隐藏视频并使用 128-sample 光追静帧。
- `tests/test_ai_wrapped.py` & `plugin.json`：新增茶垢色禁令、去重 3D 视频内嵌与 `--no-video` 断言，版本升至 `4.0.0`。

### 原因与踩坑
- 早期 3D 试渲偏冷霓虹青、3.0 版 10 月与榜首微章仍带褐色茶垢感；回看网易云十周年实机截图后，改为纯正星海蓝 + 哑光黑胶红标金环 + 夜紫弦月 + 霜雾玫瑰丝绸极光，且画面中心保持大留白不杂乱。
- 若把同一段 Base64 视频直接塞进多个 `<video src="data:...">`，既翻倍体积又拖慢首屏解码；改为单份 JSON 载荷按需转 `Blob URL` 并随视口启停，兼顾单文件离线与丝滑帧率。

### 验证方式
- `python3 -m unittest discover -s tests -v` 全部 19 项单测通过；Playwright `tests/check_layout.cjs` 覆盖全部导出尺寸、全景/故事交互与零外链校验。
- 基于 2026 真实本地记录重渲染 `index.html`（1.7 MB），导出 `cards-v4/` 并逐张目检封面、翻卡背面、榜首 3D 黑胶、星轨、深夜弦月楼群、10 月/12 月与三色尾页海报，验证零茶垢色、零裁切、实机 Chrome 视频无缝 60fps 播放。

## [3.0.0] - 2026-12-23

### 更新内容
- 将年报改为网易云音乐年度报告风格的 24 页离线故事。新增星空录制开场、第一问与偏爱翻卡、搭档唱片榜、可跳转的 12 列星轨、四季插画、夜间楼群、全年热力图、四维人格圆盘和三色分享海报。
- 每月保留独立色调、月景、指标、工具占比、主题和手记。空月份与缺少数据的章节保留补录提示。全部图片、图标和交互脚本随网页内嵌，独立复制 HTML 即可阅读。

### 修改内容
- 新增按月的 22:00–05:30 消息数、各搭档的活跃月份和可选采集截止时间 `--as-of`。兼容旧指标和已有编辑稿。修正月度助手消息计数、短提问、榜单并列、榜外应用占比与凭据片段脱敏。
- 故事支持键盘、触摸、进度条和快速翻页。全景支持吸顶月份栏、邻近页面预排版和离屏暂停。数字使用逐帧时间戳和固定字形条。动效仅改变位移、缩放、旋转与透明度，适配系统减少动态效果设置。
- 导出按实际卡片 ID 选择页面，增加 `--side` 和 `--theme`。每次截图使用独立浏览器配置，尺寸及非空检查通过后才替换成品。单卡失败时报告 ID 并返回非零状态。

### 原因与踩坑
- 大幅图片放入根元素继承变量、切换时测量全部卡片都会造成长帧。改成每种图片只写一条背景规则，临近视口再排版，楼群采用固定尺寸的独立图层。
- 单卡隐藏规则的优先级可能把目标页一起隐藏。月份标签、长数字、中文单位和日期也可能在不同比例下断行。为导出设置明确终态，检查文字边界和图表首尾，修复双栏跳转选错月份的问题。

### 验证方式
- `python3 -m unittest discover -s tests -v` 全部 18 项通过。用 Playwright 和本地 Chrome 运行 `tests/check_layout.cjs`，覆盖 135 个导出组合、8 种全景宽度、4 种故事视口、键盘、触摸、离线读取和模拟 60/120 Hz 的动画时长。
- 用原快照截止时间重新采集，核对总量及逐日数据，保留原编辑稿。实测导出 10 张 1080 × 1440 分享卡和 24 张 1080 × 1920 故事图，逐张检查。另测空记录、单次对话、闰年、跨年、长文案，以及独立安装后的单文件导出。

## [2.0.0] - 2026-12-23

### 更新内容
- 深度吸收「酷狗概念版 2026 年度听歌报告（我的音乐 AB 面）」开场录制动画与实体磁带视觉，与 Spotify Wrapped 强撞色逐月海报融合升级至 **v2.0**：
  - **开场动画剧场 (`intro-theater`)**：进场呈现双磁带轮轴高速旋转录制 `0% → 100%` + 实体透明磁带（Side A/B）与搪瓷徽章的**物理重力掉落弹性堆叠动画**，支持随时跳过或点顶部「↻ 开场秀」重播（导出 PNG 时自动隐藏）。
  - **A/B 面互动与撕纸揭幕体系**：新增可点击 3D 翻转实体磁带（`年度开场第一问 Side A` ⇄ `年度第一个偏爱 Side B`）；新增 SVG 锯齿撕纸边缘转场，在 A 面主战绩下方拉出深海蓝 B 面隐藏洞察（趋势飙升搭档、从未拿月冠却陪你最久的隐藏常客、间隔最久后重新捡起的「久别重逢」项目）。
  - **全新年度视觉章节**：01–12 月「月份里的回响」全景长短对比条（点击直达当月 Spotify 撞色章节）、春夏秋冬「四季透明磁带」、旋转霓虹光盘时钟、真实月历方格高亮「年度爆肝日」、年度 Top 名场面「堆叠磁带脊歌单」，以及支持切换 3 套透壳配色（酸绿 / 电光青 / 摇滚洋红）的压轴透明磁带总结卡。
- 升级 `collect_chats.py`：新增 `opening_chat`、`first_obsession`、`hidden_companion`、`rising_shift`、`seasons`、`reunion` 与 `mixtape_top10` 等 7 组深度叙事指标，并补齐 T3 Code `Delegated task node:` 噪音清洗。

### 原因与踩坑
- 通过 Pinky 实机录制并逐帧拆解酷狗概念版 2026 全部 26 页报告与开场动画，发现纯静态数据页缺少「仪式感开场」与「意料之外的 B 面情绪钩子」；引入磁带录制加载 + 物理掉落开场秀 + A/B 面翻转/撕纸揭幕后，同时保留了用户偏爱的 Spotify 高对比撞色 12 个月独立海报章节。

### 验证方式
- 自动化单元测试全部通过（含 v2.0 新增叙事字段与交互模板断言）。
- 在本机 2,197 个真实跨 AI 聊天文件上重新采集并渲染 v2.0 报告，并通过无头 Chrome 逐卡截图完成视觉防裁切验收。

## [1.0.0] - 2026-12-23

### 更新内容
- 首发 `ai-wrapped` 跨平台 Agent Skill（支持 Antigravity / T3 Code / Claude Code / Codex / Cursor / `~/.agents/skills`）。
- 新增零第三方依赖多端聊天采集引擎 `collect_chats.py`：本地自动只读扫描 15+ AI 客户端（含 Codex `.jsonl.zst` 流式解压、Antigravity `<user_request>` 清洗、T3 Code 标题增强防双算、Claude Code、Kimi Code、Cursor SQLite、OpenCode、Gemini CLI、Qwen Code、Cline/Roo/Kilo、OpenClaw、Pi Agent、Goose、Factory Droid、LM Studio、Jan），并支持 `--import` 导入 ChatGPT / Claude.ai / DeepSeek / Google Gemini Takeout / 通用 JSON·JSONL·CSV·Markdown 导出包。
- 新增 Spotify Wrapped 霓虹撞色交互网页与 Markdown 渲染器 `render_wrapped.py`：支持 `☰ 逐月全景` 与 `▶ 卡片故事` 双视图、01–12 月独立月度海报章节、365 天绿格热力图、24 小时作息与深夜高光、年度口头禅贴纸墙、4 维 16 型 AI 人格卡与单屏总结分享海报。
- 新增无头浏览器高清 PNG 分享卡导出器 `export_cards.py`（支持 `3:4` 卡片、`9:16` 故事、`4:3` 海报三种尺寸预设）。
- 新增 macOS/Linux (`install.sh`) 与 Windows (`install.ps1`) 一键安装脚本及端到端自动化测试套件。

### 原因与踩坑
- 实测本地 Codex 历史会话包含大量 `zstd` 压缩的 `.jsonl.zst` 文件以及 `thread_source == "subagent"` 自动子代理日志，若直接读取会漏扫历史月份或污染人类提问词云；已在解析层原生支持 `zstd -dc` 流式解压并将子代理单独统计为 `subagent_sessions`。
- T3 Code `statev2.sqlite` 单库体积可达 2GB+ 且底层复用 Antigravity/Codex/Claude 线程，直接扫消息会既慢又重复计数；改为仅做只读索引查询 `orchestration_v2_projection_threads` 以补全干净线程标题，彻底杜绝双算。

### 验证方式
- 自动化单元测试覆盖所有主流客户端/网页导出格式、密钥脱敏、去重、12 个月聚合、4 维人格计算及 HTML/Markdown 渲染。
- 在本机真实 2,197 个跨 AI 聊天文件上完成端到端实测与无头 Chrome 高清卡片渲染视觉验收。

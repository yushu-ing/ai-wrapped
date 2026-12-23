# Changelog

All notable changes to `ai-wrapped-skill` will be documented in this file.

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

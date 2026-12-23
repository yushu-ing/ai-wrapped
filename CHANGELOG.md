# Changelog

All notable changes to `ai-wrapped-skill` will be documented in this file.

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

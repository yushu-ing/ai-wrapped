---
name: ai-wrapped
description: >-
  Generate a Spotify Wrapped style monthly & yearly AI Year-in-Review report across
  all local AI software chat histories (Codex, Antigravity, Claude Code, Cursor,
  Kimi Code, OpenCode, Gemini CLI, Qwen Code, Cline/Roo/Kilo, OpenClaw, Pi Agent,
  Goose, LM Studio, Jan, T3 Code) plus imported web AI exports (ChatGPT, Claude.ai,
  DeepSeek, Google Gemini Takeout, Cherry Studio, Chatbox). Use when the user asks
  for an AI year-in-review, AI Wrapped, monthly AI chat summary, annual chat report,
  or "生成我的 AI 年终总结 / 每月聊天记录总结 / Spotify 风格年度报告".
---

# AI Wrapped · 全平台 AI 聊天记录年终总结（Spotify Wrapped 排版）

100% 本地只读扫描用户电脑上的**当前 AI 工具 + 其他所有 AI 软件聊天记录**（支持导入网页端 ChatGPT / Claude / DeepSeek / Gemini 导出包），提炼**01 月至 12 月逐月年度章节**、Top 5 AI 阵营、深夜高光时刻、365 天活跃热力图、年度口头禅与 4 维 AI 人格卡，输出一份 **Spotify Wrapped 霓虹撞色排版**的交互式单文件 HTML（支持 `▶ 卡片故事` 与 `☰ 逐月全景` 双模式）、Markdown 归档与可选高清 PNG 分享卡。

---

## 核心工作流（4 步直达）

### Step 1：先探测本机 AI 数据源，并询问是否补录网页端记录

先执行快速只读探测（< 1 秒，不改动任何文件）：

```bash
python3 <skill_dir>/scripts/collect_chats.py --discover-only
```

将探测到的本地 AI 软件清单简明告知用户，并顺手确认两件小事（若用户已经在首句说清楚年份或要求「直接扫本机生成」，则跳过提问直接进 Step 2）：
1. **统计年份**：默认当年（`--year auto`），可指定具体年份（如 `--year 2026`）或全量（`--year all`）。
2. **网页端导出包（可选）**：如果用户平时也在 ChatGPT / Claude.ai / DeepSeek / Gemini 网页端聊很多，可把导出的 `.zip` 或 `conversations.json` 路径传给 `--import <路径>`（支持多次传入；导出步骤见 [supported-sources.md](./references/supported-sources.md)）。

---

### Step 2：运行本地多端采集与逐月分析引擎

执行采集脚本（默认只读、自动脱敏 API Key/Token、自动过滤系统提示词噪音、自动去重 T3 Code 与底层客户端，绝不双算）：

```bash
python3 <skill_dir>/scripts/collect_chats.py \
  --year <YEAR_OR_AUTO> \
  --name "<用户署名>" \
  --out "<输出目录，默认 ./ai-wrapped-YEAR>" \
  [--import "/path/to/chatgpt-export.zip"] \
  [--import "/path/to/claude-conversations.json"] \
  [--redact-pii]
```

脚本会在 `<输出目录>` 生成两份核心数据：
- `raw-metrics.json`：全年 + 12 个月精确统计、Top AI/模型/项目、24 小时作息、365 天热力图、最长连击、深夜高光、口头禅与 4 维人格分值。
- `prompt-digest.md`：压缩后的全年与 01–12 月真实脱敏对话抽样（约 10–25 KB，专门为你在下一步写出**有人味、不空洞、不编造**的逐月文案而准备）。

---

### Step 3：阅读 `prompt-digest.md`，撰写 `editorial.json`（灵魂所在）

**严禁跳过本步直接套用干巴巴的机器默认文案！** 读取 `<输出目录>/prompt-digest.md`，参考 [editorial-guide.md](./references/editorial-guide.md) 写出真正像 Spotify Wrapped × 网易云年度报告的精准叙事，保存为 `<输出目录>/editorial.json`：

```json
{
  "hero_subtitle": "一句话钩子（用真实数字与变化勾住读者）",
  "apps_commentary": "点评用户的 AI 搭档组合与切换习惯（1-2 句）",
  "clock_commentary": "结合最晚深夜高光时刻或作息规律写一句走心/幽默的话",
  "catchphrase_commentary": "点评用户最常对 AI 说的高频口头禅",
  "personality_verdict": "结合真实经历诠释这个 4 字母 AI 人格（2 句）",
  "top_topics": ["年度核心主题1", "主题2", "主题3", "主题4", "主题5"],
  "year_end_letter": "写给今年自己的 3-4 句年度收尾信，串起上半年到下半年的真实演进",
  "months": {
    "01": {
      "headline": "8-16字强冲击海报标题（如：从零手搓第一套自动化流）",
      "vibe": "2-4词英文或短中文情绪标签（如：BUILD MODE）",
      "topics": ["本月真实项目/主题1", "主题2", "主题3"],
      "highlight": "1句具体到日期或真实突破的本月高光时刻",
      "summary": "2-3句有画面感、有细节的月度编辑手记"
    }
    // 依次覆盖 "01" 到 "12"
  }
}
```

**铁律（必须遵守）**：
- **绝不编造空白月份**：如果 `prompt-digest.md` 标明某月 `[无本地记录]`，必须如实写成「离线充电 / 网页端待补录」风格，严禁虚构项目或事件。
- **零假大空 AI 腔**：禁用「赋能」「生态」「波澜壮阔的旅程」「在数字浪潮中」等套话，直接引用真实项目名、真实深夜时间、真实踩坑与成果。

---

### Step 4：渲染 Spotify Wrapped 网页与可选高清 PNG 分享卡

运行渲染器生成完整报告：

```bash
python3 <skill_dir>/scripts/render_wrapped.py \
  --metrics "<输出目录>/raw-metrics.json" \
  --editorial "<输出目录>/editorial.json"
```

产出文件：
- **`<输出目录>/index.html`**：单文件零依赖 Spotify Wrapped 交互网页（内置 `☰ 逐月全景` + `▶ 卡片故事` 切换、顶部 `01–12` 月份快跳栏、12 套高对比 Spotify 撞色月度海报章节、365 天绿格热力图、4 维 AI 人格卡与底部一键分享海报卡）。
- **`<输出目录>/wrapped-summary.md`**：可直接贴入 Notion / Obsidian 的年度总结文档。

（可选）若用户想把总结卡或 12 个月卡片发朋友圈 / 小红书 / X，再运行高清 PNG 导出器：

```bash
python3 <skill_dir>/scripts/export_cards.py \
  --html "<输出目录>/index.html" \
  --preset card \
  --cards core   # 可选 core（6张核心卡）/ months（12个月份卡）/ all（全部20张）
```

完成后向用户给出结果概览（包含总消息数、点亮月份数、Top AI 搭档、年度人格与文件链接），并提示可在浏览器打开 `index.html` 切换「故事卡片」或「逐月全景」阅读。

---

## 参考文档

- [supported-sources.md](./references/supported-sources.md) — 20+ 本地 AI 软件自动扫描路径与 ChatGPT / Claude / DeepSeek / Gemini 网页端导出指南
- [editorial-guide.md](./references/editorial-guide.md) — Spotify Wrapped × 网易云年度文案写作法则与 16 型 AI 人格速查
- [spotify-design-spec.md](./references/spotify-design-spec.md) — Spotify 撞色色板、字体排版与卡片导出尺寸规范

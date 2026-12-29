# 支持的 AI 聊天数据源与网页端导出指南（v8.7.0）

`collect_chats.py`（v8.7.0）坚持 **100% 本地脚本离线运行 + 只读打开原库（SQLite `mode=ro`，绝不修改聊天数据库内容）+ 默认自动密钥与 PII 脱敏**，脚本本身不发起任何网络请求。时区默认跟随每条消息发生时的本机系统时区；在 Windows 环境下若未安装 `tzdata` 包且显式传入欧美夏令时 `--tz`（如 `America/New_York`、`Europe/London`），会回退到固定标准时差，如需精算夏令时可执行 `pip install tzdata` 或省略 `--tz` 沿用本机时区。

---

## 一、自动扫描的本地 AI 软件（零配置开箱即用）

| AI 软件 / 工具 | 默认扫描路径（macOS / Windows / Linux） | 特性说明 |
| :--- | :--- | :--- |
| **Codex CLI / Codex Desktop** | `~/.codex/sessions/**/*.jsonl(.zst)`、`~/.codex/archived_sessions/` | 原生流式解压 `.jsonl.zst`（支持 Py3.14 `compression.zstd` / `zstandard` / `zstd` CLI，缺失时显式告警）；按 `meta.id` 原生线程隔离防父子覆盖；按块级 `provenance` 剥离技能与环境注入 |
| **Antigravity / T3 Code ACP** | `~/.gemini/antigravity/brain/**/transcript.jsonl`、`~/.t3/userdata/providers/antigravity/**/transcript.jsonl` | 按首步系统消息 `sender` 确定性识别原生子代理；自动从 `transcript_full.jsonl` 回读被截断的用户与助手全文；跳过 `CANCELED` 回复 |
| **T3 Code（标题与归因增强）** | `~/.t3/userdata/statev2.sqlite` | 通过 `nativeThreadRef.nativeId` 精准关联原生会话补全标题，并读取消息级 `createdBy` 与 `scheduled_tasks` 剥离代理代发提示与定时任务，**严格不重复统计消息** |
| **Claude Code** | `~/.claude/projects/**/*.jsonl` | 自动识别 `custom-title`、模型与项目目录；独立隔离 `subagents/agent-*.jsonl` 避免覆盖主会话，自动跳过单行 `isSidechain` 与 `isMeta` |
| **Kimi Code** | `~/.kimi-code/session_index.jsonl`、`~/.kimi-code/sessions/`、`~/.kimi/sessions/` | 用原生 `origin.kind` 剔除 `skill_activation`/`task`/`injection` 非真人输入，从 `agent.message.appended` 按 `messageId` 去重还原完整助手回复 |
| **WorkBuddy / CodeBuddy** | `~/.workbuddy-ai/projects/**/*.jsonl`、`~/.workbuddy/projects/**/*.jsonl`、`~/.codebuddy/projects/**/*.jsonl` | 联合读取 `workbuddy.db` 标题与过滤后台自动化任务，精准提取 `input_text`/`output_text` 与模型名 |
| **MiniMax Code** | `~/.minimax/v2/sqlite/runtime-state.sqlite` | 只读查询 `local_runtime_sessions`、`local_runtime_message_rows` 与 `local_runtime_token_usage`（兼容旧表回退），跳过压缩/系统续跑行并分离定时与子代理 |
| **Cursor** | `Cursor/User/globalStorage/state.vscdb`、`workspaceStorage/*/state.vscdb` | 兼容新版 `cursorDiskKV` (`composerData:*` / `bubbleId:*`) 与旧版 `ItemTable` |
| **OpenCode** | `$XDG_DATA_HOME/opencode/opencode.db` / `%LOCALAPPDATA%\opencode\opencode.db` 与 `storage/message/` | 兼容跨平台 XDG/Windows 路径，自动识别 `parent_id` 子代理与过滤 `synthetic`/`ignored` 块 |
| **Gemini CLI** | `~/.gemini/tmp/**/chats/*.json` | 自动提取用户与 Gemini 对话及模型名 |
| **Qwen Code** | `~/.qwen/tmp/**/chats/*.json`、`~/.qwen/projects/**/*.jsonl` | 兼容 JSON 与 JSONL 两种日志形态 |
| **Cline / Roo Code / Kilo Code** | VS Code / Cursor / Windsurf / Trae 的 `globalStorage/*/tasks/*` | 读取 `ui_messages.json` 或 `api_conversation_history.json` |
| **OpenClaw** | `~/.openclaw/agents/**/sessions/*.jsonl` | 自动跳过 `.trajectory.jsonl` 避免重复，支持 `model_change` 的 `modelId` |
| **QClaw** | `~/.qclaw/agents/**/sessions/*.jsonl` | 自动跳过 `.trajectory.jsonl`，过滤 `modelroute` 内部路由占位符 |
| **Pi Agent** | `~/.pi/agent/sessions/**/*.jsonl` | 原生解析 JSONL 对话与工作区 |
| **Goose (Block)** | `~/.local/share/goose/sessions/*.jsonl` | 原生解析对话日志 |
| **Factory Droid** | `~/.factory/sessions/**/*.jsonl` | 原生解析对话日志 |
| **LM Studio / Jan** | `~/.lmstudio/conversations/*.json`、`~/jan/threads/*/messages.jsonl` | 支持本地大模型客户端聊天记录 |

---

### Claude 封号雷达

采集器只读以下证据，绝不登录或查询账户。

- 所选聊天中的第一人称封禁、停用或冻结陈述，以及带 Claude 或 Anthropic 上下文的真实错误。普通助手叙述、子代理、假设、示例和他人新闻会被过滤。此项无法覆盖每一种表达，也可能误判。
- 选中 `claude-code` 时，另读 `~/.claude/debug/*.txt` 和 `~/.claude/projects/**/*.jsonl` 中有日期的停用、封禁错误。使用 `--exclude claude-code` 可排除该本机来源。其他选中聊天中明确自述的事件仍会计入。
- 先按时区、年份与 `--as-of` 截止时刻过滤。相同时间、相同脱敏片段只计一次。以每组首条证据为起点，72 小时内归同一次事件，组内优先展示错误记录日期。
- `raw-metrics.json` 中的 `claude_bans` 保存检测事件数、错误数、聊天提及数、可选手动总数、日期、来源、证据类型和脱敏短片段。网页、海报与 Markdown 不发布证据原文。原始指标仍需妥善保存。
- `--claude-bans N` 是非负整数总数，可传 0。传入后显示为手动记录，保留原检测结果。网页端没有留下记录的事件可由用户提供总数。未检出仅代表本次数据范围内没有命中。

## 二、如何导入网页端 AI 聊天记录（补全全年 12 个月）

对于纯云端产品（数据不落明文在本地磁盘），只需花 1 分钟在官网导出数据包，然后把 `.zip` 或 `.json` 路径传给 `--import`（可多次传入，也可以直接传整个文件夹）：

```bash
python3 scripts/collect_chats.py \
  --year 2026 \
  --import ~/Downloads/chatgpt-export.zip \
  --import ~/Downloads/claude-export.zip \
  --import ~/Downloads/deepseek-conversations.json
```

### 各大平台导出入口

1. **ChatGPT（OpenAI）**
   - 路径：网页端 `Settings` → `Data controls` → `Export data` → 邮件收到 `.zip`（内含 `conversations.json` 或大账号分片 `conversations-000.json` 等）。
   - 自动沿 `current_node` 主分支读取、过滤隐藏消息与 `user_editable_context` 自定义指令，并识别模型（GPT-4o / o3 / GPT-6 等）。

2. **Claude（Anthropic 网页端 / 桌面端云端记录）**
   - 路径：`claude.ai` → `Settings` → `Privacy` → `Export Data` → 邮件收到 `.zip`（内含 `conversations.json`）。
   - 直接传入 `.zip` 或 `conversations.json`，自动解析 `chat_messages` 与会话标题。

3. **DeepSeek**
   - 路径：网页端设置 → 数据管理 → 导出数据（JSON / ZIP）。
   - 完整兼容 DeepSeek 官方 `fragments`（`REQUEST`/`RESPONSE`，自动跳过 `THINK`/`SEARCH`）、`mapping` 树与平铺 `messages` 数组。

4. **Google Gemini（网页端）**
   - 路径：[Google Takeout](https://takeout.google.com/) → 勾选 `My Activity` / `我的活动记录` → 仅选 `Gemini Apps` → 格式选 `JSON` → 下载 `MyActivity.json` 或 `我的活动记录.json`。
   - 自动剥离中英文提示前缀并跳过删除/打开记录。

5. **Meta Muse / Meta AI（纯云端）**
   - 路径：Meta Muse / Meta Accounts Center 官方数据导出 `.zip`（含 `manifest.json`、`conversations/*.json` 或 `.txt` 记录）。
   - 自动识别 `manifest.json` 索引并修复 Meta JSON 常见的 Latin-1/UTF-8 编码乱码；`--scan-downloads` 自动检测 `*muse*.zip` 与 `*meta*ai*.zip`。

6. **Cherry Studio / Chatbox / Kimi / 豆包 / Poe / Aider / 自定义导出**
   - 支持直接导入 JSON（含 `conversations` / `sessions` / `messages`）、JSONL、CSV（含 `timestamp, role, content` 列）或 Aider `.aider.chat.history.md`。
   - 如使用 `--scan-downloads`，脚本还会自动顺手检查 `~/Downloads` 下常见的 `conversations.json`、`*chatgpt*.zip`、`*claude*.zip`、`*deepseek*.zip`、`*muse*.zip`、`MyActivity.json`。

---

## 三、隐私与安全保障

- **零联网脚本**：采集与渲染全程在用户本机执行，脚本本身不发起任何 HTTP 请求。
- **默认自动密钥与 PII 脱敏**：所有提取进 `prompt-digest.md` 与 `raw-metrics.json` 的文本都会强制替换常见 API Key、私钥（含 PKCS#8）、URL 内嵌凭据、JWT、Bearer Token、邮箱、手机号、身份证号、微信号、IPv4 与用户目录路径（可用 `--no-redact-pii` 关闭 PII 脱敏）。
- **可选零文本出本机模式**：如不希望脱敏后的 `prompt-digest.md` 摘录进入云端 AI 助手撰写 `editorial.json`，可直接省略 `--editorial` 仅使用纯本地统计模板渲染。

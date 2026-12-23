# 支持的 AI 聊天数据源与网页端导出指南

`collect_chats.py` 坚持 **100% 本地离线 + 严格只读（SQLite `mode=ro`）+ 自动密钥脱敏**，无需联网上传任何聊天记录。

---

## 一、自动扫描的本地 AI 软件（零配置开箱即用）

| AI 软件 / 工具 | 默认扫描路径（macOS / Windows / Linux） | 特性说明 |
| :--- | :--- | :--- |
| **Codex CLI / Codex Desktop** | `~/.codex/sessions/**/*.jsonl(.zst)`、`~/.codex/archived_sessions/` | 原生流式解压 `.jsonl.zst`；自动区分主会话与子代理，防止提示词污染 |
| **Antigravity / T3 Code ACP** | `~/.gemini/antigravity/brain/**/transcript.jsonl`、`~/.t3/userdata/providers/antigravity/**/transcript.jsonl` | 自动剥离 `<t3_code_instructions>` 与系统包装，仅提取真实 `<user_request>` 与模型回复 |
| **T3 Code（标题增强）** | `~/.t3/userdata/statev2.sqlite` | 只读查询线程标题用于补全 Antigravity / Codex / Claude 主题名，**严格不重复统计消息** |
| **Claude Code** | `~/.claude/projects/**/*.jsonl` | 自动识别 `custom-title`、模型与项目目录，自动跳过 `isSidechain` 子代理噪音 |
| **Kimi Code** | `~/.kimi-code/session_index.jsonl` → `agents/*/wire.jsonl` | 解析 `context.append_message` 与 `llm.request` 模型轨迹 |
| **Cursor** | `Cursor/User/globalStorage/state.vscdb`、`workspaceStorage/*/state.vscdb` | 兼容新版 `cursorDiskKV` (`composerData:*` / `bubbleId:*`) 与旧版 `ItemTable` |
| **OpenCode** | `~/.local/share/opencode/opencode.db` 与 `storage/message/` | 同时兼容 SQLite 新版与 JSON 目录旧版 |
| **Gemini CLI** | `~/.gemini/tmp/**/chats/*.json` | 自动提取用户与 Gemini 对话及模型名 |
| **Qwen Code** | `~/.qwen/tmp/**/chats/*.json`、`~/.qwen/projects/**/*.jsonl` | 兼容 JSON 与 JSONL 两种日志形态 |
| **Cline / Roo Code / Kilo Code** | VS Code / Cursor / Windsurf / Trae 的 `globalStorage/*/tasks/*` | 读取 `ui_messages.json` 或 `api_conversation_history.json` |
| **OpenClaw / QClaw** | `~/.openclaw/agents/**/sessions/*.jsonl` | 自动跳过 `.trajectory.jsonl` 避免重复 |
| **Pi Agent** | `~/.pi/agent/sessions/**/*.jsonl` | 原生解析 JSONL 对话与工作区 |
| **Goose (Block)** | `~/.local/share/goose/sessions/*.jsonl` | 原生解析对话日志 |
| **Factory Droid** | `~/.factory/sessions/**/*.jsonl` | 原生解析对话日志 |
| **LM Studio / Jan** | `~/.lmstudio/conversations/*.json`、`~/jan/threads/*/messages.jsonl` | 支持本地大模型客户端聊天记录 |

---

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
   - 路径：网页端 `Settings` → `Data controls` → `Export data` → 邮件收到 `.zip`（内含 `conversations.json`）。
   - 直接传入 `.zip` 或解压后的 `conversations.json` 即可，脚本会自动遍历 `mapping` 对话树并识别模型（GPT-4o / o3 / GPT-5 等）。

2. **Claude（Anthropic 网页端 / 桌面端云端记录）**
   - 路径：`claude.ai` → `Settings` → `Privacy` → `Export Data` → 邮件收到 `.zip`（内含 `conversations.json`）。
   - 直接传入 `.zip` 或 `conversations.json`，自动解析 `chat_messages` 与会话标题。

3. **DeepSeek**
   - 路径：网页端设置 → 数据管理 → 导出数据（JSON / ZIP）。
   - 同时兼容 `mapping` 树结构与平铺 `messages` 数组，自动归类至 `DeepSeek`。

4. **Google Gemini（网页端）**
   - 路径：[Google Takeout](https://takeout.google.com/) → 勾选 `My Activity` → 仅选 `Gemini Apps` → 格式选 `JSON` → 下载 `MyActivity.json`。
   - 传入 `.zip` 或 `MyActivity.json` 即可解析全年提问记录。

5. **Cherry Studio / Chatbox / Kimi / 豆包 / Poe / Aider / 自定义导出**
   - 支持直接导入 JSON（含 `conversations` / `sessions` / `messages`）、JSONL、CSV（含 `timestamp, role, content` 列）或 Aider `.aider.chat.history.md`。
   - 如使用 `--scan-downloads`，脚本还会自动顺手检查 `~/Downloads` 下常见的 `conversations.json`、`*chatgpt*.zip`、`*claude*.zip`、`*deepseek*.zip`、`MyActivity.json`。

---

## 三、隐私与安全保障

- **零联网**：全程在用户本机执行，不发起任何 HTTP 请求。
- **自动密钥脱敏**：无论是否开启 `--redact-pii`，所有提取进 `prompt-digest.md` 与 `raw-metrics.json` 的文本都会强制替换 OpenAI/Anthropic/GitHub/Google/AWS/Slack 密钥、JWT、Bearer Token 与私钥块，并隐藏本机用户主目录绝对路径。
- **可选 PII 脱敏**：加上 `--redact-pii` 可额外隐藏邮箱、手机号与 IP 地址。

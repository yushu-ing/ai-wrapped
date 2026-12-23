# 🎵 AI Wrapped · 全平台 AI 聊天记录年终总结 Skill（Spotify Wrapped 排版）

**100% 本地离线 · 严格只读 · 零 Python 第三方依赖 · 跨平台通用（Antigravity / T3 Code / Claude Code / Codex / Cursor / OpenClaw）**

装上这个 Skill 后，只需对你的 AI 助手说一句 **「帮我生成今年的 AI 年终总结」**，它就会自动扫描你电脑里的**当前 AI 工具 + 其他所有 AI 软件聊天记录**（也支持导入 ChatGPT / Claude.ai / DeepSeek / Gemini 网页端导出包），按 **01 月 → 12 月** 逐月提炼真实数据与故事，生成一份 **Spotify Wrapped 霓虹撞色排版** 的交互式年终总结！

---

## ✨ 吸收各大软件年度报告精髓

- **Spotify Wrapped 视觉内核**：黑曜石底色 + 12 套高对比霓虹撞色月度海报章节 + 超大展示数字 + 6 种原生矢量几何纹样 + **故事卡片模式 (`▶ Story`)** / **逐月全景模式 (`☰ Scroll`)** 双视图切换 + 底部「一张图发朋友圈」总结海报卡。
- **Apple Music Replay 逐月里程碑**：**01 月至 12 月** 每一个月独立成章——当月对话数、消息数、文字体量、活跃天数、环比趋势、AI 阵营占比条、主力模型、Top 关注焦点、本月高光时刻与有温度的编辑手记（空白月份如实留白，绝不编造）。
- **网易云音乐年度报告人味细节**：凌晨 `00:00–05:30` 深夜高光时刻精确到日期与分钟、你对 AI 说得最多的「年度口头禅」贴纸墙、写给今年自己的年度收尾信。
- **GitHub Unwrapped × Duolingo 成就感**：365 天霓虹绿活跃热力图、最长连续打卡天数、年度爆肝日、最长单次深聊轮数。
- **4 维 16 型 AI 人格卡**：基于真实作息、提问深度、多模切换率与爆发节奏自动定型（如 `NBPM · 午夜跨模架构狂魔`）。

---

## 🔍 支持的 AI 软件（本地自动扫 + 网页导出导入）

- **本地自动扫描（15+ 工具）**：Codex CLI / Codex Desktop（原生支持 `.jsonl.zst`）、Antigravity / T3 Code ACP、T3 Code（只读补全线程标题，零双算）、Claude Code、Kimi Code、Cursor、OpenCode、Gemini CLI、Qwen Code、Cline / Roo Code / Kilo Code、OpenClaw / QClaw、Pi Agent、Goose、Factory Droid、LM Studio、Jan。
- **网页端导出包一键合并（`--import`）**：ChatGPT 官方导出（`.zip` / `conversations.json`）、Claude.ai 官方导出、DeepSeek 导出、Google Takeout Gemini（`MyActivity.json`）、Cherry Studio / Chatbox / Aider / 通用 JSON·JSONL·CSV·Markdown。

---

## 🚀 30 秒一键安装

### macOS / Linux

```bash
git clone <your-repo-url> ai-wrapped-skill
cd ai-wrapped-skill

# 一键安装到 Antigravity / Claude Code / Codex / Cursor / ~/.agents
./install.sh --target all --symlink
```

### Windows (PowerShell)

```powershell
.\install.ps1 -Target all
```

### 安装后怎么用？

新开一个对话，直接对你的 AI 说：
- `帮我生成 2026 年的 AI 年终总结`
- `扫描我电脑上所有 AI 软件的聊天记录，做一个 Spotify 排版的逐月年终总结`
- `把 ~/Downloads/chatgpt-export.zip 也加进来，一起生成我的 AI Wrapped`

### 也可以直接在终端独立运行（零依赖）

```bash
# 1. 探测本机有哪些 AI 软件聊天记录
python3 skills/ai-wrapped/scripts/collect_chats.py --discover-only

# 2. 扫描全平台聊天记录并输出逐月数据 + 脱敏摘要
python3 skills/ai-wrapped/scripts/collect_chats.py --year auto --name "你的名字" --out ./my-ai-wrapped

# 3. 渲染 Spotify Wrapped 网页 + Markdown 归档
python3 skills/ai-wrapped/scripts/render_wrapped.py --metrics ./my-ai-wrapped/raw-metrics.json

# 4. （可选）导出高清 PNG 分享卡（3:4 小红书/朋友圈 或 9:16 竖屏故事）
python3 skills/ai-wrapped/scripts/export_cards.py --html ./my-ai-wrapped/index.html --preset card --cards core
```

---

## 🔒 隐私承诺

- 全程 **100% 本地离线运行**，所有 SQLite 数据库均以只读模式（`mode=ro`）打开，绝不改动原有聊天记录。
- 自动脱敏 OpenAI / Anthropic / GitHub / Google / AWS / Slack 密钥、JWT、Bearer Token、私钥与本机路径；加 `--redact-pii` 还可同步脱敏邮箱、手机号与 IP。

---

## 🧪 运行自动化测试

```bash
python3 -m unittest discover -s tests -v
```

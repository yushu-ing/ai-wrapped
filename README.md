# AI Wrapped 4.0 · 我的年度 AI 报告

把散落在本机和网页导出包里的对话整理成一本 **24 页的互动年报**。以网易云音乐年度报告真实配色为基调，内嵌 4 组 Blender Cycles 光追 3D 视效与 60fps 无缝循环（星海暮光、黑胶红标唱片、夜紫弦月与液态丝绸极光），从第一句提问翻到 1–12 月逐月故事，再把最想留下的一页存成海报。

**采集和渲染只用 Python 标准库。** 网页把插图、3D 循环视频、图标、样式和脚本全部去重内嵌进同一个 `index.html`（约 1.7 MB），完全离线打开；传入 `--no-video` 可切换纯静态高精图轻量模式。导出 PNG 另需本机 Chrome、Chromium 或 Edge。

## 安装 Skill

在仓库根目录执行适用于自己系统的命令。安装脚本会替换目标位置已有的同名 Skill。只想在当前项目使用时，可传 `--project .` 或 `-Project .`。

```bash
# macOS / Linux
./install.sh --target all --symlink
```

```powershell
# Windows
.\install.ps1 -Target all
```

新开对话，告诉助手「帮我生成 2026 年的 AI 年终总结，按月写，导出 10 月和 12 月的海报」。也可以给出想合并的网页导出包、署名和时区。

支持 Codex、Antigravity、Claude Code、Kimi Code、OpenCode、Cursor、Gemini CLI、Qwen Code、Cline 系列、OpenClaw、Pi Agent 等本机记录。T3 Code 仅用于补全标题。ChatGPT、Claude、DeepSeek、Gemini 等网页端可以通过导出包补录。详见[数据源说明](skills/ai-wrapped/references/supported-sources.md)。

## 直接生成报告

从仓库根目录运行以下命令。读取压缩的 Codex `.jsonl.zst` 记录需要本机有 `zstd` 命令或可选的 `zstandard` Python 包。

```bash
python3 skills/ai-wrapped/scripts/collect_chats.py --discover-only
python3 skills/ai-wrapped/scripts/collect_chats.py \
  --year 2026 --name "小林" --redact-pii --out ./my-ai-wrapped
python3 skills/ai-wrapped/scripts/render_wrapped.py \
  --metrics ./my-ai-wrapped/raw-metrics.json
```

- `--year auto` 优先使用当年。当年不足 5 条消息时，选择记录最多的可用年份。`--year all` 按历年同月汇总，保留闰日。
- `--tz Asia/Shanghai` 可指定统计时区。`--as-of 2026-12-23T14:00:00+08:00` 将采集范围限定到该时刻，包含边界。
- `--sources codex,claude-code` 可以限定本地来源。`--import ~/Downloads/chatgpt-export.zip` 可以重复传入。
- 采集器写出 `raw-metrics.json` 和 `prompt-digest.md`。助手根据[文案指南](skills/ai-wrapped/references/editorial-guide.md)编写 `editorial.json`，重新渲染时传入 `--editorial ./my-ai-wrapped/editorial.json`。省略该参数会使用数据生成的默认文案，已有的编辑稿会保留。
- 在输出目录打开 `index.html` 阅读，`wrapped-summary.md` 适合存档。单独复制 HTML 即可带走整份报告。

## 两种读法

| 入口 | 操作 |
| --- | --- |
| 卡片故事 | 方向键、空格、左右或上下滑动翻页。点第一问看背面，按 Esc 切至全景。 |
| 逐月全景 | 用吸顶的 01–12 月份栏跳转，或点星轨图中的任一列。点击「重看开场」可重播。 |
| 分享海报 | 在尾页切换星海蓝、森林绿、晚霞红。 |
| 快捷入口 | `?skipIntro=1` 跳过开场，`?card=opening&side=B` 查看背面，`?card=finale&theme=red` 查看晚霞红海报。 |

星轨每列按日期分段，亮度随消息量变化。夜景楼群统计 **22:00–次日 05:30 的双方消息**，每条归入它实际发生的当地月份。楼下引文只取 **00:00–05:30 的用户提问**。没有记录的月份仍有独立章节，方便以后补录。

## 导出 PNG

```bash
python3 skills/ai-wrapped/scripts/export_cards.py \
  --html ./my-ai-wrapped/index.html --preset card --cards cover,apps,clock,month-10,finale \
  --out ./my-ai-wrapped/cards
python3 skills/ai-wrapped/scripts/export_cards.py \
  --html ./my-ai-wrapped/index.html --preset story --cards opening,finale \
  --side B --theme green --out ./my-ai-wrapped/stories
```

`card` 为 1080 × 1440，`story` 为 1080 × 1920，`poster` 为 1280 × 960。`--cards` 接受 `core`（默认 6 张）、`months`（12 张）、`all`（24 张）或逗号分隔的[卡片 ID](skills/ai-wrapped/references/spotify-design-spec.md)。有单张失败时命令返回非零状态，输出的 `failed` 会列出具体卡片。

## 隐私与验证

脚本在本机读取记录，SQLite 数据库以只读模式打开。常见凭据和用户目录会自动脱敏，`--redact-pii` 额外处理邮箱、部分手机号和 IPv4 地址。脱敏有覆盖范围，项目名、对话摘录、时间和署名仍可能识别个人。交给在线助手润色前先检查摘要，公开发布前逐张检查海报，妥善保管原始指标和完整网页。

```bash
python3 -m unittest discover -s tests -v

# 开发时可选，需要 Node.js、Playwright 和 Chrome
node tests/check_layout.cjs ./my-ai-wrapped/index.html
```

视觉设计参考网易云音乐年度听歌报告。项目使用独立插图和本地 SVG 图标，Lucide 与 Feather 的许可随图标文件一并分发。

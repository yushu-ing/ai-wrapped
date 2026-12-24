# AI Wrapped 5.0 · 我的年度 AI 报告

从第一句提问，到今年最常说的那几个字，AI Wrapped 把本机和网页导出的对话做成一本可以翻阅的年报。**每个月都有一页**。2026 年有记录的月份，个人海报下方附一则当月新闻。没有记录的月份，打开一篇带日期、品牌图标和黄色重点标记的双语科技新闻。开场可以直达第一个有记录的月份。

## 这一版有什么

- 得意黑大标题、逐位滚动的数字、真实品牌标识。按消息量排出常用 Agent 和模型，最后一起揭晓年度搭档、模型、口头禅和常用词。
- 离线 WebGL 星空随翻页加速，月度配色随章节过渡。开场的地平线与黑胶分别在封面和搭档榜重现，深夜亮起弦月，分享海报流过极光。星舰一页使用 SpaceX 真实发射和助推器回收画面。
- 每六个月轮换一组版式。个人页从大数字、应用占比环切换到宽幅月景、分栏海报、每日曲线与庆典海报。点击短讯标题展开当月新闻。2026 年上半年每期配一张主题图，从二月键盘上的水晶龙虾到六月极光中的手机。
- 主题海报可以切换星海蓝、森林绿、晚霞红。2026 版在海报后另有 GPT-Ada 邀请预览彩蛋。榜单按可用数据生成，完整 2026 版共 28 页。

**采集和渲染只用 Python 标准库。** 字体、图标、插图、视频、文案和脚本一起写入独立的 `index.html`。浏览器离线打开即可阅读。传入 `--no-video` 只省略电影，保留高清静帧和交互。系统开启减少动态效果或进入单卡导出时，自动显示静态终值。PNG 导出需要本机 Chrome、Chromium 或 Edge。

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
- 「Claude 封号雷达」只统计所选聊天和本地错误记录里的疑似事件，72 小时内的重复线索归为一组。知道全年实际总数时，可传 `--claude-bans 2` 或 `--claude-bans 0` 覆盖展示值。它不会查询账号状态。
- 采集器写出 `raw-metrics.json` 和 `prompt-digest.md`。助手根据[文案指南](skills/ai-wrapped/references/editorial-guide.md)编写 `editorial.json`，重新渲染时传入 `--editorial ./my-ai-wrapped/editorial.json`。省略该参数会使用数据生成的默认文案，已有的编辑稿会保留。
- 在输出目录打开 `index.html` 阅读，`wrapped-summary.md` 适合存档。单独复制 HTML 即可带走整份报告。

## 两种读法

| 入口 | 操作 |
| --- | --- |
| 卡片故事 | 用触屏、鼠标拖动、触控板或滚轮上下或左右翻页，也可用方向键或空格。点第一问翻面，按 Esc 切至全景。 |
| 逐月全景 | 用顶部 01–12 月份栏或星轨直达任一月。亮色月份有本地记录。点击「重看开场」可重播。 |
| 新闻全文 | 点击活跃月短讯的 `ai-dispatch.local ↗` 展开本月文章。点击「返回本月」或按 Esc 回到海报。地址只作版面标识。 |
| 月报语言 | 点击任一期新闻的「中 / EN」同步切换所有月份。默认跟随浏览器的中英文偏好，其他语言用中文。可传 `?lang=en` 或 `?lang=zh`。 |
| 分享海报 | 在 `finale` 选择配色，换色同时影响背景与星光。 |
| 快捷入口 | `?skipIntro=1` 跳过开场，`?card=opening&side=B` 查看背面，`?card=finale&theme=red` 查看晚霞红海报。 |

星轨每列按日期分段，亮度随消息量变化。夜景楼群统计 **22:00–次日 05:30 的双方消息**，每条归入它实际发生的当地月份。楼下引文只取 **00:00–05:30 的用户提问**。模型份额按带模型标记的消息计算。口头禅和常用词只统计用户提问。

## 自定义每月新闻

[2026 月报](skills/ai-wrapped/references/chronicle-2026.md)随技能离线提供，单独记录行业事件。切换新闻语言时，个人故事和原话保持原文。其他年份和历年合计默认保留月景与补录说明。编辑稿可以用 `months.MM.chronicle` 更换任意月份的新闻。字符串供两种语言共用，对象可指定双语和品牌，`false` 关闭当月新闻。

```json
{
  "months": {
    "02": {
      "chronicle": {
        "zh": "二月，Claude Opus 4.6 登场",
        "en": "Claude Opus 4.6 arrives in February",
        "brand": "claude",
        "date": "2026.02.05",
        "highlight": {"zh": "Claude Opus 4.6", "en": "Claude Opus 4.6"}
      }
    }
  }
}
```

`highlight` 逐字匹配纯文本，匹配到的短语会有黄色笔触。自定义短讯会替换原有新闻和配图，避免沿用无关的日期、品牌、图像或正文。

## 导出 PNG

```bash
python3 skills/ai-wrapped/scripts/export_cards.py \
  --html ./my-ai-wrapped/index.html --preset card --cards cover,apps,clock,month-10,finale \
  --out ./my-ai-wrapped/cards
python3 skills/ai-wrapped/scripts/export_cards.py \
  --html ./my-ai-wrapped/index.html --preset story --cards opening,finale \
  --side B --theme green --out ./my-ai-wrapped/stories
python3 skills/ai-wrapped/scripts/export_cards.py \
  --html ./my-ai-wrapped/index.html --preset card --cards months --lang en \
  --out ./my-ai-wrapped/cards
python3 skills/ai-wrapped/scripts/export_cards.py \
  --html ./my-ai-wrapped/index.html --cards month-10 --edition full --lang en \
  --out ./my-ai-wrapped/cards
```

`card` 为 1080 × 1440，`story` 为 1080 × 1920，`poster` 为 1280 × 960。`--cards` 接受 `core`（默认精选）、`months`（12 个月）、`all`（全部已渲染页面）或逗号分隔的[卡片 ID](skills/ai-wrapped/references/spotify-design-spec.md)。默认导出个人海报或该月的新闻页。`--edition full` 优先导出当月全文，文件名带 `-full`。英文导出再加 `-en`。也可在 HTML 路径后加 `?card=month-10&edition=full&lang=en`。有单张失败时命令返回非零状态，输出的 `failed` 会列出具体卡片。

## 隐私与验证

脚本在本机读取记录，SQLite 数据库以只读模式打开。常见凭据和用户目录会自动脱敏，`--redact-pii` 额外处理邮箱、部分手机号和 IPv4 地址。脱敏有覆盖范围，项目名、对话摘录、时间和署名仍可能识别个人。交给在线助手润色前先检查摘要，公开发布前逐张检查海报，妥善保管原始指标和完整网页。

```bash
python3 -m unittest discover -s tests -v

# 开发时可选，需要 Node.js、Playwright 和 Chrome
node tests/check_layout.cjs ./my-ai-wrapped/index.html
# 用测试数据生成有双语新闻、模型和活跃月份的完整报告，检查真实 WebGL 和交互
python3 tests/render_fixture.py ./my-ai-wrapped/test-report
node tests/check_motion.cjs ./my-ai-wrapped/test-report/index.html
python3 tests/render_fixture.py --all-active ./my-ai-wrapped/all-active
node tests/check_layout.cjs ./my-ai-wrapped/all-active/index.html
```

动态测试会读取 WebGL 像素、检查五段影片在七处的播放和遮挡情况，并模拟滚轮、拖动、触摸与新闻语言切换。布局测试用模拟的 60 Hz 和 120 Hz 时间戳检查动画时长。实际帧率取决于设备。

视觉设计参考网易云音乐年度听歌报告。得意黑子集 Wrapped Display 按 [SIL OFL 1.1](skills/ai-wrapped/assets/fonts/OFL.txt) 分发。品牌 SVG 来自 [Lobe Icons](skills/ai-wrapped/assets/logos/LICENSE)，Lucide 与 Feather 许可保存在图标文件中。应用图标、品牌标识与 SpaceX 影像的权利归各自权利人。相关说明见[视觉与导出规范](skills/ai-wrapped/references/spotify-design-spec.md)。

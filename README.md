# AI Wrapped 7.1 · 我的年度 AI 报告

从第一句提问，到今年最常说的那几个字，AI Wrapped 把本地和网页导出的对话做成一本可以翻阅的年报。打开报告默认读中文，在顶部工具栏可以切到英文。每个自然月都有入口。

## 这一版有什么

- **个人海报和当月新闻分开读。** 个人页轮换六种构图，展示大数字、应用占比、每日曲线和一句高光。完整手记留在 Markdown。2026 年无本地记录的月份展示两段式科技新闻。
- **一次滑动看一则新闻，还有跨月回响。** 2026 年下半年有记录的月份，翻过个人海报，品牌标志先从右侧进入，展开第一则大事。再滑一次，第二则插入同一页，并在对应月份弹出「短命项目回响」（例如 3 月顺风上线的腾讯 QClaw、9 月官宣停运、12 月 24 日正式停服，以及 Sora 消费端、ChatGPT Atlas 关停）。月份和具体日期用大字标出。全景和导出图同时展示两则。
- **滚轮向下，画面也会向左。** 故事模式有七种转场。八月由蓝色鲸鱼娘推开旧页，身后带着一串气泡。离线 WebGL 星空随章节和手势改变颜色、速度与视角。
- **纯净人机字数正面硬刚。** 「字海回响」独立章节基于 Codex 块级 `provenance`、Kimi `origin.kind`、Antigravity 原生子代理识别与 T3 消息级 `createdBy` 剥离技能注入与代理互发提示，同屏对比真实人类输入字数与 AI 回复字数、放大倍数、双色能量条、《三体》全集与 A4 纸张数，并透明披露已过滤注入量与后台委派协作场次。
- **在手机上看清每一天。** 日历分上、下半年两排，每天一格。星轨的月份、日期、夜景楼群的数字和 24 小时曲线的刻度同步放大。深聊清单一行一条标题。
- **第 16 飞星舰双回收与年度之最。** 2026 年 12 月 21–22 日第 16 飞双回收实拍，对应月份（5/7/9/11/12 月）同步挂上星舰状态徽章。年度之最使用旋转玻璃金环，最后可以挑选三色海报。
- **16 款 2026 主题盲盒珍藏卡 × 4090 Blender 3D 雕塑卡背与物理撕包（方案 B 一发入魂锁死）。** 翻到 `share-card`，金属卡包悬浮于金色星盘与双星轨之中；向右划开金色封口或轻触即可播放 RTX 4090 Blender Cycles 60fps 物理撕包动画（实体卡先背面朝外滑出展示雕塑金蓝星盘卡背，再 180° 翻转揭晓卡面），按真实概率梯度揭晓属于你的 1 款 3:4 艺术珍藏卡（含黑猫口头禅、海上日出、金属黑胶、凌晨终端、养龙虾、24K 金条内存荒、美加墨世界杯 106'、震惊瘫坐、雾海上的奶蛙、蓝色大肥鱼、十三年落日、星舰 F16、重返月球、**722 篇数学证明 7% 隐藏款**，以及 **0.5% 绝版 BLG S16 夺冠 / 0.5% CS2 科隆 Major**），聚焦五项核心个人数据；支持点击卡面或「卡背」按钮 3D 翻面欣赏 Blender Cycles 渲染的蓝金矶镂星盘卡背与专属编号铭牌，支持离线一键下载满版 `1080×1440` 正/背面高清 PNG 与原生分享（亦支持 `--side B` 导出卡背）。
- **倒数第二页解压彩蛋小游戏（`swat-game`）。** 紧接盲盒珍藏卡、位于尾声 `ada-stinger` 之前，隐藏 20 秒限时离线小游戏：挥动 ChatGPT 螺旋网格苍蝇拍，拍飞乱窜的 Claude 图标与 403/Opus 目标，支持桌面鼠标跟随、手机触屏即拍、连击段位与可选 Web Audio 合成音效。
- 页数随记录和新闻增减。2026 年若有完整榜单、七月至十二月有记录、其余月份无记录，共 37 页（含倒数第二页彩蛋小游戏与尾声）。全年都有记录时共 43 页。新闻第二条与全文共用当月新闻页码。

**采集和渲染只用 Python 标准库。** 字体、图标、插图、视频、文案和脚本一起写入独立的 `index.html`。浏览器离线打开即可阅读。渲染时传入 `--no-video` 可省略电影，`--no-mascot` 可省略跑动精灵与鲸鱼娘卡，`--no-game` 可关闭尾声小游戏，`--card <id>` 可预览指定盲盒卡面，`--lang en` 可让网页初次打开就显示英文，`--brand off` 可隐藏工作室出品署名，`--brand-qr <图片>` 可替换为自定义二维码。系统开启减少动态效果或进入单卡导出时，自动显示静态终值。PNG 导出需要本机 Chrome、Chromium 或 Edge。

## 安装 Skill

支持 **Skills CLI 一键安装**、**Claude Code 插件市场**或仓库本地脚本安装。脚本安装会自动覆盖目标位置已有的同名 Skill；只想在某个独立项目中使用时，传 `--project /path/to/your-project` 或 `-Project C:\path\to\your-project`（不可指向本仓库自身目录）。

```bash
# 推荐：通用 Skills CLI（自动识别 30+ AI 客户端）
npx skills add yushu-ing/ai-wrapped
```

```bash
# macOS / Linux（仓库根目录）
./install.sh --target all --symlink
```

```powershell
# Windows（推荐绕过默认 Restricted 执行策略，兼容 PowerShell 5.1 与 7）
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Target all
```

新开对话，告诉助手「帮我生成 2026 年的 AI 年终总结，按月写，导出 10 月和 12 月的海报」。也可以给出想合并的网页导出包、署名和时区。

支持 Codex、Antigravity、Claude Code、Kimi Code、WorkBuddy / CodeBuddy、MiniMax Code、QClaw、OpenClaw、OpenCode、Cursor、Gemini CLI、Qwen Code、Cline 系列、Pi Agent、Goose、Factory Droid、LM Studio、Jan 等本机记录；T3 Code 只读补全原生线程标题与人机归因（绝不重复计消息）；ChatGPT（含分片导出）、Claude、DeepSeek（含 `fragments` 格式）、Google Takeout（多语种）与 Meta Muse 网页端均可通过导出包补录。详见[数据源说明](skills/ai-wrapped/references/supported-sources.md)。

## 直接生成报告

以下命令均采用单行写法（macOS / Linux 用 `python3`，**Windows 建议替换为 `py -3` 或 `python`**）。请将 `--out` 输出到独立目录（如 `~/AI-Wrapped/2026`），不要放在 Skill 安装目录内。读取压缩的 Codex `.jsonl.zst` 记录需要本机有 `zstd` 命令或可选的 `zstandard` Python 包。

```bash
python3 skills/ai-wrapped/scripts/collect_chats.py --discover-only
python3 skills/ai-wrapped/scripts/collect_chats.py --year 2026 --name "你的署名" --out ~/AI-Wrapped/2026
python3 skills/ai-wrapped/scripts/render_wrapped.py --metrics ~/AI-Wrapped/2026/raw-metrics.json
```

- `--year auto` 在 1–2 月会优先选取记录更完整的上一年（方便跨年后补做年终总结），其余月份优先当年，当年不足 5 条消息时选择记录最多的可用年份。`--year all` 按历年同月汇总，保留闰日。
- `--tz Asia/Shanghai` 可指定统计时区（不传时按每条记录发生时的本机系统时区自动遵循夏令时）。`--as-of 2026-12-23T14:00:00+08:00`（支持 `Z` 后缀）将采集范围限定到该时刻，包含边界。
- `--sources codex,claude-code` 或 `--exclude cursor` 可限定本机范围；`--import ~/Downloads/chatgpt-export.zip` 可重复传入，`--scan-downloads` 自动扫描下载目录常见导出包；`--include-subagents` 可把后台子代理计入主报告，`--max-samples-per-month N` 与 `--max-digest-chars N` 控制摘要抽样规模。
- 「Claude 封号雷达」只统计所选聊天和本地错误记录里的疑似事件，72 小时内的重复线索归为一组；未用过 Claude 不会误判为 0 封号。知道全年实际总数时，可传 `--claude-bans 2` 或 `--claude-bans 0` 覆盖展示值。它不会查询账号状态。
- 采集器写出 `raw-metrics.json` 和 `prompt-digest.md`。助手根据[文案指南](skills/ai-wrapped/references/editorial-guide.md)编写 `editorial.json`，重新渲染时传入 `--editorial ~/AI-Wrapped/2026/editorial.json`。省略该参数会使用数据生成的默认文案，已有的编辑稿会保留。
- 在输出目录用系统浏览器（Safari / Chrome / Edge）打开 `index.html` 阅读，`wrapped-summary.md` 适合存档。发微信/朋友圈推荐点击倒数第二页的「下载卡片 / 分享」直接存图（微信等受限环境自动支持长按保存）。

## 两种读法

| 入口 | 操作 |
| --- | --- |
| 卡片故事 | 用触屏、鼠标拖动、触控板或滚轮上下或左右翻页，也可用方向键或空格。点第一问翻面，按 Esc 切至全景。 |
| 逐月全景 | 用顶部 01–12 月份栏或星轨直达任一月。亮色月份有本地记录。点击「重看开场」可重播。 |
| 新闻全文 | 在两则新闻的页首点「阅读全文」，点「返回本月大事」或按 Esc 回到原来的阅读位置。 |
| 报告语言 | 工具栏的地球按钮切换整份网页。默认中文。`?lang=en`、`?lang=zh` 优先于生成网页时选定的初始语言。 |
| 分享海报 | 在 `finale` 选择配色，换色同时影响背景与星光。 |
| 快捷入口 | `?skipIntro=1` 跳过开场，`?card=opening&side=B` / `?card=share-card&side=B` 查看背面，`?card=finale&theme=red` 查看晚霞红海报。 |

星轨每列按日期分段，亮度随消息量变化。夜景楼群统计 **22:00–次日 05:30 的双方消息**，每条归入它实际发生的当地月份。楼下引文只取 **00:00–05:30 的用户提问**。模型份额按带模型标记的消息计算。口头禅和常用词只统计用户提问。

## 自定义每月新闻

[2026 月报](skills/ai-wrapped/references/chronicle-2026.md)随技能离线提供，单独记录行业事件。切换语言时，界面、图表、新闻和统计说明一起变化。个人引文、项目与产品名保留原文。可在编辑稿里补写英文标题、手记、主题和寄语，见[双语编辑说明](skills/ai-wrapped/references/editorial-guide.md)。其他年份和历年合计默认保留月景与补录说明。编辑稿可以用 `months.MM.chronicle` 更换任意月份的新闻。字符串供两种语言共用，对象可指定双语和品牌，`false` 关闭当月新闻。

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

`highlight` 逐字匹配纯文本，匹配到的短语会有黄色笔触。自定义短讯会替换整月的内置报道、双条新闻和配图，避免沿用无关的日期、品牌、图像或正文。

## 导出 PNG

```bash
python3 skills/ai-wrapped/scripts/export_cards.py \
  --html ./my-ai-wrapped/index.html --preset card --cards cover,month-10,news-10,starship,crowns,finale \
  --out ./my-ai-wrapped/cards
python3 skills/ai-wrapped/scripts/export_cards.py \
  --html ./my-ai-wrapped/index.html --preset story --cards opening,finale \
  --side B --theme green --out ./my-ai-wrapped/stories
python3 skills/ai-wrapped/scripts/export_cards.py \
  --html ./my-ai-wrapped/index.html --preset card --cards months --lang en \
  --out ./my-ai-wrapped/cards
python3 skills/ai-wrapped/scripts/export_cards.py \
  --html ./my-ai-wrapped/index.html --cards news --edition full --lang en \
  --out ./my-ai-wrapped/cards
```

`card` 为 1080 × 1440，`story` 为 1080 × 1920，`poster` 为 1280 × 960。`--cards` 接受 `core`（默认精选）、`months`（12 个自然月）、`news`（活跃月之后的独立新闻）、`all`（全部已渲染页面）或逗号分隔的[卡片 ID](skills/ai-wrapped/references/spotify-design-spec.md)。例如 `month-10` 选择十月月卡，`news-10` 选择它后面的新闻。无记录的月份直接在月卡上展示全文。`--edition full` 优先导出当月全文，文件名带 `-full`。英文导出再加 `-en`，开场背面与不同海报配色也有独立后缀。也可在 HTML 路径后加 `?card=month-10&edition=full&lang=en`。有单张失败时命令返回非零状态，输出的 `failed` 会列出具体卡片。

## 图片来源与分享

一至五月的新闻采用完整横幅或实拍，六月以品牌标志和标题排版。五张图的来源与许可说明随 [NOTICE.txt](skills/ai-wrapped/assets/news/NOTICE.txt) 存放，也写入离线网页和相应 PNG 的版权元数据。平台转码时可能丢失元数据，公开使用时请另保留署名和许可说明。

| 月份 | 画面与来源 | 署名和使用范围 |
| --- | --- | --- |
| 一月 | [OpenClaw 深色横幅](https://github.com/openclaw/openclaw/blob/main/docs/assets/openclaw-banner-dark.png) | OpenClaw Foundation，项目采用 MIT 许可 |
| 二月 | [Codex CLI 终端截图](https://github.com/openai/codex/blob/main/.github/codex-cli-splash.png) | OpenAI，项目采用 Apache-2.0 许可。配图展示后续版本的产品界面 |
| 三月 | [Hermes Agent 像素横幅](https://github.com/NousResearch/hermes-agent/blob/main/assets/banner.png) | Nous Research，项目采用 MIT 许可，深色底为 `#141414` |
| 四月 | [NASA Artemis II Earthset on the Far Side (`art002e021219`)](https://images.nasa.gov/details/art002e021219) | NASA Public Domain（美国联邦政府公共领域免版权），2026 年 4 月 6 日猎户座月球背面实拍 |
| 五月 | [SpaceX Starship ignition during IFT-5](https://commons.wikimedia.org/wiki/File:SpaceX_Starship_ignition_during_IFT-5.jpg) | Steve Jurvetson，[CC BY 2.0](https://creativecommons.org/licenses/by/2.0/)。第 5 飞资料图经裁切缩放，正文讲述第 12 飞 |

八月动画的鲸鱼娘原设为**上善无形**，女仆鲸鱼娘二创为 **ZipZipPipe**（[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)，署名、非商业、相同方式共享）。四帧奔跑精灵来自非官方[蓝色大肥鱼档案馆](https://fisharchive.cc/)与 [EDMOK/fishrunning](https://github.com/EDMOK/fishrunning/blob/github-public/ASSET-LICENSE.md)。上游将代码与运行时图片的权限分开。当前精灵用于本地演示，公开分发前须单独确认图片授权。可用 `--no-mascot` 生成不含该素材的横推版。详见[角色署名](skills/ai-wrapped/assets/art/whale-NOTICE.txt)与[月报资料](skills/ai-wrapped/references/chronicle-2026.md)。

## 隐私与验证

采集与渲染脚本在本机离线执行（SQLite 以只读 `mode=ro` 打开，不修改原聊天数据库内容），不主动联网上传。常见 API Key、私钥、URL 内嵌密码、用户目录以及邮箱、手机号、身份证号、IPv4 等 PII 均默认自动脱敏（可用 `--no-redact-pii` 关闭 PII 脱敏）。注意：若使用云端 AI 助手阅读 `prompt-digest.md` 润色 `editorial.json`，脱敏后的提问摘录会进入该助手上下文；如希望零文本出本机，可直接省略 `--editorial` 仅用纯本地统计文案渲染。脱敏有覆盖范围，项目名、对话摘录、时间和署名仍可能识别个人，公开发布前请逐张检查海报。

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

动态测试会读取 WebGL 像素、检查七段影片在九处的播放和遮挡情况，并用滚轮、拖动、触摸和键盘验证两条新闻的次序、反向翻页、鲸鱼娘推屏和语言切换。布局测试用模拟的 60 Hz 和 120 Hz 时间戳检查动画时长。实际帧率取决于设备。

视觉设计参考网易云音乐年度听歌报告。得意黑子集 Wrapped Display 按 [SIL OFL 1.1](skills/ai-wrapped/assets/fonts/OFL.txt) 分发。多数品牌 SVG 来自 [Lobe Icons](skills/ai-wrapped/assets/logos/LICENSE)，Lucide 与 Feather 许可保存在图标文件中。应用图标、品牌标识与 SpaceX 影像的权利归各自权利人。相关说明见[视觉与导出规范](skills/ai-wrapped/references/spotify-design-spec.md)。

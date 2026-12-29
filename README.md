# AI Wrapped 8.7.0 · 我的年度 AI 报告

从第一句提问，到年度账单、24 小时并行协作对比与 16 款 3D 盲盒珍藏卡，AI Wrapped 把本地和网页导出的对话做成一本清爽耐看的年度报告。打开报告默认读中文，在顶部工具栏可一键切到英文。

## v8.7.0 这一版有什么（去 AI 味无框排版 × 原创视觉 × 极致减脂）

- **自适应 10–23 页极简节奏（常见 13–19 页），单文件大幅减重。** 彻底删去重复的独立封面、四季、星轨、星舰、皇冠、旧版三色海报与尾声页，删除 9 个重体积旧素材（~2.3 MB），并将 2026 年所有空白月折叠为一页「科技快进总览（`before-active`）」。有记录的活跃月采用「1 页个人月卡 + 底部新闻锚点条」，点「月报 ↗」可按需展开双语全文，不再强迫连滑两倍页数。
- **总览 × 人机字海硬刚（`numbers`）+ 搭档 × 模型主权色带（`apps`）。** 同屏展示年度四大核心指标、真实人类输出 vs AI 回复字数倍率、《三体》/A4 纸折算与过滤注入量；搭档页整合 4090 黑胶转盘、每日模型主权色带、清洗掉推理档位后缀的 Top 模型榜与 Claude 封号雷达。
- **五大原创深度数据章节与网易云 × 工作室风交互 Canvas 引擎：**
  - **阵营迁徙（`families`）**：按活跃周期自适应月/周/日堆叠图，量化你的模型主力迁移与换挡次数。
  - **年度账单（`spend`）**：结合 Codex / Antigravity / Claude Code / T3 缓存读写 Token，按离线公开 API 牌价折算成清爽无框大数字账单，附「约等于 X 个月 $200 顶配订阅」换算、模型细线占比与提问/账单反差提示。
  - **多 AI 并行协作（`orchestration`）**：融合 T3 `provider_turns` 与 `subagents`，用一眼看懂的「人类一天 24h vs AI 巅峰日」双条光带直观呈现超人类单日工时，下方列出 Top 3 跨模型协作搭档与 3 项开放式大数字汇总。
  - **全年星光声纹（`heatmap`）× 夜间静默睡眠带（`clock`）× 最长深聊焦点与每日柱状图（`mixtape`）**：滑动星光声波谱查看任意一天脉冲，一眼直读最长单聊耗时、每日追问分布与 #02–#05 比例对比。
- **16 款 2026 主题盲盒珍藏卡直接压轴收官。** 彻底移除 MBTI 四字人格与冗余收尾页，活跃月看完直抵末页 `share-card` —— **16 款 2026 主题盲盒珍藏卡 × 4090 Blender 3D 雕塑卡背与物理撕包**，支持 3D 翻面、离线 `1080×1440` 正/背面高清 PNG 下载与 Safari 兼容剪贴板分享；「ChatGPT 苍蝇拍 · 拍飞 403」解压小游戏改为底栏按需弹窗（`#swat-modal`）。

**采集和渲染只用 Python 标准库。** 字体、图标、插图、4 段精简 4090 视频（总计仅 ~543 KB）、文案和脚本全部离线内嵌进单个 `index.html`。渲染时传入 `--no-video` 可省略视频，`--no-mascot` 可在抽卡池避开同人鲸鱼娘卡，`--no-game` 可关闭解压小游戏弹窗，`--card <id>` 可预览指定盲盒卡面，`--lang en` 可设为英文初始语言，`--brand off` 可隐藏工作室署名，`--brand-qr <图片>` 可替换为自定义二维码。系统开启减少动态效果或进入单卡导出时，所有 Canvas 引擎与数字滚轮自动绘制静态终帧。PNG 导出需要本机 Chrome、Chromium 或 Edge。

## 安装 Skill

支持 **Skills CLI 一键安装**、**Claude Code 插件市场**或仓库本地脚本安装。脚本安装会自动覆盖目标位置已有的同名 Skill；只想在某个独立项目中使用时，传 `--project /path/to/your-project` 或 `-Project C:\path\to\your-project`（不可指向本仓库自身目录）。

```bash
# 推荐：通用 Skills CLI（自动识别 30+ AI 客户端）
npx skills add yushu-ing/ai-wrapped
```

```text
# Claude Code 官方插件市场（2.1.275+ 一步安装）
/plugin install ai-wrapped --marketplace yushu-ing/ai-wrapped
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
- `--tz Asia/Shanghai` 可指定统计时区（不传时按每条记录发生时的本机系统时区自动遵循夏令时；Windows 若未安装 `tzdata` 包，显式指定欧美夏令时地区会回退到固定标准时差，如需精算夏令时可执行 `pip install tzdata` 或不传 `--tz` 沿用本机时区）。`--as-of 2026-12-23T14:00:00+08:00`（支持 `Z` 后缀）将采集范围限定到该时刻，包含边界。
- `--sources codex,claude-code` 或 `--exclude cursor` 可限定本机范围；`--import ~/Downloads/chatgpt-export.zip` 可重复传入，`--scan-downloads` 自动扫描下载目录常见导出包；`--include-subagents` 可把后台子代理计入主报告，`--max-samples-per-month N` 与 `--max-digest-chars N` 控制摘要抽样规模。
- 「Claude 封号雷达」只统计所选聊天和本地错误记录里的疑似事件，72 小时内的重复线索归为一组；未用过 Claude 不会误判为 0 封号。知道全年实际总数时，可传 `--claude-bans 2` 或 `--claude-bans 0` 覆盖展示值。它不会查询账号状态。
- 采集器写出 `raw-metrics.json` 和 `prompt-digest.md`。助手根据[文案指南](skills/ai-wrapped/references/editorial-guide.md)编写 `editorial.json`，重新渲染时传入 `--editorial ~/AI-Wrapped/2026/editorial.json`。省略该参数会使用数据生成的默认文案，已有的编辑稿会保留。
- 在输出目录用系统浏览器（Safari / Chrome / Edge）打开 `index.html` 阅读，`wrapped-summary.md` 适合存档。发微信/朋友圈推荐点击最后一页珍藏卡的「下载卡片 / 分享」直接存图（微信等受限环境自动支持长按保存）。

## 两种读法

| 入口 | 操作 |
| --- | --- |
| 卡片故事 | 用触屏、鼠标拖动、触控板或滚轮上下或左右翻页，也可用方向键或空格。点第一问翻面，按 Esc 切至全景。 |
| 逐月全景 | 用顶部活跃月份栏直达任一活跃月；点击「重播」可重看开场。 |
| 新闻全文 | 在活跃月卡底部新闻条点「月报 ↗」就地展开完整双语新闻，点「← 返回个人月卡」或按 Esc 回到个人月卡。 |
| 报告语言 | 工具栏的地球按钮切换整份网页。默认中文。`?lang=en`、`?lang=zh` 优先于生成网页时选定的初始语言。 |
| 互动图表与彩蛋 | 悬停/点击星光声纹、阵营图例聚焦、跨模协奏路由与最长深聊每日柱状图查看详情；珍藏卡底栏可一键翻看 3D 卡背、下载原图或打开 20 秒解压小游戏。 |
| 快捷入口 | `?skipIntro=1` 跳过开场，`?card=opening&side=B` / `?card=share-card&side=B` 查看背面，`?card=month-12&edition=full` 导出完整月报。 |

夜景楼群统计 **22:00–次日 05:30 的双方消息**，24 小时曲线自动阴影标出**夜间静默睡眠带**，楼下引文只取 **00:00–05:30 的用户提问**。模型份额按带模型标记的消息计算并自动清洗推理档位后缀。口头禅和常用词只统计用户提问。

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
  --html ./my-ai-wrapped/index.html --preset card --cards core \
  --out ./my-ai-wrapped/cards
python3 skills/ai-wrapped/scripts/export_cards.py \
  --html ./my-ai-wrapped/index.html --preset story --cards opening,share-card \
  --side B --out ./my-ai-wrapped/stories
python3 skills/ai-wrapped/scripts/export_cards.py \
  --html ./my-ai-wrapped/index.html --preset card --cards months --lang en \
  --out ./my-ai-wrapped/cards
python3 skills/ai-wrapped/scripts/export_cards.py \
  --html ./my-ai-wrapped/index.html --cards month-12 --edition full --lang en \
  --out ./my-ai-wrapped/cards
```

`card` 为 1080 × 1440，`story` 为 1080 × 1920，`poster` 为 1280 × 960。`--cards` 接受 `core`（默认精选核心卡）、`months`（所有活跃自然月）、`all`（全部已渲染页面）或逗号分隔的[卡片 ID](skills/ai-wrapped/references/spotify-design-spec.md)（如 `numbers,spend,orchestration,heatmap,share-card`）。`--edition full` 导出活跃月对应的完整双语新闻全文，文件名带 `-full`。英文导出再加 `-en`，开场与珍藏卡背面附加 `-back`。也可在 HTML 路径后加 `?card=month-12&edition=full&lang=en`。有单张失败时命令返回非零状态，输出的 `failed` 会列出具体卡片。

## 图片来源与分享

一至五月的新闻采用完整横幅或实拍，六月以品牌标志和标题排版。五张图的来源与许可说明随 [NOTICE.txt](skills/ai-wrapped/assets/news/NOTICE.txt) 存放，也写入离线网页和相应 PNG 的版权元数据。平台转码时可能丢失元数据，公开使用时请另保留署名和许可说明。

| 月份 | 画面与来源 | 署名和使用范围 |
| --- | --- | --- |
| 一月 | [OpenClaw 深色横幅](https://github.com/openclaw/openclaw/blob/main/docs/assets/openclaw-banner-dark.png) | OpenClaw Foundation，项目采用 MIT 许可 |
| 二月 | [Codex CLI 终端截图](https://github.com/openai/codex/blob/main/.github/codex-cli-splash.png) | OpenAI，项目采用 Apache-2.0 许可。配图展示后续版本的产品界面 |
| 三月 | [Hermes Agent 像素横幅](https://github.com/NousResearch/hermes-agent/blob/main/assets/banner.png) | Nous Research，项目采用 MIT 许可，深色底为 `#141414` |
| 四月 | [NASA Artemis II Earthset on the Far Side (`art002e021219`)](https://images.nasa.gov/details/art002e021219) | NASA Public Domain（美国联邦政府公共领域免版权），2026 年 4 月 6 日猎户座月球背面实拍 |
| 五月 | [SpaceX Starship ignition during IFT-5](https://commons.wikimedia.org/wiki/File:SpaceX_Starship_ignition_during_IFT-5.jpg) | Steve Jurvetson，[CC BY 2.0](https://creativecommons.org/licenses/by/2.0/)。第 5 飞资料图经裁切缩放，正文讲述第 12 飞 |

珍藏卡 `10-blue-whale-girl`（蓝鲸娘）使用的同人角色原设为**上善无形**，女仆鲸鱼娘二创为 **ZipZipPipe**（[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)，署名、非商业、相同方式共享），来源为非官方[蓝色大肥鱼档案馆](https://fisharchive.cc/)与 [EDMOK/fishrunning](https://github.com/EDMOK/fishrunning/blob/github-public/ASSET-LICENSE.md)。上游将代码与运行时图片的权限分开，公开分发前须单独确认图片授权；渲染时传入 `--no-mascot` 可在自动盲盒抽卡池中排除该珍藏卡。其余第三方珍藏卡图（如 `09-naiwa-wanderer`、`12-starship-f16`）的出处与声明详见[珍藏卡署名说明](skills/ai-wrapped/assets/cards/NOTICE.txt)、[角色署名](skills/ai-wrapped/assets/art/whale-NOTICE.txt)与[月报资料](skills/ai-wrapped/references/chronicle-2026.md)。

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

动态测试会读取真实 WebGL 像素、检查 4 段 4090 视频的播放与遮挡情况，并用滚轮、拖动、触摸和键盘验证双语新闻展开/返回、反向翻页、全交互图表（阵营图例、声纹、最长深聊柱图、3D 卡背）与语言切换。布局测试用模拟的 60 Hz 和 120 Hz 时间戳检查动画时长。实际帧率取决于设备。

视觉设计参考网易云音乐年度听歌报告。内嵌的 8 套开源字体子集均按 [SIL OFL 1.1](skills/ai-wrapped/assets/fonts/OFL.txt) 分发（上游清单见 [FONTS-NOTICE.txt](skills/ai-wrapped/assets/fonts/FONTS-NOTICE.txt)）。多数品牌 SVG 来自 [Lobe Icons](skills/ai-wrapped/assets/logos/LICENSE)（MIT）与 Simple Icons（CC0），Lucide 与 Feather 许可保存在图标文件中。应用图标、品牌标识与 SpaceX 影像的权利归各自权利人。相关说明见[视觉与导出规范](skills/ai-wrapped/references/spotify-design-spec.md)。

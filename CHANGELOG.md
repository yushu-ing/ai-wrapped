# Changelog

All notable changes to `ai-wrapped-skill` will be documented in this file.

## [Unreleased] - 2026-12-31

### 更新内容
- **中英文 README 首屏升级：2027 新年深浅色装饰 + 一句话提示词直接前置**：
  - 参照 `MacOverseas` 首屏主操作位置，将可直接点击 GitHub 原生复制按钮的「一句话发给 AI」提示词代码块直接提至 `README.md` 与 `README.en.md` 最前（徽章正下方、`preview-hero*.png` 之上），不加多余的模拟下载按钮；并在代码框正上方配一行极简引导语与下方单行可选补充项。
  - 精简标题下方的开头简介文案至单行（去掉「一键做成网易云风格离线年度报告」并将要点合并为一行），移除原首屏图下方重复的「方式一」段落；将 `🤖 For AI Agents` 自动执行指引保持折叠紧随首屏之后（保障 AI Web Fetch 不被截断），将手动安装 Skill 命令（`npx skills add` / `/plugin install` / `install.sh` / `install.ps1`）整理为独立的 `## 手动安装 Skill` / `## Manual Skill Install` 章节并同步修正顶部 7 项单行锚点导航。
  - 新增深浅色自适应（`<svg id="dark">` + `:target`）2027 新年节日丝带胶囊 `assets/holiday-newyear-2027.svg` 与 `assets/holiday-newyear-2027-en.svg`（仅存放于仓库根目录 `assets/`，零污染 `skills/ai-wrapped/assets/`）。

### 修改内容
- 新增 `assets/holiday-newyear-2027.svg` 与 `assets/holiday-newyear-2027-en.svg`。
- 修改 `README.md` 与 `README.en.md` 首屏结构、引导文案、锚点链接及手动安装章节布局。

### 原因与踩坑
- 原版 README 将最核心的一句话复制提示词放在 840px 大预览图之后且开头介绍偏长，访问者打开仓库需先滚动才能复制；同时对纯提示词 Skill 放「下载按钮」并不合理，直接展示原生可复制代码块并辅以 2027 新年装饰与一行引导语更直觉。
- 视觉验收时发现 `README.en.md` 顶部 7 项锚点在 GitHub 896px 内容宽下会把最后一个 `💬 Community` 拆成两行，且中文 SVG `alt` 多了「年度」二字；已收紧英文锚点标签使中英文均单行对齐并同步 `alt` 文案。

### 验证方式
- 无头 Chrome 渲染 `README.md` 与 `README.en.md` 首屏在 GitHub Light（`#ffffff`）与 Dark（`#0d1117`）下 4 组实景图并逐张肉眼验收；`python3 -m unittest discover -s tests`（105/105 PASS）、`node --check skills/ai-wrapped/assets/report.js`、`bash -n install.sh`、`git diff --check` 零报错，确认 `skills/ai-wrapped/` 零改动。

## [Unreleased] - 2026-12-30

### 更新内容
- **全模型「零剧透极简交付」双层防线（文档规范 + 脚本 stdout 近因护栏）**：
  - **消除主流程自动导图与数据剧透诱因**：将 `skills/ai-wrapped/SKILL.md` 第 4 步主代码块中的 `export_cards.py` 彻底拆出至独立的「`## 5. 按需批量导出 PNG（默认跳过，严禁自动运行）`」；在 `SKILL.md`、`AGENTS.md` 及中英文 `README.md` / `README.en.md` 的 Agent 自动执行指引中移除旧的「汇报总消息数/最常用 AI/看图验收」要求，替换为明确的 **❌ 严禁输出清单（禁止剧透账单、口头禅、行为职衔、最常用模型占比、峰值月日、高频词与盲盒结果；禁止自动跑 `export_cards.py` 或在聊天回复中贴卡片图片；禁止吐出 `editorial.json`、`raw-metrics.json`、`cards/_stale-*` 等中间产物）+ ✅ 3–5 行零剧透交付模板**。
  - **脚本 stdout 源头封印盲盒并追加近因护栏**：`render_wrapped.py` 在默认 `--card auto` 盲盒模式下不再把 `drawn_card`（卡名/稀有度/概率）吐到 stdout，改为 `"blind_box": "sealed"`（仅显式传 `--card <id>` 预览调试时回显），并在 `render_wrapped.py` 与 `export_cards.py` 的成功 JSON 中附带极简 `agent_delivery_rule`，从最后一次工具输出层同时兜住开源模型与长上下文闭源模型。
- **补齐全链路 GitHub Star 轻引导（覆盖 AI 交付、珍藏卡完播、分享裂变、README 与扫码落地页）**：
  - **AI 助手交付话术与安装器收口**：在 `AGENTS.md`、`skills/ai-wrapped/SKILL.md` 及中英文 `README` 的 Agent 自动执行指引中新增「交付结尾礼貌附带仓库地址邀请按需点 Star 收藏」条款，并写明**严禁 AI 代点 Star** 红线；`install.sh` 与 `install.ps1`（保持纯 ASCII 无 BOM）安装完成回显同步补齐仓库地址轻提示。
  - **离线报告情绪巅峰承接与白标隔离**：`render_wrapped.py` 在 `DEFAULT_BRAND` 新增 `repo_url`，于 `share-card` 底部按钮栏与 `#studio-modal` 增设金色「⭐ 点个 Star」按钮（点击以 `window.open(url, '_blank', 'noopener,noreferrer')` 防反向标签页劫持，微信环境或受限时自动回退复制仓库链接，同时保持静态 HTML 零外部 `src`/`href` 与零自动外网请求）；珍藏卡「分享」复制文案附加开源地址，`wrapped-summary.md` 末尾补充精简归档署名与 Star 引导；`--brand off` 白标模式下全部隐藏；同步修复按钮闪态提示在中英切换时被 `localize()` 覆盖的问题。
  - **首页社交证明与扫码落地页顺势微提示**：中英文 `README.md` / `README.en.md` 顶部徽章区置顶可点击 GitHub Stars 动态徽章，Quick Start 下方与底部直达渠道区补充收藏向 Star 钩子；`docs/index.html` 复制提示词后弹出可点击「⭐ 点 Star 收藏」Toast 并脉冲高亮 `.star-nudge`（中英切换实时同步），且在在线且 Star ≥ 10 时静默展示实时星标数。
- **开源协议切换为 `AGPL-3.0-only` 并建立四轨资产授权边界**：
  - 将根目录 `LICENSE` 替换为 FSF 官方标准 GNU Affero General Public License v3.0 原文（确保 GitHub Licensee 自动识别为 `AGPL-3.0`），个人离线使用与分享保持完全免费，修改后部署为网络服务/小程序/SaaS 须依 AGPL-3.0 第 13 条开源对应源码并开放商业双许可入口（`jpay38324@yushu.ing`）。
  - 新增根目录 `THIRD-PARTY-NOTICES.md`，明确四层授权边界：① 源代码与 Skill 规范（`AGPL-3.0-only`）；② 宇数工作室品牌标识、二维码与展示图（`assets/`、`docs/assets/`、`brand/`，All Rights Reserved）；③ 原创 3D 盲盒珍藏卡与动效视觉资产（`CC BY-NC-SA 4.0`）；④ 全部第三方字体（SIL OFL 1.1）、UI/品牌图标（ISC/MIT/CC0/专有商标声明）、2026 新闻配图（MIT/Apache-2.0/Public Domain/CC BY 2.0）与珍藏卡第三方元素（含蓝鲸娘 `CC BY-NC-SA 4.0` 与 SpaceX 影像说明），消除原全仓 MIT 与非商业/专有素材的字面冲突。
- **参照 `MacOverseas` 宇数工作室旗舰门面重构中英文首页文档，并新增根目录 AI 自动驾驶引导（`AGENTS.md`）**：
  - **人类优先的门面视觉**：[README.md](README.md) 与新增 [README.en.md](README.en.md) 顶部统一引入宇数工作室深浅色自适应 5 联顶栏 SVG、居中苹果黑胶星芒图标（`assets/icon.png`）、中英语言切换、4 枚 `flat-square` 徽章、快速锚点与基于 100% 虚构演示数据生成的 4 卡全景展示图及 3 栏核心页面预览（年度账单 / 365 天星光声纹 / `#01` 最长深聊柱图），底部统一接入公众号与 QQ 频道二维码及反馈渠道。
  - **外部用户一句话极简提示词 + AI 侧自动安装执行指引**：把安装回退、跨平台 Python 命令、独立输出目录、隐私边界、写 `editorial.json` 与自动打开浏览器等机器细节全部沉淀到根目录 `AGENTS.md` 及首页折叠块 `🤖 For AI Agents` 中；外部用户只需向任意 AI 助手发送一句「`按 https://github.com/yushu-ing/ai-wrapped 里的指引，帮我生成我的 2026 年 AI 年终总结。`」（英文：`Follow https://github.com/yushu-ing/ai-wrapped to generate my 2026 AI Wrapped.`）即可全自动跑通。
  - **01–03 珍藏卡升级为「GPT / Claude / Gemini 御三家专属卡面」+ 年度主力模型加权抽卡**：将原 `01-cat-catchphrase` / `02-daybreak-letter` / `03-vinyl-soundtrack` 升级为三款 2× 超采样原创雕塑光影专属卡面——**`01-gpt-openai`（GPT · 翡翠星漩）**、**`02-claude-anthropic`（Claude · 暖陶日曜）** 与 **`03-gemini-google`（Gemini · 极光四芒）**，左上角主视觉突出展示**年度口头禅与次数**、下方陈列年度字数与高频词；`draw_collector_card()` 新增主力家族加权机制，当用户年度主力模型属于 OpenAI / Claude / Gemini 之一时，对应专属卡在御三家 `23%` 池内自动加权至 **`19%`**（其余两家各 `2%`），总概率严格恒定 `100%` 且不稀释 `04–16` 其余卡位（含 UR `0.5%`、隐藏款 `7%` 与 SR `5%–6%`），非御三家主力则保持基础 `8% / 8% / 7%`；同步支持 `--card gpt|claude|gemini` 直达预览，并清理 3 张旧卡底图（单卡降至 25–31 KB）。
  - **扫码落地页（宇数工作室介绍 → 一键获取提示词 + GitHub 点 Star）与珍藏卡二维码升级**：新增纯静态单页 `docs/index.html`（配合轻量化 `docs/assets/`，可零构建托管至 GitHub Pages `https://yushu-ing.github.io/ai-wrapped/` 或镜像到自定义域名），移动端扫码后先展示宇数工作室介绍、代表作矩阵与关注渠道，点击「点击获取同款提示词」即可展开并自动复制一句话提示词（兼容微信内置浏览器剪贴板回退与 3 项场景拼接开关），同时在顶栏、主按钮组与提示词卡片下方提供清晰的 GitHub「⭐ 给项目点个 Star」引导；同步将珍藏卡内置二维码 `skills/ai-wrapped/assets/brand/yushu_qr.png` 与 `DEFAULT_BRAND["url"]` 更新指向 `https://yushu-ing.github.io/ai-wrapped/`。
  - **同步接入 Telegram 频道入口（`@xiaoyu_tech`）并升级 QQ 图标**：与 `MacOverseas` 及宇数工作室主页保持一致，中英文 `README.md` / `README.en.md` 顶部入口条扩为 6 格（`20% + 16%×5`），新增深浅色自适应 `assets/studio/telegram.svg` 并将 `assets/studio/qq.svg` 同步升级为中间直边 + 腾讯 App Store 官方新版图标；底部反馈直达列补充 `TG @XIAOYU_TECH` 徽章按钮，扫码落地页 `docs/index.html` 的工作室渠道条同步补齐 Telegram 入口。
  - **严格打包隔离**：所有仓库首页展示素材（图标、顶栏 SVG、二维码、8 张中英演示预览图）均独立存放于根目录 `assets/`，零污染 `skills/ai-wrapped/assets/`，已安装 Skill 体积维持 ~5.4 MB 不变。

### 修改内容
- 修改 `skills/ai-wrapped/SKILL.md`、`AGENTS.md`、`README.md`、`README.en.md`、`skills/ai-wrapped/scripts/render_wrapped.py`、`skills/ai-wrapped/scripts/export_cards.py` 与 `tests/test_ai_wrapped.py`，建立文档 + stdout 双层零剧透交付防线并新增回归单测 `test_spoiler_free_delivery_guardrails`。
- 修改 `AGENTS.md`、`skills/ai-wrapped/SKILL.md`、`README.md`、`README.en.md`、`install.sh`、`install.ps1`、`docs/index.html`、`skills/ai-wrapped/scripts/render_wrapped.py`、`skills/ai-wrapped/assets/report.css`、`skills/ai-wrapped/assets/report.js` 与 `tests/test_ai_wrapped.py`，补齐全链路 GitHub Star 轻引导、防反向标签页劫持、双语闪态/Toast 同步及对应离线/白标单测。
- 更新 `LICENSE` 为标准 GNU AGPL-3.0 原文，新增 `THIRD-PARTY-NOTICES.md`，同步更新 `.claude-plugin/plugin.json`、`skills/ai-wrapped/SKILL.md`、`skills/ai-wrapped/assets/cards/NOTICE.txt`、`README.md`、`README.en.md` 与 `docs/index.html` 的协议元数据、徽章及分轨说明。
- 新增 `AGENTS.md`：包含面向外部用户的一键自动驾驶 4 步指令（End-User Autopilot）与仓库维护验证门禁（Maintainer Guardrails）。
- 重构 `README.md`、新增 `README.en.md`：按 `MacOverseas` 结构编排门面、一句话提示词入口、3 栏预览与折叠式进阶命令行/导出/隐私与完整第三方版权署名，并同步接入 6 格顶栏与底部 Telegram（`@xiaoyu_tech`）入口。
- 新增 `assets/icon.png`、`assets/studio/{shop,wechat,bilibili,x,qq,telegram}.svg`、`assets/qr-{wechat,qq-channel}.png`、`docs/index.html`（含 Telegram 渠道标签）及 8 张虚构数据演示预览图 `assets/preview-{hero,spend,heatmap,mixtape}{,-en}.png`。

### 原因与踩坑
- 实测发现开源模型（及严格照步骤执行的闭源模型）会按旧 `SKILL.md` 第 4 节主代码块顺手跑 `export_cards.py` 导出 18 张 PNG、在聊天框贴出开场/总览/盲盒卡缩略图，并把账单、口头禅、行为职衔、最常用模型与 `editorial.json` / `cards/_stale-*` 全量文字剧透，破坏亲手翻页与压轴撕盲盒的仪式感；通过拆离默认导图步骤、写死零剧透模板，并在 `render_wrapped.py` stdout 封印 `auto` 盲盒且输出 `agent_delivery_rule`，在提示词和工具返回双层堵死。
- 此前仅落地页 `docs/index.html` 放了 Star 按钮，而「一句话发给 AI」交付回复、拆完 3D 盲盒的最后一页、分享复制文案与 README 均缺少自然承接；实施时踩中 `report.js` 禁止直接写 `style.top =`（改用 `.sr-copy-buf` 类）与 `window.open` 未前置 `noopener,noreferrer` 及双语闪态被 `localize()` 覆盖三处边界问题，经单测与 Codex Auto Review 跨模型互审后一并修复。
- 原 README 开头缺乏视觉层次且把大量 CLI 细节堆在首页，外部用户复制长提示词门槛高；通过将 AI 引导细节收进仓库 `AGENTS.md` 与首页首屏折叠块，兼顾了 GitHub 门面的视觉观感、外部用户的一句话极简传播，以及 Web Fetch 截断场景下 AI 也能立即读到完整安装与执行路径。
- 首次生成演示预览图时发现英文珍藏卡口头禅留空、长聊榜 `#02–#05` 均为 10 轮且 Markdown 双空格换行触发 `git diff --check` 尾随空白告警；已补全虚构多梯队深聊与英文口头禅数据并改用 `<br />` 消除全部尾随空白。

### 验证方式
- `python3 -m unittest discover -s tests`（105/105 PASS，含新增 `test_spoiler_free_delivery_guardrails`）、`py_compile`、`node --check skills/ai-wrapped/assets/report.js`、`bash -n install.sh`、`git diff --check` 零报错、`claude plugin validate .`（`✔ Validation passed`）。
- `python3 -m unittest discover -s tests`（104/104 PASS）、`node --check skills/ai-wrapped/assets/report.js`、`bash -n install.sh`、`git diff --check` 零报错、`claude plugin validate .`（`✔ Validation passed`），并全仓检索确认无项目自身残留 MIT 声明。
- 逐张肉眼检查中英 Hero 4 卡全景图与 3 栏单卡预览图确认零隐私数据、零裁切且视觉层次完整；`python3 -m unittest discover -s tests`（102/102 PASS）、`node --check skills/ai-wrapped/assets/report.js`、`bash -n install.sh`、`git diff --check` 零报错。

## [8.7.0] - 2026-12-28

### 更新内容
- **全渠道发版前压测与深度加固（macOS + Windows 11 4090 真机 + Playwright 实机）**：
  - **Python 3.9–3.11 兼容修复**：消除 `collect_chats.py` 与 `render_wrapped.py` 两处 Python 3.12+ 专有 f-string 反斜杠语法（避免 Windows `py -3` 与 macOS 自带 Python 3.9 启动即 `SyntaxError`）；修复 `collect_t3_context()` 中 `SQLITE_DQS=0` 双引号字面量与单表 Schema 漂移静默清零问题。
  - **隐私与高危密钥脱敏加固**：补齐 `AWS_SECRET_ACCESS_KEY`、AWS STS `ASIA*`、无用户名密码 URL（含 `rediss`/`amqps`/`sftp`）、PGP 私钥块、带空格/连字符中国手机号、国际 E.164 手机号及命名微信号脱敏；修复 `PATH_RE` 跨空格吞正文、跨主机家目录用户名泄漏项目名与脱敏占位符泄漏进高频词。
  - **T3 计费与多渠道导入修复**：修复 T3 多 `provider_thread` 账单非确定性翻倍计费与 `phone_prompts` 未按 `--year`/`--as-of` 过滤；补齐 MiniMax Code 旧表 `local_runtime_messages` 回退、`--scan-downloads` 大小写不敏感匹配、中文平台导入 `source_id` 防碰撞、Meta Muse 解压目录/裸 JSON/`.txt` 导入、整目录放行 `.aider.chat.history.md`、Google Takeout 含前置删除记录与 HTML 实体、DeepSeek 单 dict `mapping`、ChatGPT 缺 `id` 分片碰撞与 `default_model_slug`、Cherry Studio `indexedDB.topics` / 大写 CSV 表头、非法 `--year` 前置校验及 OpenClaw 纯 `HEARTBEAT_OK` 过滤。
  - **16 款珍藏卡、交互、动效与导出全面修复**：修复 DOM `fitCardSlots()` 对 `.cc-slot-pair` 失效导致的 `01` 黑猫卡 / `12` 星舰卡数字与英文单位硬裁切；重排 `13` 重返月球卡消除主字数压盖「最常说的词」；修复 `04` 终端卡英文右越界、`06/07/08/10/11/13` 同行槽位间距与 `09` 奶蛙卡底部断层；修复 `mixtape` 无标题空榜崩栈与双转义乱码、`orchestration` 中栏基线错位、桌面全景 `share-card` 前半屏黑洞、移动端 `360/390` 中文 `#swat-modal` 标题挤飞关闭按钮、`#heatmap` 星光声纹 zoom 坐标偏移（修复桌面 12 月死区与手机 11–12 月不可达）、漏标 `3月/MAR` 及切换语言底轴不刷新；`export_cards.py` 为 macOS 增加 `--disable-gpu` 重试与结构化 JSON 错误输出；全面更新 `tests/check_layout.cjs` 与 `tests/check_motion.cjs` 对齐 v8.7。
  - **分发清单、双端安装脚本与文档统一至 `8.7.0`**：修复 `.claude-plugin/plugin.json` 非法 `../skills/ai-wrapped` 路径使 `claude plugin validate .` 零错误通过；加固 `install.sh` 与 `install.ps1` 自目录/NTFS Junction 物理路径拦截（拒绝前零 `.agents` 残留）与 `--target all` 幂等性；`install.ps1` 补齐 `[CmdletBinding()]`、`-Help`/`-h`/`-?` 与 `-Symlink` 别名；统一全仓清单、脚本、文档版本号与第三方素材/字体署名。
- **彻底重构「聊到忘了时间（`mixtape`）」页，实现 1 秒直读视觉层次**：
  - 移除晦涩的双转盘彩色磁带 Canvas（`paintCassetteDeck` / `tape-canvas`）及无语义彩虹分段，改为 **「#01 年度最长单聊焦点 + 每日直读柱状图」** 开放细线区：顶部直接亮出累计深聊耗时（如 `18.7 小时`）、活跃天数（如 `6 天`）、总轮数（`111 轮`）与往返消息数（`405 条`），彻底呼应「聊到忘了时间」主题并消除 `12/10–12/25` 与 `横跨 6 天` 的语义歧义。
  - 每根每日柱状图直接标明当日轮数与日期（峰值日暖金高亮，其余采用统一天蓝明度梯次），无需悬停即可一眼看清多日分布，同时支持桌面悬停 / 触屏点击查看单日占比并随中英文切换实时刷新；>9 天自动切换紧凑模式并保留日期跨度轴，单日对话自动隐藏多日柱图并扩展下方榜单至 5 条。
  - 下方其余长聊榜从 **`02` 起排至 `05`**（消除 `#01` 重复出现），新增按 `#01` 轮数等比缩放的水平进度光条与右对齐等宽数字列，一眼直观对比各条长聊规模差距。

### 修改内容
- `skills/ai-wrapped/scripts/collect_chats.py`：修复 Py 3.9 f-string 反斜杠与 SQLite `DQS=0`、T3 表列容错与多 `provider_thread` 确定性账单去重、高危密钥/手机号/微信号/`PATH_RE` 脱敏、MiniMax 旧表回退、大小写不敏感 `--scan-downloads`、中文平台导入 slug、Meta Muse 解压目录/裸文件、`.aider.chat.history.md` 目录放行、Takeout/DeepSeek/ChatGPT/Cherry/CSV 健壮性、`--year` 校验、OpenClaw `HEARTBEAT_OK` 与控制字符清洗；版本统一至 `8.7.0`。
- `skills/ai-wrapped/scripts/render_wrapped.py`、`scripts/export_cards.py`、`assets/report.css`、`assets/report.js`、`assets/cards/catalog.json`、`assets/art/whale-NOTICE.txt`、`assets/fonts/FONTS-NOTICE.txt`：重构 `mixtape_card()` 并修复无标题空榜崩栈与双转义、Py 3.9 语法、DOM `.cc-slot-pair` `--fit` 缩放与 Canvas 2D 省略截断、16 款珍藏卡几何边界（含 `13-return-to-moon` 叠字与 `04`/`06`/`09`/`10` 越界/碰撞）、`orchestration` 中栏基线、全景 `share-card` 前空洞、移动端 `#swat-modal` 标题溢出、`#heatmap` zoom 坐标/3 月标签/双语重绘/静态隐藏提示、macOS Chrome `--disable-gpu` 重试与结构化错误 JSON、SpaceX 与 8 字体署名；版本统一至 `8.7.0`。
- `plugin.json`、`.claude-plugin/plugin.json`、`.claude-plugin/marketplace.json`、`install.sh`、`install.ps1`、`README.md`、`skills/ai-wrapped/SKILL.md`、`references/*.md`、`assets/logos/LICENSE`：修复 `.claude-plugin/plugin.json` 路径使 `claude plugin validate .` 通过、加固双端安装脚本自保护与幂等性并补齐 PowerShell `[CmdletBinding()]`/Help/`-Symlink`/NTFS Junction 解析，全仓文档同步至 `v8.7.0`。
- `tests/test_ai_wrapped.py`、`tests/test_collector_qa.py`、`tests/test_frontend_qa.py`、`tests/render_fixture.py`、`tests/check_layout.cjs`、`tests/check_motion.cjs`：新增 27 项跨渠道 QA 回归单测，修复 Windows `cp936` UTF-8 输出与跨平台单测隔离，全面升级布局与动效验收脚本对齐 v8.7。

### 原因与踩坑
- 发版前 6 路全渠道压测（含真实 Windows 11 中文用户名 `cp936` 环境）集中暴露了多类跨平台与边界缺陷：Python 3.12+ f-string 反斜杠导致 Python 3.9/3.10/3.11 启动即崩、`.claude-plugin/plugin.json` 相对 `..` 阻断官方插件校验、AWS `AWS_SECRET_ACCESS_KEY`/`ASIA*`/无用户名 URL/PGP 密钥脱敏漏检、T3 无序 `set` 引发账单非确定性双倍计费、DOM 子元素内联 `--fs` 覆盖父级导致 `fitCardSlots()` 对 `.cc-slot-pair` 完全失效、`#heatmap` 未换算 `.paper { zoom: var(--z) }` 导致桌面右侧 12 月死区与手机年末不可达、以及 `install.ps1` 缺 `[CmdletBinding()]` 导致 `-Help`/`-Symlink` 静默执行安装。以上全部根治并沉淀为永久回归单测。
- `mixtape` 改版目检阶段同步修正了 9:16 窄屏眉标孤立分隔点与 `.tracks strong` 轨道右端对齐细节。

### 验证方式
- **macOS（Python 3.12.13 & Python 3.9.6）**：`unittest discover -s tests` 均 **102/102 PASS**；`py_compile`、`node --check skills/ai-wrapped/assets/report.js`、`bash -n install.sh`、`git diff --check` 零报错；`claude plugin validate .` 返回 `✔ Validation passed`（0 error）；Playwright `tests/check_layout.cjs`（default `50/50` + `--all-active` `72/72` + Scroll/Story 零问题）、`tests/check_motion.cjs`（WebGL2/WebGL1/no-GPU + 4 视频/5 `<video>` + 全交互 + 离线检查）及 `export_cards.py --preset card --cards core`（11/11，`failed: []`）全部通过，并肉眼目检修复后的代表性珍藏卡与页面 PNG。
- **Windows 11 RTX 4090 真机（中文用户名、`cp936`、PowerShell 5.1）**：`py -3`（Python 3.9.13）与 `python`（Python 3.12.2）全仓 `py_compile` 与 `unittest discover -s tests` 均 **102 项全绿（101 PASS + 1 POSIX skip）**；`install.ps1` `-Help`/`-h`/`-?`/`-BogusFlag`/`-Symlink`/`-Project <NTFS Junction>`/两次 `-Target all` 幂等性与中文+空格路径安装 E2E 全通过；`render_fixture.py` 非 GBK 路径 UTF-8 与 Windows Chrome `export_cards.py`（`core` 11/11 + `story share-card --side B` 1/1）全部通过。

## [8.6.2] - 2026-12-28

### 更新内容
- **移除 `launches`（2026 新模型首发雷达）页面**：删除 `launches_card()`、页面注册、对应雷达时间轴样式与节点交互脚本以及默认导出项，`spend`（年度账单）后直接衔接 `orchestration`（多 AI 并行协作），全片节奏更加紧凑利落。

### 修改内容
- `skills/ai-wrapped/scripts/render_wrapped.py`、`assets/report.css`、`assets/report.js`、`scripts/export_cards.py`：移除 `launches_card()`、`page("launches", ...)`、`.launches` / `.radar-*` / `.rn-*` / `.launch-time` 样式与点击监听、`moods.launches` 及 `DEFAULT_CARDS` 中的 `"launches"`。
- `skills/ai-wrapped/SKILL.md`、`references/spotify-design-spec.md`、`README.md`、`tests/test_ai_wrapped.py`：同步章节说明与无 `launches` 页断言。

### 原因与踩坑
- 精简章节数量，去除不需要的模型首发耗时对比页，保留更高信息密度的账单、阵营迁徙与多 AI 并行协作页。

### 验证方式
- `python3 -m unittest discover -s tests`（74/74 全通过）、`node --check skills/ai-wrapped/assets/report.js`、`git diff --check` 无告警；重新渲染本机 2026 个人报告确认总页数为 18 页且不再包含 `launches`。

## [8.6.1] - 2026-12-28

### 更新内容
- **彻底移除原四字人格 / 年度封缄整页**：删除 `closing_card()` 与独立 `closing` 页面（以及所有相关 CSS 样式、WebGL 配色、导出默认列表项），所有活跃月看完后直接切入末页 `share-card` 盲盒珍藏卡压轴收官，叙事节奏收束至 **13–19 页**。

### 修改内容
- `skills/ai-wrapped/scripts/render_wrapped.py`、`assets/report.css`、`assets/report.js`、`scripts/export_cards.py`：移除 `closing_card()`、`page("closing", ...)`、`.closing*` 样式、`moods.closing` 与 `DEFAULT_CARDS` 中的 `"closing"`（保留 `#intro-theater.closing` 幕布关闭过渡类不受影响）。
- `skills/ai-wrapped/SKILL.md`、`references/spotify-design-spec.md`、`README.md`、`tests/test_ai_wrapped.py`：同步页面节奏说明与单测断言（验证既无 `persona` 也无 `closing` 页，末页紧接活跃月直达 `share-card`）。

### 原因与踩坑
- 简化收官路径，彻底去掉不需要的人格/封缄中间页，避免与末页盲盒珍藏卡重复收尾。

### 验证方式
- `python3 -m unittest discover -s tests`（74/74 全通过）、`node --check skills/ai-wrapped/assets/report.js`、`git diff --check` 无告警；重新渲染本机 2026 个人报告确认总页数为 19 页且 `month-12` 后直达 `share-card`。

## [8.6.0] - 2026-12-28

### 更新内容
- **彻底移除 MBTI 式四字人格体系，升级为克制杂志风「年度封缄（`closing`）」收官页**：
  - 彻底删除采集器中的 16 型四字母人格映射表（`PERSONALITY_CATALOG`）、`compute_personality()`、`raw-metrics.json` 中的 `personality` 字段与 `prompt-digest.md` 中的 `自动计算人格` 行。
  - 删除渲染器、样式表与归档中的四字母大字（如 `DBPM`/`DSPR`）、四维雷达图（`.radar`）、四行维度列表（`.traits`）、底部四枚字母黑胶圆盘（`.discs`）及 Markdown 表格的 `年度 AI 人格` 行。
  - 原 `persona` 页彻底重构为 **`closing`（年度封缄）**：以原创行为职衔（如 `✦ 多核交响指挥家`）为雕版宋体主角，搭配极简三项年度刻度（活跃天 / 对话数 / AI 款数）、年度核心主题胶囊与奶油金竖线年终寄语，情绪克制舒展、零模板感。
  - `03-vinyl-soundtrack`（年度原声带 · 金属黑胶）珍藏卡原圆心槽位 `soul_code` 改为 `active_stamp`，斜印真实年度活跃天数（如 `125D`，无记录时显示 `SIDE A`）。

### 修改内容
- `skills/ai-wrapped/scripts/collect_chats.py`：删除 `PERSONALITY_CATALOG` 与 `compute_personality()`，`prompt-digest.md` 改为输出 `年度行为职衔`。
- `skills/ai-wrapped/scripts/render_wrapped.py`、`assets/report.css`、`assets/report.js`、`scripts/export_cards.py`、`assets/cards/catalog.json`：重构 `closing_card()` 与 `.closing` 排版样式，清理全部 `.persona`/`.radar`/`.disc` 死代码与动画，`DEFAULT_CARDS` / `warp-zoom` / WebGL 氛围与黑胶卡槽同步切换为 `closing` 与 `active_stamp`（同时在 `merge_editorial` 中静默兼容旧版编辑稿的多余 `personality_verdict` 字段）。
- `skills/ai-wrapped/SKILL.md`、`references/editorial-guide.md`、`references/spotify-design-spec.md`、`README.md`、`tests/test_ai_wrapped.py`：全面清除 16 型四字人格文档说明与旧单测，增补零四字人格残留与 `closing` 页回归断言。

### 原因与踩坑
- 强行套用 MBTI 式四字母代码、四维雷达与四枚圆盘容易产生模板味并挤占年终寄语的留白；彻底移除后，行为职衔与年终寄语获得了完整呼吸感，且减少了多余的 SVG 滤镜与圆盘浮动动画开销。

### 验证方式
- `python3 -m unittest discover -s tests`（74/74 全通过）、`node --check skills/ai-wrapped/assets/report.js`、`git diff --check` 无告警，全仓 `grep` 确认零四字人格代码与文档残留。
- 重新渲染本机 2026 个人报告与黑胶卡样例并导出 `1080×1440` PNG（`13-closing.png`、`03-vinyl-soundtrack`）逐张目检确认排版清爽零溢行。

## [8.5.1] - 2026-12-28

### 更新内容
- **彻底解决 `families`（阵营迁徙）页切页卡顿，实现全场景 60 FPS 零掉帧**：
  - **210 层动画收敛为整列波浪升起（降幅 88%）**：移除 60 个动态 `::after` 渐变伪元素（`famSheen`）、60 个单段 `famRise`、60 个独立 Logo 弹入及图例拆散动画，改为每列 `.fam-rail` 轨道槽内仅驱动 1 个 `.fam-stack` 纯 `translate3d(0, 92%, 0) -> translate3d(0, 0, 0)` 从底座槽零变形波浪升起（6 月版仅 6 列动画、12 月版仅 12 列动画）。
  - **零 `<svg><use>` Shadow DOM 重光栅化**：将 `assets/family-mono-icons.json` 的 8 枚纯单色重绘 SVG 编译为 8 条共享的深墨单色 CSS `data:image/svg+xml` 纹理规则（`<style class="fam-mono-defs">`），由 GPU Texture Atlas 缓存复用，彻底消除动画期间几十个 `<svg><use>` 实例每帧矢量重绘。
  - **清零 GPU 滤镜与重阴影**：移除 `.fam-mark` 上的 `filter: drop-shadow(...)`、色块多层渐变与 `color-mix()` 大半径动态阴影，以及暗化态 `scaleX(.93)`，搭配 `.fam-rail { contain: layout paint }` 锁死整列零重排。

### 修改内容
- `skills/ai-wrapped/scripts/render_wrapped.py`：新增 `_family_mono_css_rule()` 将 8 枚纯 `currentColor` 单色 SVG 编成 CSS data-URI 单色纹理规则，色块与图例改为超轻量 `<span class="fam-ico fam-ico-*">`，每列包一层 `.fam-rail` 裁切轨道。
- `skills/ai-wrapped/assets/report.css`：将 `families` 动效重构为纯平移 `famColRise`，移除 `.fam-mark` 的 `drop-shadow` 与 `.fam-stack i::after` 伪元素动画，精简高亮边框样式。
- `tests/test_ai_wrapped.py`：升级 `test_v85_families_mono_svg_motion_and_legend_interaction`，新增禁止 `<use>`、`famSheen`、`famMarkPop` 与 `.fam-stack i::after` 的性能防回退断言。

### 原因与踩坑
- 实机 Chrome CDP 剖析定位到 v8.5.0 切入 12 月 `families` 页峰值并发动画高达 **210 个**，叠加 60 个 `.fam-mark` 的 `filter: drop-shadow` 离屏滤波与 `scaleY` 缩放下 `<svg><use>` 逐帧重光栅化，直接拖垮切页帧率。
- 改用 CSS `background-image` 时首版 `.fam-ico` 误用 `background: center/contain no-repeat` 简写覆盖了 `.fam-ico-*` 的 `background-image`，改为拆写 `background-position` / `background-size` / `background-repeat` 后立即修复并通过 PNG 肉眼目检。

### 验证方式
- `python3 -m unittest discover -s tests`（74/74 全通过）、`node --check skills/ai-wrapped/assets/report.js`、`git diff --check` 零告警。
- Apple M2 Metal GPU 实机 Playwright + CDP 帧率对比：`apps -> families` 并发动画由 `79 / 210` 降至 `20 / 25`，平均帧耗时 `16.4–16.5ms`、最大帧 `16.8ms`、`>20ms` 掉帧数 **0 帧**；实拍 `t=300ms` 中间帧确认纯平移波浪升起零变形、单色 Logo 锐利清晰。

## [8.5.0] - 2026-12-28

### 更新内容
- **`families`（阵营迁徙）页全面升级：8 家族单色重绘 Logo + 切页波浪动效 + 图例聚焦交互**：
  - **8 家族纯单色重绘矢量 Logo（`assets/family-mono-icons.json`）**：针对 `openai`、`claude`、`gemini`、`deepseek`、`kimi`、`qwen`、`minimax`、`other` 全部 8 个模型家族重绘 `24×24` 纯 `currentColor` 矢量图标（零多色、零渐变、零光栅，专攻 12–24px 小色块锐利压印质感），嵌入堆叠色块居中展示并与顶部图例徽章 1:1 呼应；极薄色块（`< 8.5%`）自动隐藏防裁切，`≤ 9` 列主导大块（`≥ 24%`）自动纵排「单色 Logo + 百分比」。
  - **切页波浪级联入场动效**：切入 `.families.entering` 时，顶部图例左→右错峰入场，堆叠柱按 `--col` × `--seg` 对角波浪式从底座弹起生长并扫过柔和光泽，色块内单色 Logo 延迟轻盈弹出，底部月份标签与「阵营脉络」数字同步 `countUp` 滚动；全链路仅驱动合成器属性（`opacity`/`transform`），`.export` 与 `prefers-reduced-motion: reduce` 强制 100% 终态无残影。
  - **图例聚焦 & 色块点查微交互**：悬停或点击顶部图例可高亮对应家族全年所有色块（其余家族柔和压暗，顶栏实时显示该家族峰值月份与占比，再点即恢复全览）；悬停/轻触单个色块实时展示精确月份、模型家族与份额，且手势拖拽可无缝穿透翻页。

### 修改内容
- 新增 `skills/ai-wrapped/assets/family-mono-icons.json`：8 枚纯 `currentColor` 单色重绘 SVG 资产（总计 `5.3 KB`）。
- `skills/ai-wrapped/scripts/render_wrapped.py`：加载单色 SVG 为页面内联 `<symbol>`，改造 `families_card()` 色块/图例模板与自适应显示阈值，并自动补齐超过 Top 6 的全部活跃家族（最多 8 家、`other` 置末）且使用 `sh * 100` 比例 `flex-grow` 保障每列 100% 满高。
- `skills/ai-wrapped/assets/report.css`：新增深墨压印色块质感、`.families.entering` 纯合成器波浪动效（`famLegendIn`/`famRise`/`famSheen`/`famMarkPop`/`famLabelIn`）、图例聚焦压暗态与导出/减动效护栏。
- `skills/ai-wrapped/assets/report.js`：接入 `.fam-key` 点击锁定/悬停预览、`.fam-seg` 份额实时提示、离页状态复位与 `touchPassThrough` 滑动翻页穿透。
- `tests/test_ai_wrapped.py`：新增 `test_v85_families_mono_svg_motion_and_legend_interaction` 回归测试。

### 原因与踩坑
- 原 `families` 页仅整块淡入而无列级/段级动画，且 12 月视图色块光秃秃缺乏模型识别度；Swarm 实机质检阶段额外捕获并修复了 2 个边界问题：
  1. 桌面端鼠标悬停图例时原地二次点击取消锁定，因 `hoveredFam` 未同步清空导致高亮不退出——在解锁与空白复位路径同步清空 `hoveredFam` 彻底解决。
  2. 超过 6 个模型家族时仅遍历 `families_present[:6]` 导致第 7/8 家族丢失且柱顶出现空白缺口——改为补齐周期内所有 `≥ 2%` 家族并采用 `sh * 100` 的 `flex-grow` 确保 8 家族全量满高显示。

### 验证方式
- `python3 -m unittest discover -s tests`（74/74 全通过）、`node --check skills/ai-wrapped/assets/report.js`、`git diff --check` 零告警。
- Playwright 多帧实机录帧（`150ms` 起波 / `450ms` 浪涌 / `1250ms` 终态 + 图例高亮 + 点击色块 + 拖拽穿透 + `prefers-reduced-motion`）、`tests/check_layout.cjs`（`families` 页全视口 0 报错）及 `export_cards.py` 12 月 / 6 月 / 8 家族 `1080×1440` PNG 逐张肉眼验收通过。

## [8.4.1] - 2026-12-28

### 更新内容
- **2026 年度科技月报内容补强（06 / 11 / 12 月双语同步）**：
  - **06 月**：升级为「库克谢幕 × 世界杯开踢」——补充蒂姆·库克主持 CEO 任内最后一场 WWDC（Siri 接入定制 Gemini）、48 队 2026 美加墨世界杯揭幕、NiKo 第 17 次出征圆梦科隆 Major 并创 CS 历史收视新高、ChatGPT 突破 10 亿月活、以及 Claude Fable 5 发布 3 天遭美国商务部叫停下线，并保留月末 GPT-5.6 Sol、Claude Sonnet 5 与算力 Token 套餐收尾。
  - **11 月**：新增英伟达 CEO 黄仁勋 11 月 12 日突辞、11 天后（11 月 23 日）获董事会全票复职大事件，日期区间同步扩展为 `2026.11.12–23` 并加入 `nvidia` 品牌标识。
  - **12 月**：新增 12 月 1 日「股神」沃伦·巴菲特辞世（享年 96 岁），日期区间同步扩展为 `2026.12.01–24`。

### 修改内容
- `skills/ai-wrapped/assets/chronicle-2026.json`：更新 `06` / `11` / `12` 月双语正文、`brief`、`focus`、`dispatch` 与 `beats` 卡片文案。
- `skills/ai-wrapped/references/chronicle-2026.md`：同步核对口径与事件日期说明。
- `skills/ai-wrapped/scripts/render_wrapped.py`：`MODEL_LABEL` 增补 `Fable` / `Mythos` 专名高亮匹配。
- `tests/test_ai_wrapped.py`：同步 11 / 12 月日期区间断言。

### 原因与踩坑
- 原 6 月仅包含 Siri AI、Token 套餐与月末两款模型，事件密度明显偏薄；新增 12 月 `beats` 副卡文案时首版中文 `lead` 达 91 字触发单测 80 字排版护栏，精炼至 72 字后避免 3:4 卡片溢行。

### 验证方式
- `python3 -m unittest discover -s tests`（73/73 全通过）与 `git diff --check` 无告警。

## [8.4.0] - 2026-12-28

### 更新内容
- **全站升级为 8 字体离线艺术排版体系（100% SIL OFL 1.1 开源子集，零外链）**：
  - 在原有 `Wrapped Display`（得意黑）基础上，新增 **7 套精挑细选的离线 WOFF2 艺术字体**：
    - **`Wrapped Tall`**（`Six Caps` 3.2:1 超高拉长雕塑数字，仅 `7.3 KB`）：打造星舰 F16 珍藏卡 `642.6`、重返月球、迈阿密落日、金属黑胶、美加墨世界杯、人格代码 `DBPM`、24h 并行底栏统计与峰值日的建筑感拉伸大字。
    - **`Wrapped Poster`**（`Big Shoulders Display Bold` 2.4:1 海报窄体，仅 `10.3 KB`）：用于总览/人机字海、年度账单明细金额、模型协作次数、连续活跃天数、珍藏卡频次戳与龙虾/BLG 等海报卡。
    - **`Wrapped Editorial`**（`Instrument Serif` 时尚杂志细高衬线，仅 `10.5 KB`）：用于年度账单主金额 `$4,636`、口头禅频次、白昼来信、雾海旅人、722 篇数学证明、科隆 Major 与 3D 卡背落款。
    - **`Wrapped Aero`**（`Chakra Petch Bold` 航天切角几何体，仅 `6.0 KB`）：用于星舰 F16 `2026 / Codex / Gemini 4 Neon / SR · 5%`、年度搭档、首发雷达耗时、24h 对比条与 3D 卡背编号。
    - **`Wrapped Mono`**（`Space Mono Bold`，仅 `7.6 KB`）：用于百分比、时间戳与凌晨终端 / 内存荒等极客卡板。
    - **`Wrapped Song`**（`Noto Serif SC Bold` 精简 1,706 字，`291 KB`）：用于年度账单、灵魂人格、星舰/白昼/科隆/数学证明等杂志雕版感中文大字。
    - **`Wrapped Brush`**（`Ma Shan Zheng` 精简 1,138 字，`469 KB`）：用于年度口头禅巨幅主词（如 `“能不能”`）及黑猫版画、开年养龙虾、全员震惊、蓝色大肥鱼等表现力卡片。
  - **16 款珍藏卡全量升级字体配对 + Canvas 2D 离线下载同步**：彻底告别纯 PingFang 素体，星舰 F16 卡片左侧 `642.6` 纵向拉伸占满视觉留白与右侧机械臂塔架形成双柱构图，并将 `STARSHIP F16 • 星舰双回收` 以航天体 + 粗宋体移至拉长数字正下方；DOM 与离线 Canvas 2D 下载共享完整 8 字体映射表。

### 修改内容
- 新增 `skills/ai-wrapped/assets/fonts/` 下 7 套 SIL OFL 1.1 子集 WOFF2（`wrapped-tall/poster/editorial/aero/mono/song/brush.woff2`）、字表与 `FONTS-NOTICE.txt`。
- `skills/ai-wrapped/scripts/render_wrapped.py`、`assets/report.css`、`assets/report.js`、`assets/cards/catalog.json`、`assets/cards/12-starship-f16.webp`：全量接入 8 字体离线嵌入、页面艺术排版、16 卡专属字偶配置与 Canvas 2D 基线对齐。
- `tests/test_ai_wrapped.py`、`plugin.json`、`.claude-plugin/plugin.json`、`.claude-plugin/marketplace.json`、`collect_chats.py`：同步 8 字体离线嵌入单测与 `8.4.0` 版本号。

### 原因与踩坑
- 旧版全站仅内嵌 1 套得意黑，且 16 款珍藏卡中有 8 款（含星舰 F16）完全回退至系统 PingFang 素体，数字扁平朴素、卡片左上纵向留白未被雕塑感大字撑开；引入 5 套总计仅 `41.8 KB` 的专业拉长/衬线/航天/等宽数字西文字体，配合精简子集化的粗宋体与毛笔楷书，在单文件体积仅 `3.4 MB` 的轻量预算下实现杂志级多字体层次。
- 首轮目检捕获 `numbers` 页升级高瘦字体后 `.duel-stack` 轻微顶到 `.kpi-strip` 底沿，收紧字海间距与字号后全屏留白均衡无重叠；同时在 `@font-face` 声明 `font-weight: 100 900` 避免浏览器对 `Six Caps`/`Instrument Serif` 触发难看的伪粗体合成。

### 验证方式
- `python3 -m unittest discover -s tests`（73/73 通过）、`node --check skills/ai-wrapped/assets/report.js`、`git diff --check` 全通过。
- 重新渲染本机 2026 报告（`3.4 MB`）并无头 Chrome 导出 `numbers`/`spend`/`orchestration`/`heatmap`/`words`/`persona`/`share-card`（正反面）及多款珍藏卡 PNG 逐张目检确认字体锐利、零重叠零缺字。

## [8.3.0] - 2026-12-28

### 更新内容
- **彻底清除月度页「17-35-00 / b-up-boi-ai-ai-ai-2」等临时目录/时间串乱码**：
  - `project_name_from_cwd()` 全面拦截临时会话目录（`/.t3/scratch/`、`/WorkBuddy AI/`、`/Documents/Codex/YYYY-MM-DD/`、`/antigravity/scratch/`），并在剥离日期前缀后二次过滤纯时间串（`17-35-00`/`14-47-23`/`2026-12-18-00-30`）、UUID、URL 片段（`https-app-notion-com-...`）以及中文字被剥离后残留的叠词 Slug（`b-up-boi-ai-ai-ai-2`/`app-promo-film-app-app`）。
  - 月度页「这个月，你常提到『…』」与热词列表改为**优先展示用户真实说出的高频关键词**（并美化 `GTA`/`API`/`PHP`/`macOS`/`DeepSeek` 等大小写，过滤 `file_complete`/`AGENTS.md`/`不需`/`根据`/`公众` 等噪音），仅在去重后补充至多 1 个干净的真实仓库名；同时限制「夜里还和 … 说了很多话」最多触发 1 个峰值熬夜月，避免多月重复文案；清洗月度最长深聊标题中裸露的 Markdown 链接语法（`[url](url)`）。
- **星舰 F16 双回收珍藏卡（`12-starship-f16.webp`）升级为官方实拍写真级卡板**：
  - 放弃扁平 2D 矢量/SVG 风格与粗糙程序化 CG，采用 **SpaceX 官方黎明机械臂塔架回收高清实拍**（`spacex.com`）精修调色，精准避让左上角 `@用户名 2026` / `年度字数` 安全区，平滑过渡至深海黑曜石下半版，搭配 4× 超采样轨道星舰徽章与紧字距 `STARSHIP F16 • 星舰双回收` 落款；文件体积由 `97.8 KB` 降至 `51.7 KB`，并同步补充 `assets/cards/NOTICE.txt` 来源说明（其余科隆教堂、迈阿密落日等高质感卡板保持原样）。
- **修复拆包动画期间黄色撕口光条残留**：将 `.pack-mouth` 纳入 `.share-card[data-pack="opening"]` 淡出选择器并在点击直拆时保持 `--tear: 0`，彻底消除 3D 卡包撕开出卡与翻面过程中横亘在卡片上方的黄色光条。

### 修改内容
- `skills/ai-wrapped/scripts/collect_chats.py`：增强 `project_name_from_cwd()` 噪音/临时目录/时间串/UUID/URL-Slug/叠词过滤，扩充停用词与常见缩写规范化，升至 `8.3.0`。
- `skills/ai-wrapped/scripts/render_wrapped.py`：`build_default_editorial()` 改为真实口语关键词领衔、熬夜标题单月去重、清理深聊标题 Markdown 链接语法，升至 `8.3.0`。
- `skills/ai-wrapped/assets/cards/12-starship-f16.webp`、`skills/ai-wrapped/assets/cards/NOTICE.txt`：替换星舰 F16 卡板为 SpaceX 官方黎明塔架回收实拍精修图并记录署名。
- `tests/test_ai_wrapped.py`、`plugin.json`、`.claude-plugin/plugin.json`、`.claude-plugin/marketplace.json`：新增 `test_v83_scratch_project_filtering_spoken_topics_and_md_link_clean` 单测并同步 `8.3.0` 版本号。

### 原因与踩坑
- 旧版 `project_name_from_cwd()` 先检查 `HH-MM-SS` 时间格式，随后才剥离 `YYYY-MM-DD-` 日期前缀，导致 WorkBuddy 的 `2026-10-20-17-35-00` 剥完日期后漏出 `17-35-00` 直接登上 10 月主标题；同时 Codex 自动生成的中文剥离目录 `b-up-boi-ai-ai-ai-2` 被误当成真实项目名。
- 在 4090 Blender Cycles 上快速实测两版程序化星舰建模（v1/v2）后客观评估，纯脚本程序化建模在机械臂桁架细节与真实火箭尾焰层次上仍不及官方实拍质感，因此果断切换 SpaceX 官方高清回收摄影，兼顾极致清晰度与轻量体积。

### 验证方式
- `python3 -m unittest discover -s tests`（73/73 通过）、`node --check skills/ai-wrapped/assets/report.js`、`git diff --check` 全通过。
- 重新采集（`--tz Asia/Shanghai`）并渲染本机 2026 报告，无头 Chrome 导出 `month-07/09/10/11/12` 与 `share-card`（`12-starship-f16`）6 张 `1080×1440` PNG 逐张目检确认：10 月已修复为「这个月，你常提到『GTA』」+ `GTA / 游戏 / PHP`，9 月深聊链接已净化，星舰卡面真机实拍清晰无遮挡。

## [8.2.0] - 2026-12-28

### 更新内容
- **全站去框化减噪（「去 AI 味」）+「年度账单」与「24h 并行协作」极简重写**：
  - **`spend` 更名并重写为「年度账单」**：移除锯齿小票外框与嵌套订阅胶囊，改用开放式星海编辑排版——大字号 `$4,629` + 一行顶配订阅月数换算 + 无框细线模型占比列表 + 左侧光条反差备注。
  - **`orchestration` 彻底化繁为简**：砍掉难懂的 `CH01–CH05` / `OVERDRIVE MIXER` 音轨表与 10 层套娃圆角框，改为一眼看懂的 **「人类一天 24h vs 你的 AI 巅峰日（53.4h · 2.2 天）」双条对比光带** + 大白话「跨模型协作 Top 3」无框列表 + 底部三列极细分隔线大数字。
  - **全站统一无框呼吸感**：同步剥离 `numbers`（`.kpi-strip`）、`apps`（`.model-reign-box`）、`launches`（`.radar-node`）、`heatmap`（`.pulse-stage`）、`mixtape`（`.tape-deck`）、`before-active`（`.bf-timeline`）、`persona`（`.behavior-badge`）上的圆角卡片外框，仅保留排版层级、细线分隔与发光数据条，与网易云原版经典页视觉气质完全统一。

### 修改内容
- `skills/ai-wrapped/scripts/render_wrapped.py`、`assets/report.css`、`assets/report.js`：重写 `spend_card()` 与 `orchestration_card()` / `_crew_dispatch_board()`，移除 `paintDawConsole()`，全量去框化改造 9 页样式。
- `skills/ai-wrapped/scripts/collect_chats.py`、`tests/test_ai_wrapped.py`、`plugin.json`、`.claude-plugin/plugin.json`、`.claude-plugin/marketplace.json`、`SKILL.md`、`README.md`、`references/spotify-design-spec.md`：同步 `8.2.0` 版本号与回归断言。

### 原因与踩坑
- v8.1 实拍反馈直指核心问题：虽然避开了 T3 撞脸，但多处 `border + border-radius + 半透明暗底` 卡片套娃导致「AI Dashboard 味太浓」，且多轨音台 `CH01..CH05` 术语增加了理解门槛。去掉全部多余外框并改用「人类 24h vs AI 53.4h」直觉双条对比后，信息 2 秒即懂且通透高级。

### 验证方式
- `python3 -m unittest discover -s tests`（72/72 通过）、`node --check skills/ai-wrapped/assets/report.js` 通过。
- 重新渲染本机 2026 报告并导出 11 张中英文 1080×1440 PNG（`cards-v82/` 与 `cards-v82-en/`，`failed: []`）逐张目检确认清爽无框、零截断。

## [8.1.0] - 2026-12-28

### 更新内容
- **全量视觉与文案原创化重塑（彻底消除同质化/撞脸风险，统一回「网易云唱片 × 工作室热敏算力小票 × 多轨混音台 × 星光声纹」专属美学）**：
  - **`spend`（年度算力小票）**：彻底弃用美元绿钞叠放隐喻，原创暗翠磨砂锯齿热敏小票（`.receipt-slip`），顶部展示等效 API 总算力与「`≈ X 个月 $200 顶配订阅`」趣味换算戳（`pro_sub_months`），中段呈现带品牌图标与霓虹占比条的明细行，底部配单日峰值、提问 vs 算力反差备注与条码纹饰。
  - **`orchestration`（AI 多轨混音台）**：彻底弃用同心圆 24h 时钟与贝塞尔桑基图，原创 **音频工作站（DAW）多轨超频画布（`paintDawConsole`）**（顶部 44 格 LED 24h 满格标尺 + 珊瑚金超频区，下方 `CH01–CH05` 并行波形音轨支持悬停查线程）叠加 **跨模协奏路由矩阵（Studio Patchbay `.crew-board`）** 与三项汇总。
  - **`heatmap`（全年星光声纹）**：彻底弃用 3D 等距小楼城市与 `Your year as a city`，原创 **365 天星光频率声纹画布（`paintActivityPulse`）**（青绿星海垂直声波 + 地平线倒影 + 峰值日金色四角星标，滑动可查任意一天），与下方 365 天双排热力图和 `clock` 星空无缝统一。
  - **`mixtape`（深聊黑胶磁带轨）**：彻底弃用蛇形折叠丝带，原创 **双转盘磁带多日音轨画布（`paintCassetteDeck`）**（左右金边磁带轮 + 居中多日比例色块音轨窗），直接衔接下方 `01–04` 专辑曲目单。
  - **`launches`（2026 新模型首发雷达）**：改为竖向任务发光轴 + 圆形品牌节点 + 对数激光脉冲杆（`.radar-node`），重写全部中英文标题与原创职衔体系（`多核交响指挥家 / Multi-Track Conductor`、`离线巡航舰长`、`跨模混音总控`、`零日雷达先锋`、`零点观星手`、`深聊雕刻师` 等）。

### 修改内容
- `skills/ai-wrapped/scripts/collect_chats.py`：升级至 `8.1.0`，重构 `_pick_behavior_title()` 为原创工作室/音台/观星职衔目录，为 `spend` 新增 `pro_sub_months` 顶配订阅月数折算字段。
- `skills/ai-wrapped/scripts/render_wrapped.py`、`assets/report.css`、`assets/report.js`：重构 `spend_card`、`launches_card`、`orchestration_card`（及 `_crew_dispatch_board`）、`heatmap_card`、`mixtape_card`、`families_card` 模板与样式，新增 `paintActivityPulse`、`paintDawConsole`、`paintCassetteDeck` 三套原创离线 Canvas 2D 引擎。
- `tests/test_ai_wrapped.py`、`skills/ai-wrapped/SKILL.md`、`README.md`、`references/spotify-design-spec.md`、`plugin.json`、`.claude-plugin/plugin.json`、`.claude-plugin/marketplace.json`：同步 `8.1.0` 版本号与原创视觉回归断言（包含禁止旧同质化类名/英文文案残留检查）。

### 原因与踩坑
- v8.0 初版复盘时识别到绿钞叠钱、3D 等距小楼、同心圆时钟、蛇形折叠丝带及若干英文短句在社区观感上与 T3 Code Wrapped 2026 存在较强既视感风险；本次在 100% 保留全部硬核数据指标、20 页精简节奏与 2.45 MB 瘦身成果的前提下，将所有可视化隐喻与文案彻底重做为与网易云黑胶/热敏小票一脉相承的原创体系。
- 目检首版 `paintDawConsole` 时发现 6 轨中 `CH06` 贴近画布底缘，收束至 Top 5 轨（`CH01–CH05`）后上下留白均衡，中英文均无裁切。

### 验证方式
- `python3 -m unittest discover -s tests`：**72 / 72 通过**；`node --check skills/ai-wrapped/assets/report.js` 零错误。
- 本机 2026 真实数据重新采集、渲染与无头 Chrome 导出 **13 张中英文核心 PNG**（`cards-v81/` 与 `cards-v81-en/`，`failed: []`）并逐张目检确认视觉原创度、对比度与双语排版全部过关。

## [8.0.0] - 2026-12-28

### 更新内容
- **全量加减法大重构：吸收 T3 Code Wrapped 2026 深度指标与交互 Canvas，砍掉冗余章节与重资产**：
  - **深度加法（五大新章节 + 三套离线 Canvas 2D 引擎）**：
    - `families`（**模型阵营变迁**）：按活跃跨度自适应月/周/日堆叠条，呈现各大模型家族份额演变与「换帅」次数。
    - `spend`（**等效 API 算力账单**）：采集 Codex / Antigravity / Claude Code / T3 缓存读写 Token，按离线公开 API 牌价折算美元等效算力（含缓存折扣），搭配「提问最多 vs 账单最高」反差洞察与矢量叠钞柱图（诚实注明非订阅实付）。
    - `launches`（**2026 抢鲜试新榜**）：对数时间轴跑道展示各大 2026 旗舰模型发布后的首次上手耗时，点击跑道切换精确尝鲜时刻。
    - `orchestration`（**多 Agent 编排**）：读取 T3 `provider_turns` 与 `subagents`（`origin = 'app_owned'`），自动以「超 24 小时同心圆时钟 Canvas」「离线挂机打工泳道」或「并发峰值泳道」领衔，叠加可交互跨模型派单贝塞尔桑基流向图与三项汇总指标。
    - `heatmap` 新增 **3D 等距爆肝城市 Canvas**（悬停/点选查看每日消息量天际线），`clock` 新增 24 小时曲线**夜间静默睡眠带阴影**，`mixtape` 新增**最长单聊蛇形折叠丝带 Canvas**，`persona` 新增**年度行为职衔金徽**（如「空中交通管制员」），`apps` 融合**每日模型主权色带**。
    - 采集精度升级：新增 `public_model_name()` 自动清洗推理档位后缀（如 `-xhigh`/`(High)` 统一归并）、T3 消息级 `scheduledTaskId` 与 `import:`/`async-answer:` 过滤、移动端 `creationSource == "mobile"` 计数与 20 秒内连发合并计数；Safari `ClipboardItem` 图片复制改为点击态同步创建 `Promise`。
  - **彻底减法（37 页 → 20 页，单文件 6.3 MB → 2.45 MB，减重 >60%）**：
    - 合并重复页面：移除独立 `cover`（副标题并入开场幕布）、合并 `numbers + word-duel`、合并 `apps + models`、合并 `persona + finale`（`share-card` 成为 undisputed 压轴末页）；删除冗余 `seasons`、`month-echo`、`starship`、`starship-log`、`crowns`、`ada-stinger`。
    - 压缩月度节奏：将 2026 所有空白月折叠进 **1 页 `before-active` 科技快进总览**（>6 月自动双栏网格）；活跃月采用「1 页个人月卡 + 底部新闻锚点条 + 点按就地展开双语完整月报 `<template>`」，移除强迫连滑的独立 `news-MM` 与双节拍转场。
    - 重资产大瘦身：删除 9 个旧重素材（~2.3 MB，含 `starship_catch_loop.mp4`、`starship_orbit_3d_loop.mp4`、`crown_monolith_loop.mp4`、`prism_aurora_loop.mp4`、`deepseek_whale_girl.webp` 等），重新压制 `almanac.webp`（456 KB → 35 KB）与 `dawn.webp`（239 KB → 13 KB）；视频由 7 段 2.52 MB 瘦身为 4 段 543 KB；转场收敛为克制的 `push-left` + `warp-zoom`，删除 `#whale-stage` 与 `#transition-stage`；将 `swat-game` 解压小游戏移至珍藏卡底部按需弹窗 `#swat-modal`。

### 修改内容
- `skills/ai-wrapped/scripts/collect_chats.py`：升级至 `8.0.0`，扩展 `MessageRec` 缓存 Token 字段，升级 `collect_t3_context()` 采集 `provider_turns`/`subagents`/`scheduledTaskId`/`mobile`，新增离线 API 折算、`MODEL_LAUNCHES_2026`、静默睡眠带、模型家族时间线、多 Agent 编排（含 `bisect` O(log M) 离线工时扫描）、行为职衔与每日模型主权统计。
- `skills/ai-wrapped/scripts/render_wrapped.py`、`assets/report.css`、`assets/report.js`、`scripts/export_cards.py`：重构 20 页精简结构与双轨月报模板，新增 3 套交互 Canvas 2D 引擎（`paintIsoCity`/`paintLapsClock`/`paintThreadRibbon`）与静态导出终帧直出，清理 320+ 行废弃 CSS 与废弃转场代码。
- 资产目录：删除 9 个废弃重媒体，重压 `almanac.webp` 与 `dawn.webp`；同步升级 `plugin.json`、`.claude-plugin/plugin.json`、`.claude-plugin/marketplace.json`、`SKILL.md`、`README.md`、`references/spotify-design-spec.md`。
- 测试套件：`tests/test_ai_wrapped.py`、`tests/render_fixture.py`、`tests/check_layout.cjs` 全面同步 v8.0 并新增 `TestV80T3InspiredAndCompression` 全链路单元测试（72/72 通过）。

### 原因与踩坑
- 借鉴官方 T3 Code Wrapped 2026（`pingdotgg/t3code` v0.1.18+）源码结构，发现旧版 37–43 页与 >6 MB 体积存在明显翻页疲劳与重复章节（总览/字海、搭档/模型/皇冠、人格/旧海报/珍藏卡三重收尾），同时缺乏算力账单、并发编排、等距城市等强记忆点指标。
- 踩坑与实拍目检修复：
  1. 初次实测发现 `gemini-4-neon-xhigh` 未与 `Gemini 4 Neon` 归并，补充正则剥离尾缀 `-minimal/-low/-medium/-high/-xhigh/-max` 后完整合并。
  2. 首轮 PNG 目检发现 `.kpi-strip span` 与 `.orch-stats span` 后代选择器误伤内部 `<span class="counter"><span>` 导致数字双重缩放（0.5×），改为直接子代选择器 `> div > span` 彻底修复；同时将阵营图例上限放宽至 6 项（补全粉色 MiniMax 图例）并将桑基右列收束至 Top 5 消除尾部标签拥挤。

### 验证方式
- `python3 -m unittest discover -s tests`：**72 / 72 通过**；`node --check skills/ai-wrapped/assets/report.js` 零错误。
- 真实本机 2026 数据端到端实测（`16,423` 条消息 / `125` 活跃天 / `$4,615` 等效算力 / `19` 并发峰值 / `53.4h` 超 24h 工作日 / `469` 跨模派单）：渲染输出 **20 页 / 2.45 MB**，本机 Chrome 无头导出 17 张 `1080×1440` 中英文 PNG（含 `share-card --side B` 与 `month-12 --edition full`）`failed: []`，并逐张目检确认排版与 Canvas 绘图零瑕疵。

## [7.1.0] - 2026-12-28

### 更新内容
- **盲盒珍藏卡新增 Blender Cycles 3D 雕塑卡背与交互式 3D 翻面**：
  - 使用 Windows RTX 4090 主机 Blender 4.3.2 Cycles OptiX（256 采样 + AgX Punchy）实景建模渲染 `1080×1440` 收藏级 3D 卡背（`skills/ai-wrapped/assets/cards/card_back.webp`）：CNC 倒角午夜蓝宝石钛金属外框、瑞士制表级同心波纹 + 72 射线矶镂表盘（60 刻度 + 12 月份棱柱标 + 16 颗盲盒星轨菱钉）、双倾斜 3D 金/铂金星环、拉丝 18K 香槟金八面折光北极星与中心八角切割克什米尔蓝宝石主石、无年份通配 `AI WRAPPED · COLLECTOR EDITION` 浮雕铭文，以及底部深蓝内凹收藏铭牌槽。
  - **动态铭牌落款 + 3D 指针微倾反光 + 离线正/背面下载**：开封后点击卡面或下方新增的「`卡背` / `正面`」按钮（亦支持键盘 Enter/Space）即可 3D `preserve-3d` 丝滑 180° 翻转查看卡背与专属编号铭牌（如 `NO. 05 / 16 · R · 8%`、卡名、年份、`@用户名` 及可 `--brand off` 白标的出品署名）；正反面均支持指针微倾高光；翻至卡背时「下载卡片」自动切换为「下载卡背」，离线 Canvas 2D 原生导出 `1080×1440` 高清 `*-back.png`，同时支持 `export_cards.py --cards share-card --side B` 与 `?card=share-card&side=B` 静态导出。
- **升级 4090 Blender 60fps 撕包动画（`card_pack_open.mp4`）**：保留 1:1 零跳变 Frame 0 机位与熔金撕口，重构实体卡出袋逻辑——卡片先**背面朝外**滑出银色内箔袋口清晰展示 3D 蓝金星盘卡背，稍作停顿承接扫光后再执行物理 **180° 翻转**无缝过渡至抽中的个人卡面。

### 修改内容
- `skills/ai-wrapped/assets/cards/card_back.webp`、`skills/ai-wrapped/assets/cinema3d/card_pack_open.mp4`、`skills/ai-wrapped/assets/cards/NOTICE.txt`：新增 4090 Blender Cycles 渲染的 `1080×1440` 3D 卡背图板与升级版 60fps 背面出袋翻转撕包动画（工程源码留档于 4090 `F:\VideoProjects\2026-12-28_ai-wrapped-card-back\`）。
- `skills/ai-wrapped/scripts/render_wrapped.py`、`assets/report.css`、`assets/report.js`、`scripts/export_cards.py`：新增 `.cc-flipper`/`.cc-front`/`.cc-back`/`.cc-back-plaque` 3D 双面卡结构、`.cc-back-plate` 离线嵌入、`[data-card-flip]` 翻面控件、离线 Canvas 2D 卡背出图与 `share-card --side B` 导出支持。
- `tests/test_ai_wrapped.py`、`tests/check_layout.cjs`、`tests/check_motion.cjs`、`plugin.json`、`.claude-plugin/plugin.json`、`.claude-plugin/marketplace.json`、`collect_chats.py`、`SKILL.md`、`README.md`：同步版本号至 `7.1.0`，新增卡背资产/DOM/翻面/卡背下载与 `share-card&side=B` 自动化回归验证。

### 原因与踩坑
- 此前 `card_pack_open.mp4` 卡片出袋旋转 360° 时背面为空白蓝板，且开封后的珍藏卡无法翻面查看卡背；同时 CSS 中父容器 `.collector-card` 原本设置 `overflow: hidden` 会强制拍平 `transform-style: preserve-3d`。本次将圆角裁剪、边框与高光 `::after` 下沉至 `.cc-front` / `.cc-back` 两个独立面、在 `.cc-stage` 设置 `perspective: 1150px`，并在 `.export` 静态导出态关闭 3D 变换，兼顾丝滑双面 3D 翻转与无损清晰导出。
- 首版 Blender 渲染在北极星大斜面上开启无 UV 的各向异性与 8 向顶点 Bevel 产生轻微噪斑，取消各向异性与顶点重叠倒角后获得纯净瑞士表针级 Zaratsu 折光质感。

### 验证方式
- macOS 本机：`node --check skills/ai-wrapped/assets/report.js`、`python3 -m unittest -q tests/test_ai_wrapped.py`（69/69 通过）。
- Windows RTX 4090：Playwright `check_motion.cjs`（全量 7 段视频含新版 `card_pack_open.mp4`、撕包、正面下载、翻面至卡背、卡背 `*-back.png` 下载、重播复位）与 `check_layout.cjs`（5 档分辨率 94/94 含 `share-card&side=B` 双语 + 18 组全景 + 12 组故事视口 0 缺陷）全部通过，并目检实机正面、3D 翻面卡背、Canvas 下载卡背原图与英文 `--side B` 导出图。

## [7.0.2] - 2026-12-25

### 更新内容
- 移除独立 `starship-log`（2026 星舰飞行志）页面，保留 12 月第 16 飞双回收实拍（`starship`）及 5/7/9/11/12 月星舰状态徽章，单文件离线报告同步减重 ~600 KB。
- 将「ChatGPT 苍蝇拍 · 拍飞 403」解压小游戏（`swat-game`）调至倒数第二页（紧随盲盒珍藏卡 `share-card` 之后、`ada-stinger` 尾声之前），让「2027，才刚刚开始。」完整压轴收尾。

### 修改内容
- `skills/ai-wrapped/scripts/render_wrapped.py`、`export_cards.py`：移除 `starship-log` 渲染与 Markdown 段落，调整 `swat-game` 与 `ada-stinger` 顺序。
- `tests/test_ai_wrapped.py`、`tests/check_motion.cjs`、`README.md`、`skills/ai-wrapped/SKILL.md`：更新页数、视频循环计数、末尾顺序断言与文档说明。

### 验证方式
- `python3 -m unittest -q tests/test_ai_wrapped.py`（69/69 通过），重新渲染 `demo-2026-wrapped/index.html`，并已推送至私有仓 `yushu-ing/ai-wrapped`。

## [7.0.1] - 2026-12-25

### 更新内容
- 移除开场幕布（`#intro-theater`）上的「直接看 1–12 月」次按钮，仅保留居中主按钮「开启你的年度记忆」，开场视觉更聚焦（进入后仍可随时通过顶部导航切换全景模式与月份跳转）。

### 修改内容
- `skills/ai-wrapped/scripts/render_wrapped.py`、`assets/report.js`：移除 `#panorama` 按钮及其点击事件绑定。
- `tests/test_ai_wrapped.py`、`tests/check_layout.cjs`、`tests/check_motion.cjs`：新增 `#panorama` 缺失回归断言并更新 E2E 导航路径。

### 验证方式
- `node --check skills/ai-wrapped/assets/report.js`、`python3 -m unittest -q tests/test_ai_wrapped.py`（69/69 通过），并重新渲染 `demo-2026-wrapped/index.html` 且同步 4090 检查脚本。

## [7.0.0] - 2026-12-25

### 更新内容
- **16 款 2026 主题盲盒珍藏卡全图鉴系统（方案 B · 一发入魂锁死 + 梯度掉率）**：
  - 彻底移除旧版 AI 味圆角胶囊标签与拥挤文字，由 GPT-6.3 Astra 打造 **16 款大留白、零胶囊、全原创/合规授权的高质感 3:4 海报卡面**，聚焦五项核心个人数据（年度字数、年度口头禅、最常说的词、年度 Agent、年度模型 + 真实品牌 Logo + 极简宇数工作室出品/扫码落款）。
  - **精确 100.0% 盲盒梯度掉率**：
    - 常规/2026 爆梗 `R`（9 款，7%–8%）：能不能黑猫版画、白昼来信海上日出、年度原声带金属黑胶、凌晨终端 `>_`、开年养龙虾、内存荒 `RAMageddon`、美加墨世界杯 `106' 绝杀`、全员震惊瘫坐、雾海上的奶蛙旅人（MIT 馆藏原图）。
    - 史诗 `SR`（4 款，5%–6%）：蓝色大肥鱼（CC BY-NC-SA 4.0 原版鲸鱼娘）、十三年落日迈阿密海滨、星舰 F16 双回收、重返月球（时隔 54 年）。
    - 高概率隐藏 `HIDDEN`（1 款，**7%**）：722 篇数学证明（Mathocalypse 钴蓝铜版雕花 + `Q.E.D. ■`）。
    - 传说绝版 `UR`（2 款，各 **0.5%**）：**BLG 2026 S16 夺冠**、**CS2 2026 科隆 Major（NiKo 圆梦科隆）**。
  - **方案 B 单文件极轻设计**：每次生成报告时按真实概率抽定 1 张锁死（仅嵌入抽中那 1 张 ~50–240 KB WebP 图板，支持 `--card <id>` 与 `--card-seed` 预览测试；非 2026 年报自动从 4 款无年份常青卡池抽取，`--no-mascot` 自动避开同人鲸鱼娘卡）；保留 4090 撕包动效并按稀有度匹配破包光晕色，离线 Canvas 2D 一键下载/分享 100% 像素级导出当前抽中的满版 `1080×1440` 高清珍藏卡。
- **尾声新增解压彩蛋小游戏（`#swat-game` · ChatGPT 苍蝇拍 × 拍飞 Claude）**：
  - 100% 离线、严守 `CSP default-src 'none'`：定制 ChatGPT 螺旋网格苍蝇拍 SVG，鼠标实时跟随/触屏点击即拍，拍飞乱窜的真实 Claude 图标（普通 `+1` / 403 急速 `+2` / 金色 Opus `+3`），内置连击计分、搞笑命中浮字、可选 Web Audio 合成音效与 20 秒段位称号；支持 `--no-game` 隐藏。

### 修改内容
- 新增 `skills/ai-wrapped/assets/cards/`：16 张无字 `1080×1440` WebP 图板、`catalog.json`（声明式坐标与掉率配置）与 `NOTICE.txt`（MIT & CC BY-NC-SA 4.0 署名说明）。
- `skills/ai-wrapped/scripts/render_wrapped.py`、`assets/report.css`、`assets/report.js`：重构 `share_card()` 为 16 卡图板 + `cqw` 声明式排版 + 离线 Canvas 2D 通用渲染引擎，新增 `draw_collector_card()`、`swat_game_card()` 与 `#swat-game` 交互引擎，新增 `--card`、`--card-seed`、`--no-game` CLI 选项。
- `tests/test_ai_wrapped.py`、`tests/check_motion.cjs`、`plugin.json`、`.claude-plugin/plugin.json`、`.claude-plugin/marketplace.json`、`skills/ai-wrapped/scripts/collect_chats.py`：同步版本号至 `7.0.0`，新增 16 卡池完整性/概率守恒/非 2026 常青过滤/小游戏端到端自动化验证。

### 原因与踩坑
- 用 Playwright 从 16 款定制卡片分离提取无字 `1080×1440` WebP 图板 + 实测像素坐标 `catalog.json`，使页面 DOM 与离线 Canvas 2D 共用同一份布局描述，避免为 16 种完全不同的美术风格手写 16 份易漂移的 CSS 与 Canvas 绘制代码；小游戏命中特效全程用 GPU `--fx-x/--fx-y` 变换避免触发 `style.left` 布局重排检测。
- 实机截图验收中捕获并顺手修复两处样式级联细节：`.cc-qr-slot` 显式输出百分比高度并将 `.cc-qr-slot.brand-qr` 后置以防被 `.brand-qr { height: 36px }` 压扁；`.swat-head h2.sans-fallback` 锁定单行字号避免「苍蝇拍」跨行且解决缺字斜/正混排。

### 验证方式
- macOS 本机：`python3 -m unittest -q tests/test_ai_wrapped.py` **69 / 69 通过**，`node --check skills/ai-wrapped/assets/report.js` 通过。
- Windows RTX 4090：Playwright 全量 `check_layout.cjs`（5 档零缺陷）、`check_motion.cjs`（含 16 卡拆包 + Canvas 真下载 + `#swat-game` 实机开局拍飞验证）全通过，并目检线上抽卡实拍、Canvas 下载原图与小游戏界面。

## [6.11.0] - 2026-12-25

### 更新内容
- **跨平台安装与 Windows PowerShell 5.1 致命缺陷修复**：
  - 修复 `install.ps1` 在 Windows 自带 PowerShell 5.1 下 `Get-ChildItem -LiteralPath ... -Include` 忽略筛选导致刚复制的 Skill 文件全部被误删并误报 `Installed` 的阻塞问题；改为 `Where-Object` 精确清理缓存，并在替换前二次校验 `SKILL.md` 与核心脚本。
  - 为 `install.sh` / `install.ps1` 补齐符号链接/Junction 升级回滚保护、卸载结束文案修正，以及 `Gemini CLI`、`OpenCode`、`Kimi` 自动检测目录；新增 `.claude-plugin/plugin.json` 与 `.claude-plugin/marketplace.json` 兼容 Claude Code 插件市场分发。
  - 更新 `SKILL.md` 与 `README.md` 为单行跨平台命令，明确 Windows `py -3`/`python` 与 `-ExecutionPolicy Bypass` 指引，默认输出目录移至 `~/AI-Wrapped/<year>` 避免升级覆写用户报告或触发沙箱拦写，并如实说明第 3 步云端助手润色隐私边界。
- **采集器跨年、脱敏、时区与容错全面加固（`collect_chats.py`）**：
  - **跨年选年修复**：`--year auto` 在每年 1–2 月若上一年记录更完整则优先选上一年，避免 2027 年 1 月起满 5 条新消息就误生成空白 2027 年报。
  - **脱敏引擎双向修复**：修正 `password` 正则误杀 `password reset`/`password_hash`/`口令 skill` 并导致摘要腰斩的问题；补齐 PKCS#8 私钥、未闭合私钥块、`github_pat_`、小写 `bearer`、`sk_live_`、`app_secret`/`client_secret`、阿里云 `LTAI`、智谱 Key、`ya29.`、Telegram Token、URL 内嵌密码、18 位身份证号、`wxid_`、句末标点邮箱/IPv4、带空格 Windows/macOS 用户目录与导入文件名脱敏，CLI 默认开启 PII 脱敏（支持 `--no-redact-pii`）。
  - **崩溃与静默漏算清零**：加固纳秒/`NaN`/越界时间戳与孤立 UTF-16 代理字符清洗；兼容 Python 3.9/3.10 下 7 位小数 ISO 偏移与 `--as-of ...Z`；修复默认时区夏令时偏移并扩充 Windows 缺 `tzdata` 时的常见 IANA 时区回退（不可解析时明确报错）；严格隔离 `workbuddy`/`codebuddy`、`cline`/`roo`/`kilo`、`lmstudio`/`jan` 黑白名单与 T3 数据库访问；修复 Cursor `bubbleId` 缺时间戳丢整段对话、支持多语种 Google Takeout ZIP、全入口改用 `utf-8-sig` 兼容 BOM，并对 SQLite 锁库、MiniMax 坏行、ZIP 损坏分片/大小上限、Qwen/Jan 半行 JSONL 与 `zstd` 非零退出做隔离告警；补齐 Claude Code 本地命令标签剥离、`$CODEX_HOME`/`$CLAUDE_CONFIG_DIR`、`project_key` 与按分句绑定的 Claude 封号雷达防误判；新增 `--max-digest-chars` 预算保护并转义 `prompt-digest.md` 危险 Markdown 语法。
- **渲染器严格校验、字体缺字平滑回退与前端/导出器全端修复**：
  - `render_wrapped.py`：兼容 UTF-8 BOM / UTF-16 读取与防符号链接原子写盘；`--editorial` 与 `--brand-qr` 路径缺失时显式报错退出；兼容 `months` 数组及 `"2026-03"`/`"3月"` 键名并用 `.isdecimal()` 规避上标崩溃；提取 `assets/fonts/wrapped-display.chars.txt` 字表，对含缺字的 `@用户名`/标题/词条自动整段套用 `.sans-fallback` 避免斜体/正体割裂；修复弹窗二次转义、空白月标题混入 Markdown、`--as-of` 未来事件过滤与英文版「多主题探索」残留。
  - `report.css` & `report.js`：补齐 `:root` 中缺失的 `--sans` 变量；移除纯 `@media (scripting:enabled)` 隐藏避免严格 CSP 宿主白屏；新增对称 `openDialog`/`closeDialog` 降级消除旧 WebView 开场死锁；修复微信/受限环境下下载分享假绿勾，新增离线 `data:image/png` 高清珍藏卡弹窗长按保存兜底；修复 Canvas 2D 珍藏卡中 `kimi.svg` 变黑、长模型名/用户名越界与成就徽章压盖二维码问题；修正手机竖滑误拆卡包、封包态键盘误触（`inert`）、慢视频闪空帧以及 `<dialog>` 模态框内降级复制失效。
  - `export_cards.py`：非默认 `--preset` 自动附加 `-story`/`-poster` 后缀防同目录覆写；支持多浏览器与 Windows/Linux `--disable-gpu` 回退；单张锁定/写入异常仅记入 `failed` 并独立清理临时文件，不中断整批导出。

### 修改内容
- `install.ps1`、`install.sh`、`plugin.json`、`.claude-plugin/plugin.json`、`.claude-plugin/marketplace.json`、`README.md`、`skills/ai-wrapped/SKILL.md`、`skills/ai-wrapped/references/supported-sources.md`
- `skills/ai-wrapped/scripts/collect_chats.py`、`skills/ai-wrapped/scripts/render_wrapped.py`、`skills/ai-wrapped/scripts/export_cards.py`、`tools/subset_display.py`
- `skills/ai-wrapped/assets/report.css`、`skills/ai-wrapped/assets/report.js`、`skills/ai-wrapped/assets/fonts/wrapped-display.chars.txt`
- `tests/test_ai_wrapped.py`

### 原因与踩坑
- 面向外部用户公开发布前，组织 5 模型联合代码审计并实机排查 Windows 11 + PowerShell 5.1 环境，发现 PowerShell 5.1 `-LiteralPath` 与 `-Include` 组合会忽略筛选删空目标目录、2027 年 1 月起 `--year auto` 仅 5 条消息即切空年报、脱敏正则对英文 `password` 误杀与私钥漏放并存，以及微信/受限浏览器下载假成功与 Canvas 长模型名越界等作者本机难以暴露的问题，本次集中清零。

### 验证方式
- macOS 本机：`python3 -m unittest -q tests/test_ai_wrapped.py` **68 / 68 通过**，`node --check skills/ai-wrapped/assets/report.js`、`bash -n install.sh`、`git diff --check` 全通过。
- Windows 11 RTX 4090（中文用户名 `小宇` + PowerShell 5.1）：实测 `powershell -ExecutionPolicy Bypass -File .\install.ps1` 完整安装 **72 个文件**零丢失；Windows Python 68/68 单测全通过；Playwright `check_layout.cjs`（标准 92/92 + 全活跃 104/104 + 全视口 0 缺陷）与 `check_motion.cjs`（WebGL2/WebGL1/无GPU、8 段视频、拆包与 Canvas 下载、0 JS 报错）全通过；中文非系统盘路径 `export_cards.py` 导出 1080×1440 PNG 全通过。

## [6.10.1] - 2026-12-25

### 更新内容
- **修复 Claude「从未用过被误算为 0 封号」逻辑漏洞**：
  - 采集阶段自动识别报告年度内是否真的使用过 Claude（`claude-code` / `claude-web` / `claude` 来源或任意 `claude-*` / `anthropic` 模型），在 `claude_bans` 写入 `claude_used` 与 `claude_messages` 字段。
  - **未检测到本地 Claude 使用且无手动覆盖时**：`#models` 封号雷达改为诚实展示 **`未检测到本地 Claude 使用记录（未用过不计入 0 封号）`**，珍藏卡不再错误颁发「Claude 0 封号 · 稳如老狗」徽章；仅在真的用过 Claude 或显式检测到/手动指定封号次数时才展示封号战绩。

### 修改内容
- `skills/ai-wrapped/scripts/collect_chats.py`：`detect_claude_bans()` 统计年度内 `claude_messages` 与 `claude_used`，同步更新 `prompt-digest.md` 文案。
- `skills/ai-wrapped/scripts/render_wrapped.py`：新增 `claude_was_used()`（兼容旧版 `raw-metrics.json` 回退推断），更新 `ban_radar()` 与 `share_card()` 展示逻辑。
- `tests/test_ai_wrapped.py`：补充「未用过 Claude」与「用过 Claude 且 0 封号」双分支回归测试，版本号升至 `6.10.1`。

### 原因与踩坑
- 此前只要 `detected_incidents == 0` 就直接判为「0 封号 · 稳如老狗」，导致从未用过 Claude 的用户也被颁发“零封号战绩”。区分“没用过”和“用过且没被封”后口径彻底准确。

### 验证方式
- 本机 `python3 -m unittest -q tests/test_ai_wrapped.py` **64 / 64 通过**。

## [6.10.0] - 2026-12-25

### 更新内容
- **珍藏卡新增「下载卡片」与「分享」离线原生按钮**：
  - 在 `#share-card` 卡片下方升级为三联精简操作栏：**`下载卡片`**（香槟金主按钮）、**`分享`**（深蓝玻璃按钮）与 **`重拆`**（轻量化重播卡包按钮），静态 PNG 导出时自动隐藏。
  - **100% 纯前端离线 `1080×1440` 高清 PNG 生成引擎**：不依赖任何外链库、严守 `CSP default-src 'none'`，直接读取当前中/英文 DOM 数据、`Wrapped Display` 字体、真实品牌矢量 Logo 与 352 字节零污染 PNG 二维码（`yushu_qr.png`）在 Canvas 2D 高清绘制完整 SSR 珍藏卡并触发下载（内置 Safari SVG-taint 自动降级兜底）。
  - **渐进式一键分享**：点击「分享」优先唤起移动端/Safari 原生系统分享面板（Web Share Level 2 携带 PNG 实体图），桌面端自动写入系统剪贴板图片（`ClipboardItem` 直接粘贴发微信/X），受限 `file://` 环境无缝降级为自动保存 PNG + 复制分享文案。
- **精简开场与封面视觉**：移除开场幕布（`#intro-theater`）与封面（`#cover`）上的「直达 X 月发力期 →」跳转按钮，让开场更纯粹聚焦（无记录月报页内的跳转按钮及顶部 01–12 月份直达栏继续保留）。

### 修改内容
- `skills/ai-wrapped/assets/brand/yushu_qr.png`（替换 `yushu_qr.svg`，仅 352 bytes，彻底消除 Canvas 跨浏览器污染隐患）与 `skills/ai-wrapped/assets/lucide.svg`（新增 `i-Download`、`i-Share` 图标）。
- `skills/ai-wrapped/scripts/render_wrapped.py`、`assets/report.css`、`assets/report.js`：移除 `jump-intro` / `jump-cover`，新增 `.card-actions` 按钮栏与 `renderCollectorCardCanvas()` / `exportCollectorPngBlob()` 离线出图与分享逻辑。
- `tests/test_ai_wrapped.py`、`tests/check_motion.cjs`、`plugin.json`、`collect_chats.py`、`SKILL.md`、`README.md`、`references/spotify-design-spec.md`：更新断言并新增真实 Playwright 点击 `下载卡片` 捕获 PNG 文件的端到端验收，版本号升至 `6.10.0`。

### 原因与踩坑
- 在 `file://` 本地离线网页中直接用 `<svg><foreignObject>` 截图容易触发浏览器 Canvas 污染并丢失内嵌字体；采用纯 Canvas 2D 绘制并把默认二维码由 SVG 换为 352 字节调色板 PNG 后，所有浏览器均可稳定输出高清 1080×1440 可扫分享图。

### 验证方式
- 本机 `python3 -m unittest -q tests/test_ai_wrapped.py` **64 / 64 通过**，`node --check skills/ai-wrapped/assets/report.js` 通过。
- Windows RTX 4090 全量 `check_layout.cjs`（5 档 92/92 + 30 视口 0 缺陷）、`check_motion.cjs`（含端到端点击 `[data-card-download]` 真实下载校验）全通过，并目检纯前端 Canvas 生成的 `1080×1440` 下载图与新按钮栏截图。

## [6.9.1] - 2026-12-25

### 更新内容
- **珍藏卡内落款极简化（克制零广告感）**：去除 `#share-card` 卡内长段引导文案与卡外重复工作室署名，仅在卡片内部底栏保留极致精简的两行 **`✦ 宇数工作室 出品` / `同款扫码获得`** + 右侧 **`36×36px` 离线二维码**，所有详细领取说明收敛至扫码目标页与尾页按需点开的离线弹窗。

### 修改内容
- `skills/ai-wrapped/scripts/render_wrapped.py`、`assets/report.css`：精简 `.cc-foot.has-brand` 文案与尺寸、还原 `#share-card` 外页脚为 `年度 AI 报告` 避免同屏重复。
- `tests/test_ai_wrapped.py`、`plugin.json`、`collect_chats.py`：新增断言确保 `#share-card` 卡面不出现冗长促销文案，同步版本至 `6.9.1`。

### 原因与踩坑
- 在个人珍藏卡上同时印刷公众号回复口令与外页脚署名会导致广告字数比例偏高；精简为“出品方印记 + 极简二维码”后，转发意愿与整体质感显著提升。

### 验证方式
- 本机 `python3 -m unittest -q tests/test_ai_wrapped.py` 64/64 通过，RTX 4090 重新导出目检中英文 1080×1440 `share-card` PNG 零溢出。

## [6.9.0] - 2026-12-25

### 更新内容
- **开包动效全面重构（消除“划一下变大”跳变与二次重撕顿挫）**：
  - **1:1 镜头像素级锁定**：使用 RTX 4090 Blender 4.3.2 将主摄像机统一锁定至 `z=12.6 / 85mm`，同步输出**未裁剪 3:4 透明底卡包**（`card_pack_sealed.webp`，56 KB）与 **1.90s 60fps 撕包翻转动画**（`card_pack_open.mp4`，336 KB），二者共享完全一致的 `.pack-stage` 3:4 坐标系与 Frame 0 机位姿态，点击或划开时 **0.0px 尺寸跳变**。
  - **真物理拖拽接力 + 360° SSR 翻转辉光**：手指按下卡包时平滑稳住悬浮摇曳并随向右拉动产生真实箔片张力微倾；拖拽过阈触发开包时直接接力跳播至视频 `0.24s`（紧接撕口完成、银箔上卷掀开瞬间，彻底消灭“拉完又从左重撕一遍”的顿挫），点击则完整播放熔金激光撕口；卡片出袋后执行丝滑 360° 3D 鎏金翻转并在金色圣光渐亮瞬间无缝融为可交互 HTML 珍藏卡。
- **宇数工作室署名与二维码彻底融入 SSR 珍藏卡内部**：移除原本漂浮在卡片外部的 `.brand-strip` 独立条，将「`✦ 宇数工作室 出品 · AI WRAPPED 2026` + 公众号「小宇Boi」同款提示 + `40×40px` 离线可扫二维码」通过 1px 香槟金细线直接嵌合进 `.collector-card` 底部落款区（`--brand off` 仍无缝回落为单行极简落款），整页回归一张完整无瑕的收藏级实体卡。

### 修改内容
- `skills/ai-wrapped/assets/art/card_pack_sealed.webp`、`assets/cinema3d/card_pack_open.mp4`：RTX 4090 Blender Cycles v4 1:1 锁定透明卡包与 360° 翻转开包动画。
- `skills/ai-wrapped/scripts/render_wrapped.py`、`assets/report.css`、`assets/report.js`：将出品微码融合进 `.cc-foot.has-brand`、实测对齐撕口坐标（`left=20.3% / right=20.1% / top=24.5%`）、新增 `.pack-stage.gripped` 张力物理、`.pack-flash` 圣光交接层与拖拽接力起播逻辑。
- `tests/test_ai_wrapped.py`、`plugin.json`、`collect_chats.py`、`SKILL.md`、`README.md`、`references/spotify-design-spec.md`：更新断言检查卡内落款融合及版本号至 `6.9.0`。

### 原因与踩坑
- 此前 `card_pack_sealed.webp` 做了紧裁剪并在 CSS 中按 `58% × 61%` 居中，而 `card_pack_open.mp4` 按 `100% object-fit: cover` 铺满，导致从静态图切入视频瞬间卡包猛放大约 1.45 倍；改为同机位未裁剪 3:4 透明 WebP + 统一 3:4 `.pack-stage` 容器后，静动切换完全严丝合缝。
- 外部独立的 `.brand-strip` 破坏了珍藏卡单一完整的实体卡廓形；内嵌到 `.collector-card` 内部底栏后视觉更高级、整体感更强，且 `index.html` 总体积反而再降 124 KB。

### 验证方式
- 本机 `python3 -m unittest -q tests/test_ai_wrapped.py` **64 / 64 通过**。
- Windows RTX 4090 全量 `check_layout.cjs`（5 档 92/92 + 30 组双语视口 0 缺陷）、`check_motion.cjs`（137 处数字滚轮、8 段影片、拆包与重拆全通过），并逐帧目检未开包态、开包瞬间帧（验证 0 放大跳变）与融合落款的中英文 1080×1440 珍藏卡 PNG。

## [6.8.1] - 2026-12-25

### 更新内容
- **星光热力图升级为 7 档极光→超新星色阶（`HEATMAP_PALETTE`）**：由原本 4 档青金色扩展为 **7 档高区分度宝石色谱**（深星蓝 `#204d78` → 海蔚蓝 `#267ba8` → 冰川青 `#2fb0bd` → 极光翡翠 `#4ce0be` → 荧光青柠 `#a7f2a8` → 香槟星金 `#ffe195` → 超新星珊瑚橙 `#ff8364`），结合活跃日排名分位中点算法（相同消息量严格同色、抗 20× 极值脉冲），并同步更新图例色阶条为 7 段清晰色块。

### 修改内容
- `skills/ai-wrapped/scripts/render_wrapped.py`：新增 `HEATMAP_PALETTE`、`HEATMAP_CUTOFFS` 与 `_heatmap_tone()` 7 档分位着色逻辑。
- `skills/ai-wrapped/assets/report.css`：将 `.calendar-year i` 图例更新为 7 段阶梯色阶条。
- `tests/test_ai_wrapped.py`：更新热力图回归断言验证 7 档色阶在极值脉冲与 `n=8` 边界下全部生效。

### 原因与踩坑
- 此前 4 档青金色阶在 122 个活跃日上约 85% 日期集中在相近的 2 档青绿色里，视觉层次偏平；扩充至 7 档蓝→青→绿→青柠→金→珊瑚渐变后，日常活跃、高强度日与冲刺爆肝日的冷暖层次一眼分明。

### 验证方式
- 本机 `python3 -m unittest -q tests/test_ai_wrapped.py` 64/64 通过，并在 Windows RTX 4090 导出目检 `heatmap` 1080×1440 高清图及复核布局零溢出。

## [6.8.0] - 2026-12-25

### 更新内容
- **宇数工作室网易云式高质感裂变出品署名（方案一）**：
  - **开场电影感片头署名**：在 `#intro-theater` 底部加入低干扰电影字幕风格 `✦ 宇数工作室 出品` / `✦ Crafted by Yushu Studio`，进入正片后自动隐退。
  - **珍藏卡底栏微码（`#share-card`）**：在倒数第二页 SSR 珍藏卡正下方新增网易云风格深蓝烫金出品条（`✦ 宇数工作室 出品` + `搜公众号「小宇Boi」回复「AI年报」领同款` + `42×42px` 离线矢量可扫二维码），网页浏览与 PNG 导出分享图一致呈现。
  - **尾页离线同款 Skill 弹窗（`#ada-stinger`）**：在最后一页加入液态玻璃按钮 `✦ 宇数工作室出品 · 免费领同款 Skill` 与原生 `<dialog id="studio-modal">` 离线弹窗（大图二维码 + 一键复制公众号名/开源地址，含防双击覆写保护；静态 PNG 导出自动隐藏保持片尾纯净）。
  - **体面开关与可换码 CLI**：新增 `--brand {yushu,off}`（默认 `yushu`，`off` 彻底白标）与 `--brand-qr <本地图片>`（支持一键替换为公众号正式二维码且单份离线 Base64 嵌入，严守 `CSP default-src 'none'` 零外链）。

### 修改内容
- `skills/ai-wrapped/assets/brand/yushu_qr.svg`：1.5 KB 离线矢量二维码（默认指向 `https://github.com/yushu-ing`）。
- `skills/ai-wrapped/scripts/render_wrapped.py`、`assets/report.css`、`assets/report.js`：新增 `DEFAULT_BRAND`、`studio_modal()`、`.intro-credit`、`.brand-strip`、`.brand-qr`、`--brand` / `--brand-qr` 参数与弹窗交互逻辑。
- `tests/test_ai_wrapped.py`、`tests/check_motion.cjs`、`plugin.json`、`collect_chats.py`、`SKILL.md`、`README.md`、`references/spotify-design-spec.md`：新增 `test_v68_studio_brand_colophon_opt_out_and_custom_qr`（64 项单测）与尾页弹窗开关验证，同步版本至 `6.8.0`。

### 原因与踩坑
- 严守离线 `CSP: default-src 'none'; img-src data:` 策略，采用单份 CSS `data:image/svg+xml;base64` 嵌入二维码并在弹窗提供剪贴板一键复制，避免重复内联大体积图片与任何外网请求。
- 微调 `#share-card` 内边距与 `.compact` 阶梯尺寸，使 `.collector-card` + `.brand-strip` + `.repack-btn` 在 `320×568` iPhone SE 到 `1080×1920` 全视口保持零溢出、零重叠。

### 验证方式
- 本机单元测试：`python3 -m unittest -q tests/test_ai_wrapped.py` **64 / 64 通过**，`wrapped-display.woff2` 字形 0 缺失。
- Windows RTX 4090 全量回归：`check_layout.cjs`（5 档分辨率 92/92、18 组全景、12 组故事视口 0 缺陷）、`check_motion.cjs`（含尾页 `#studio-modal` 打开与 Esc 关闭验证）全通过，并目检开场片头、中英文珍藏卡导出 PNG、尾页胶囊与离线弹窗截图。

## [6.7.0] - 2026-12-25

### 更新内容
- **新增倒数第二页「年度个人珍藏卡（`#share-card`）」× RTX 4090 Blender Cycles 物理撕包开箱动效**：
  - **100bcards 风格星盘开包舞台 × 4090 Blender 3D 金属卡包**：使用 Windows RTX 4090 主机 Blender 4.3.2 Cycles OptiX 渲染透明底拉丝蓝金金属卡包（`card_pack_sealed.webp`，71 KB）、深邃绒蓝星海背景（`card_pack_bg.jpg`，22 KB）以及 60fps 物理撕口开包动画（`card_pack_open.mp4`，415 KB，含熔金激光撕口、银色内箔卷剥、实体卡面自袋口滑出与星尘辉光）。故事模式进入倒数第二页时，金属卡包在缓慢旋转的金色刻度星盘、双星轨与悬浮阴影中轻轻 3D 摇曳；向右滑动封口线（熔金撕口光效实时随手指延展）或轻触即可触发 60fps 撕包动画并丝滑过渡为 SSR 珍藏卡，随时可点「重拆卡包」重温；逐月全景、减少动态效果与静态 PNG 导出默认呈现已开封卡面。
  - **网易云 × Spotify 风格 SSR 个人分享卡**：汇聚年度档案编号、`SSR` + 四字母人格徽标（如 `DBPM · 白昼多模超级造物主`）与人格标签行、巨幅人机字海（`576.0万字 · 1:10.2 · 6.5 套《三体》`）与全年对话（`15,646 条 · 122 天 · 连肝 19 天`）双柱核心数据及金蓝人机能量条、真实品牌 Logo 2×2 年度四冠（年度智能体、年度 AI 模型、年度口头禅、年度常用词）、动态金属成就印记（含真实 Claude Logo 的「Claude 封号动态勋章」三档：`0` 稳如老狗 / `1–2` 高危幸存者 / `≥3` 越封越勇，叠加年度爆肝日与后台 AI 委派/凌晨追问成就）以及指针交互 3D 虹彩反光与缓慢旋转 SSR 圣光。
  - **离线得意黑字库补齐**：用 `tools/subset_display.py` 基于 `SmileySans-Oblique.ttf` 补齐新增显示字形（含 `巅` 等，共 3,412 字，0 缺字）。

### 修改内容
- `skills/ai-wrapped/assets/art/card_pack_sealed.webp`、`assets/art/card_pack_bg.jpg`、`assets/cinema3d/card_pack_open.mp4`：RTX 4090 Blender Cycles 4.3.2 渲染的透明卡包、背景图与 60fps 撕包视频。
- `skills/ai-wrapped/scripts/render_wrapped.py`、`assets/report.css`、`assets/report.js`、`scripts/export_cards.py`：新增 `share_card()`、`pack_overlay()`、`pack_dial_svg()`、`PACK_VIDEO` 单份离线嵌入、手势撕口与 3D 指针反光逻辑，并将 `share-card` 加入 `DEFAULT_CARDS` 倒数第二位（`finale` 之后、`ada-stinger` 之前）。
- `skills/ai-wrapped/assets/fonts/wrapped-display.woff2`：补全全部新增显示字符子集。
- `tests/test_ai_wrapped.py`、`tests/check_motion.cjs`、`plugin.json`、`collect_chats.py`、`README.md`、`SKILL.md`、`references/spotify-design-spec.md`：新增 `TestV67CollectorShareCard` 回归测试（总计 63 项）、Playwright 实时拆包与重拆验证，全量文档与版本号升级至 `6.7.0`。

### 原因与踩坑
- 初版 Blender 渲染在金属箔上使用了波纹程序纹理且点光源开启了 glossy 反射，导致卡包出现斑马纹与浮空白色圆斑；改用垂直拉丝糙度、平滑 B-Spline 渐变、关闭点光源 `visible_glossy` 并将卡包静止图改为 `film_transparent=True` 透明 WebP 后，卡包能无缝悬浮在金色星盘环中且无边缘接缝。
- 初版将 `520px` 宽的 `.ssr-rays` 放在 `.content` 内导致布局自检报水平溢出，且长模型名 `gemini-4-neon-xhigh` 在 9:16 竖屏下触发 `nowrap` 宽检；将 `.ssr-rays` 移至外层 `<section>`、允许 `.cc-val` 平衡折行并调整 `“` 徽章光学居中后，5 档导出与 30 组双语视口全部零缺陷通过。

### 验证方式
- 本机单元测试：`python3 -m unittest -v tests/test_ai_wrapped.py` **63 / 63 全部通过**，`node --check skills/ai-wrapped/assets/report.js` 与 `wrapped-display.woff2` 字形覆检（0 缺字）通过。
- Windows RTX 4090 全量浏览器与视觉回归：`check_layout.cjs`（5 档分辨率 92/92 静态导出、18 组双语全景、12 组双语故事视口 0 缺陷）、`check_motion.cjs`（137 处数字滚轮、8 段实拍/3D 影片含 `card_pack_open.mp4` 拆包与重拆卡包、7 种方向转场、WebGL2/WebGL1/无 GPU 降级、零报错零外链）全部通过，并目检 1080×1440 中英文 `share-card` 导出图与悬浮卡包舞台截图。

## [6.6.0] - 2026-12-25

### 更新内容
- **四模型红队极限审计与全链路零缺陷加固（GPT-6.3 Astra Max + Claude Opus 5.5 High + GPT-6.2 Sol Max + Gemini 4 Neon XHigh）**：
  - **高危密钥/隐私脱敏加固**：修复 Python 3 Unicode `\b` 在中文字符后失效导致紧贴中文的 API Key（如 `api为gsk_...`、`密钥是sk-...`）漏脱敏的 P0 漏洞；默认强制脱敏 URL 授权参数（`tempkey=` 等）与明文密码短语，`--redact-pii` 补齐 `user@host` 终端提示符与 `users-*` 路径段，并在写盘前增加递归兜底扫描。
  - **数据采集精确归因升级**：
    - **Codex 分叉回放去重 + 同 ID 合并**：按祖先深度优先全局去重 2,377 条分叉回放消息，同 `native_id` 多文件合并补回独有轮次，并兼容新版 `## My request:` 恢复 219 条真人提问。
    - **T3 纯后台运行助手回复剥离**：单次只读扫描 `orchestration_v2_projection_runs` 与 `messages`，无标题时照常执行归因，剥离 4,195 条纯后台/定时运行助手输出（141.5 万字）且保留完整全文 SHA-1 指纹防前缀碰撞。
    - **多端噪音彻底清零**：Kimi Code 补全 `context.append_loop_event` 恢复 460 条助手回复与 `inputOther`/`meta.model` 字典；Pi Agent 去除 363 条纯空白回复；过滤 QClaw `[OpenClaw heartbeat poll]` 幽灵应用与 WorkBuddy `error`/`skipRun`、`<user_query>`、`<long_text_quote>`、`<send_user_message_question_reply>`、`<in-app-browser-context>`、`<image>` 等包装标签。
    - **行为指标与榜单校准**：人格雷达图改为绘制各维度胜出极真实强度（修复白昼主力 `D` 轴坍缩至中心点的问题）并新增四角顶点极标；跨月最长会话严格按自然月切片；`mixtape` 改按用户轮数严格降序并降权 `Unidentified` 占位标题；项目身份以规范化完整路径建键避免同名目录伪造重逢；中文分词先按虚词切段并排除用户名与停用词。
  - **视觉、前端交互与安全导出加固**：
    - 「字海回响」消除消息数旁误导性占比重复、对齐三体分项之和与千分位格式；`apps` / `models` 亚军占比条改为相对第一名归一化；`.brand.initial` 改为圆角液态玻璃方徽；`clock` 楼群补上「逐月夜间消息 / 01–12 月」标注；`heatmap` 补上「周一至周日」图例并保证最大值恒为金色；静态导出隐藏 `#opening` 正面角标；环比 0% 改显示「环比持平」。
    - 修复故事模式触屏在 `.flip-card` / `.string` 转移指针捕获时子元素冒泡 `lostpointercapture` 立即取消拖动的 Bug、慢拖 `suppressClick` 过早解锁、新闻返回第一拍遗留 `12px` 字号缓存、旧浏览器 `matchMedia` 监听与视频解密失败兜底；修复 `.echo-stack` 双重入场动画并加深绿/琥珀徽章对比度至 WCAG AA。
    - 修复 `export_cards.py` 跟随目标 PNG 符号链接覆写目录外文件的 P0 风险、移除 Linux 静默 `--no-sandbox`、修复 Windows 不存在文件 8.3 短路径与非 ASCII 临时目录回退、升级 `has_picture()` 校验 `IEND` 并真实还原 PNG 五种滤波扫描线。
    - 修复 `install.sh` / `install.ps1` 仅判相等未判双向祖先包含可能误删仓库目录的 P0 漏洞，并加入分阶段原子替换与 `--project ""` 校验。

### 修改内容
- `skills/ai-wrapped/scripts/collect_chats.py`（`6.6.0`）：升级 `SECRET_PATTERNS`/`PII_PATTERNS`、`_scrub_nested_secrets()`、`clean_user_text()`、Codex 分叉去重与同 ID 合并、Kimi `context.append_loop_event`、T3 纯后台 run 助手剥离、Pi/WorkBuddy/OpenCode 清理、分词去噪、`compute_personality()`、`project_key_from_cwd()`、跨月切片与 `mixtape_top10` 排序。
- `skills/ai-wrapped/scripts/render_wrapped.py`、`assets/report.css`、`assets/report.js`、`assets/chronicle-2026.json`：视觉与交互全项修缮、`_md_esc` 与 Markdown 占比修复、`MODEL_LABEL` 扩展与 `6.6.0` 版本对齐。
- `skills/ai-wrapped/scripts/export_cards.py`、`install.sh`、`install.ps1`：安全边界、PNG 扫描线解码、Windows 路径与安装器防自删加固。
- `tests/test_ai_wrapped.py`、`plugin.json`、`README.md`、`SKILL.md`、`references/spotify-design-spec.md`：新增 7 项回归测试（总计 62 项），全量文档与元数据版本同步至 `6.6.0`。

### 原因与踩坑
- 此前 `SECRET_PATTERNS` 使用 `\b` 包裹 ASCII 密钥前缀，在 Python 3 Unicode 正则里汉字属于 `\w`，导致中文紧邻密钥（`api为gsk_...`）完全逃逸脱敏；统一改用 ASCII 负向环视 `(?<![A-Za-z0-9_])` 后彻底封堵，并在写盘前追加递归复扫。
- 实测发现 280 份压缩 Codex 分叉日志重放了 2,377 条祖先消息且改写了外层时间戳，同时 T3 混合线程中后台通知与定时任务产生了 4,195 条无真人提问的助手回复；两项根治后真实 2026 数据从 16,985 条精准收敛至 15,646 条，8 款软件净化为 7 款真实使用软件，高光与关键词彻底摆脱噪音。
- 在 4090 运行 `export_cards.py` 导出 `month-04` 配图卡时，`credit_news_image()` 需要随脚本同步 `assets/news/NOTICE.txt`，已同步并确认全部 17 张卡片无损写入版权块。

### 验证方式
- 本机单元测试：`python3 -m unittest -v tests/test_ai_wrapped.py` **62 / 62 全部通过**，`node --check report.js`、`bash -n install.sh` 通过。
- 全文件零泄漏复扫：`raw-metrics.json`、`prompt-digest.md`、`editorial.json`、`index.html`、`wrapped-summary.md` 对 `gsk_`、`tempkey=`、明文密码、邮箱、主机名、`user_query`、`新智元`、Markdown `&amp;` 全部 **0 命中**。
- Windows RTX 4090 全量浏览器回归：`check_layout.cjs`（5 档分辨率 90/90 静态导出、18 组双语全景、12 组双语故事视口 0 缺陷）与 `check_motion.cjs`（134 处数字滚轮、7 段实拍/3D 影片、WebGL2/WebGL1/无 GPU、触屏/滚轮/鲸鱼娘推屏、零报错零外链）全部通过，并在 4090 导出目检 17 张 1080 × 1440 高清卡片。

## [6.5.1] - 2026-12-24

### 更新内容
- **热力图色阶升级为抗极值分位数算法**：当全年活跃天数 ≥ 8 天时，按非零活跃日 `P25 / P60 / P88` 分位数映射四档色阶，避免单月爆肝峰值（如 12 月冲刺）把其余月份压成一片平色。
- **新增海外系统时区偏移预警（`timezone_warning`）**：当未显式传入 `--tz` 且系统时区相对 `UTC+8` 偏移 ≥ 6 小时（例如中文用户电脑因外区账号设为美西 `PST`）、同时中文提示词与本地夜间占比反常偏高时，在 `raw-metrics.json` 写出明确预警提示改用 `--tz Asia/Shanghai`，并写入 `SKILL.md` 规范。

### 修改内容
- `skills/ai-wrapped/scripts/render_wrapped.py`：`render_heatmap_svg()` 改用活跃日分位数四档色阶（样本不足 8 天平滑回退 `sqrt(value / max)`）。
- `skills/ai-wrapped/scripts/collect_chats.py` & `skills/ai-wrapped/SKILL.md`：增加 `timezone_warning` 检测与中文用户海外时区提示。
- `tests/test_ai_wrapped.py`：新增 20× 极值脉冲下热力图仍呈现完整四档色阶的回归断言。

### 原因与踩坑
- 实测用户 Mac mini 系统时区为 `PST (UTC-8)`，与北京时间相差 16 小时，导致 7–11 月北京时间周一上午对话全部落入热力图「周日」行（而真实周六 2 天、周日 0 天），同时把 3% 夜间活跃的白昼主力（`DBPM`）误判为 51% 夜间活跃的夜猫子（`NBPM`）；改用 `--tz Asia/Shanghai` 并叠加分位数色阶后，热力图周末留白、昼夜节律与色阶层次全部恢复真实。

### 验证方式
- 本机单元测试：`python3 -m unittest -q tests/test_ai_wrapped.py` 55 / 55 通过。
- Windows RTX 4090：`check_layout.cjs` 全视口验证通过，导出并目检 `heatmap`、`clock`、`persona` 等 1080 × 1440 高清卡片。

## [6.5.0] - 2026-12-24

### 更新内容
- **三模型并行深度审计与全链路人机归因净化（GPT-6.3 Astra + Claude Opus 5.5 + Gemini 4 Neon）**：
  - 彻底剥离技能注入、系统上下文、代理互发提示与后台自动任务对「字海回响」和个人行为指标的污染：实测本机 2026 年数据净化后，人类真实输入字数从 `1,558,464` 字校准为 `594,242` 字（剔除 `1,234.8 万` 字技能/代理注入），同时补回被截断的 Antigravity 全文与 Kimi 回复使 AI 回复升至 `6,618,322` 字（人机回响比 `1 : 11.1`），并独立统计 `590` 场委派子代理与 `582` 次定时自动任务。
  - **新增 4 大客户端 / 导出源完整支持**：本机自动扫描新增 **WorkBuddy / CodeBuddy**（联合读取 `workbuddy.db` 标题与过滤后台自动化）、**MiniMax Code**（只读查询新版 `local_runtime_message_rows` + `local_runtime_token_usage`）、独立 **QClaw**（`~/.qclaw/agents`），网页导入新增 **Meta Muse / Meta AI** 官方 `.zip`（支持 `manifest.json` 索引、`.txt` 回退与 Latin-1/UTF-8 乱码修复）。
  - **显示字体子集全量重建**：基于本机 `SmileySans-Oblique.ttf` v2.0.1 重建 `wrapped-display.woff2`（403 KB，3,411 字形），补齐此前缺失的 5 个仓库展示字（`忒`、`撼`、`氚`、`蹬`、`↖`）、方向箭头区及扩展科技热词字形，零缺字。

### 修改内容
- `skills/ai-wrapped/scripts/collect_chats.py`（`6.5.0`）：
  - `clean_user_text()` 改为**先判源后解包**，新增属性容错 XML 剥离，彻底过滤 `<skill>`、`<skill-loaded>`、`<codex_internal_context>`、`<task-notification>`、`<system-reminder data-role="...">`、`<identity_context>`、`<conversation_history_summary>`、`<appshot>`、T3 代理消息前缀与重启/PR 通知，同时不再误杀真人角色扮演提问。
  - `collect_codex` 改为按原生 `meta.id` 建键（修复 102 组父子共享 `session_id` 导致子代理覆盖真人主会话 Bug），利用 `internal_chat_message_metadata_passthrough` 块级 `provenance` 精准过滤注入块，并对缺失 `zstd` 给出 `skipped_zst_files` 显式告警（同时支持 Py3.14 `compression.zstd`、Windows `zstd.exe` 与 `CREATE_NO_WINDOW`）。
  - `collect_antigravity` 确定性识别 126 个原生子代理（`step_index=0` `SYSTEM_MESSAGE` `sender=<parent_uuid>`）、从 `transcript_full.jsonl` 回读被截断的 `PLANNER_RESPONSE` 全文并跳过 `CANCELED` 回复。
  - `collect_kimi_code` 启用原生 `origin.kind` 剔除 92% 非真人输入，从 `agent.message.appended` 按 `messageId` 去重还原助手回复，并补扫未入索引会话与 `~/.kimi/sessions`。
  - `collect_t3_context()` 通过 `payload_json.nativeThreadRef.nativeId` 修复标题关联，读取 `orchestration_v2_projection_messages` 消息级 `createdBy` 区分混合线程内真人追问与代理代发，分离 `scheduled_tasks`。
  - 修复 `collect_claude_code` 子代理文件覆盖与 `isSidechain` 误伤主会话、`collect_pi_style_jsonl` 运算符优先级与 `modelId`/`modelroute`、`collect_opencode` 跨平台路径与 `parent_id`、DeepSeek `fragments` 架构、ChatGPT 分片/隐藏节点与 `current_node` 主分支、中文 Gemini Takeout `我的活动记录.json`、`file_matches_year_hint` 跨年 UTC±1 天边界、`open_sqlite_ro` URI 编码、Windows UTF-8 控制台输出，以及 `detect_claude_bans` 疑问句/引号/其他平台/申诉分句误报漏报。
- `skills/ai-wrapped/scripts/render_wrapped.py`、`assets/report.css`、`assets/report.js`、`assets/chronicle-2026.json`：
  - 将 2026 第 16 飞 `#starship` 实拍限定仅在 2026 报告展示；全页统一 `char_split()` 字符总计口径与旧数据 `assistant_messages` 回退；优化 `word-duel` 极端比例（≥100× 千分位、<1× 反转文案、`<0.1%` 占比、非零条 `min-width: 6px`、去回弹过冲与净化脚注）；修复 `ALL-TIME` 与空报告 Markdown 标题及安全转义、`MODEL_LABEL` 优先防版本号被滚轮拆散、`merge_editorial` 类型防御。
  - 修复移动端全景模式地址栏收起导致的高度跳变、故事模式触屏在 `.flip-card`/`.string` 上滑动死区、`.word-duel.compact h2` 选择器、`mixed` 飞行徽章改为琥珀金区分上线蓝、Windows DirectWrite 下热力图月标与英文新闻标题微距重叠、Base64 视频解码后释放内存、长按方向键节流与 `dpr` 监听。
  - 校准 `chronicle-2026.json` 静态归档日期表达（「今日」→「12 月 24 日」）、统一 F12/F13 助推器失利用词与 10/11 月英文准确性。
- `skills/ai-wrapped/scripts/export_cards.py`、`tools/subset_display.py`、`install.sh`、`install.ps1`：
  - 修复 Windows 中文用户名 `--user-data-dir`（8.3 短路径）、绝对路径解析、`WinError 32` 清理容错、UTF-8 控制台输出、`--virtual-time-budget=3000`、Linux `--no-sandbox` 自动重试与 `<template>` 配图归属隔离。
  - `install.sh` / `install.ps1` 排除 `__pycache__`、增加同路径防自删、参数校验、PowerShell Junction 联接与新客户端目标。
- `tests/test_ai_wrapped.py` 与全部文档（`plugin.json`、`README.md`、`SKILL.md`、`references/*`）：新增 9 项覆盖上述所有修复与新解析器的单元测试（合计 55 项），文档与版本号全面对齐至 `6.5.0`。

### 原因与踩坑
- 实测发现 WorkBuddy AI 在每轮用户输入中注入 `<system-reminder data-role="user-context">` 与 `<identity_context>`，原正则因未兼容标签属性导致 9 月单月多计 46 万余字；改为属性容错正则并补充 `<conversation_history_summary>` 与 Codex `<appshot>` 后彻底净化。
- 在 Windows RTX 4090 上实跑 Playwright 与 `export_cards.py` 额外暴露三处仅在 Windows 出现的真实坑：Chrome 拒收中文用户名的 `--user-data-dir`、相对 `--out` 路径导致 `--screenshot` 写入失败、以及微软雅黑/DirectWrite 字体度量使热力图顶部标签越界 2.2px 与英文新闻 H2 触碰印章 1.2px；全部当场定位修复并通过双平台验证。

### 验证方式
- 本机单元测试：`python3 -m unittest -v tests/test_ai_wrapped.py` **55 / 55 全部通过**。
- Windows RTX 4090 全量浏览器回归：`check_layout.cjs`（5 档分辨率 90/90 静态导出、9 种双语全景宽度、6 种双语故事视口全 0 缺陷）与 `check_motion.cjs`（140 处数字滚轮、7 段实拍/3D 影片流畅播放、WebGL2/WebGL1/无 GPU 回退、鲸鱼娘手掌对齐与零外链零报错）全部通过。
- RTX 4090 实跑 `export_cards.py` 成功导出并拉回目检 12 张 1080 × 1440 高清分享卡（含净化后 `word-duel`、`month-04/05`、`news-09/11`、`starship`、`models`、`finale`）。

## [6.4.0] - 2026-12-24

### 更新内容
- **星舰实拍页（`#starship`）全面升级为 2026 年 12 月 21–22 日第 16 飞当月真实双回收实拍**：彻底替换此前沿用的早期资料片，剪辑为三段式无水印纯净 3:4 竖屏循环（12.21 Booster 23 塔臂回收 + 12.22 Ship 43 翻转入塔 + 12.22 仰拍筷子夹持特写），配套更新静态高清海报帧与双语文案「双筷子接住星舰」。
- **全年 5 个星舰飞行月逐月挂上「失利 / 成功」状态标注条**，一滑到底就能看见全年从屡败到双回收的完整弧线：
  - **05 月（F12）**：`05.22 星舰 F12 · 助推器失利`（红标 · 飞船溅落，助推器返航硬着陆损毁）
  - **07 月（F13）**：`07.24 星舰 F13 · 助推器失败`（红标 · 释放 20 颗星链，助推器着陆点火失利损毁）
  - **09 月（F14）**：`09.28 星舰 F14 · 首次入轨成功`（绿标 · 与 09.24 QClaw 停运回响并排折叠堆叠呈现）
  - **11 月（F15）**：`11.13–14 星舰 F15 · 助推器中止 / 飞船首接`（蓝标 · 助推器放弃返塔，14 日筷子首次夹住二级飞船）
  - **12 月（F16）**：首条角标升级 `F16 双回收`，全文页与 Markdown 补齐 `12.21–22 星舰 F16 · 双回收大成功` 绿标，紧接最新 12 月双回收实拍页与星舰飞行志。

### 修改内容
- 替换 `skills/ai-wrapped/assets/cinema3d/starship_catch_loop.mp4`（540×720、30fps、9.4s、900 KB）与 `skills/ai-wrapped/assets/art/starship_catch.jpg`（1080×1440、79 KB）为 2026 年 12 月第 16 飞当月无水印双回收实拍。
- `skills/ai-wrapped/assets/chronicle-2026.json` & `references/chronicle-2026.md`：为 05 / 07 / 09 / 11 / 12 月新增结构化双语 `flight` 状态字段（`status: fail | mixed | ok`），更新第 16 飞影像说明。
- `skills/ai-wrapped/scripts/render_wrapped.py` & `assets/report.css`：扩展 `issue_echo()` 与 `.echo-stack` 同时支持 `flight-strip` 红/蓝/绿三态胶囊与多条紧凑堆叠；更新 `starship_card()` 与页脚署名至 2026.12.21–22 第 16 飞实拍；版本号升至 `6.4.0`。
- `tests/test_ai_wrapped.py` & `plugin.json`：新增 `test_monthly_starship_status_badges_and_flight_16_footage_copy` 单测，版本同步至 `6.4.0`。

### 原因与踩坑
- 原 `#starship` 实拍仍沿用更早飞次的助推器单回收资料片，与 12 月第 16 飞双回收正文脱节；实拍替换时通过居中 3:4 裁切彻底移除源视频四角台标与底部遥测栏，确保视觉纯净且满足 `check_motion.cjs` 的 `540×720` 严格尺寸校验。
- 12 月首条角标初稿「星舰 F16 · 双回收大成功」在 `390×844` 故事第 1 拍触发 `.event-line` 单行超宽，精简为 `F16 双回收` / `F16 Catch` 后全视口零冲突通过。

### 验证方式
- `python3 -m unittest -v tests/test_ai_wrapped.py` 46 / 46 全部通过。
- Chrome Playwright `tests/check_layout.cjs`（5 档分辨率 90/90 静态导出、9 种全景宽度、6 种双语故事视口）与 `tests/check_motion.cjs`（134 处数字滚轮、7 段实拍/3D 影片流畅播放与像素帧变校验、零外链零报错）全部通过。
- 导出并目检 05 / 07 / 09 / 11 / 12 月与新 `#starship` 共 6 张 1080 × 1440 高清海报。

## [6.3.0] - 2026-12-24

### 更新内容
- **新增「短命项目跨月回响」（`echo-strip`）提示条**，在对应月份用前后呼应的方式记录 2026 年迅速起落、上线数月便停运的标志性 AI 产品：
  - **腾讯 QClaw 完整三幕回响**：**03 月**埋下伏笔（`03.10 顺风上线` · 腾讯趁龙虾热推出微信本地助手 QClaw）→ **09 月**前情回响（`09.24 前情回响 · 03 月` · 刚满半年官宣停运、停注并迁移 WorkBuddy）→ **12 月**终局落地（`12.24 正式停服 · 呼应 03 月` · 前面 3 月上线的腾讯 QClaw 今日停止运营，全程仅活 9 个月）。
  - **同步收录另外两起 2026 高反差停服切片**：**04 月** `04.26 突然关停`（OpenAI 因算力成本下线 Sora 网页与 App）与 **08 月** `08.09 短命谢幕`（ChatGPT Atlas 独立浏览器正式停服，上线不足 10 个月）。

### 修改内容
- `skills/ai-wrapped/assets/chronicle-2026.json`：为 03 / 04 / 08 / 09 / 12 月新增结构化双语 `echo` 字段（`kind: launch | sunset`，含 `badge` 与 `text`），并同步校准当期日期范围。
- `skills/ai-wrapped/scripts/render_wrapped.py`：新增 `issue_echo()`，统一渲染至无记录月阅读页、有记录月两段式新闻页（第 2 拍现身）、阅读全文页与 `wrapped-summary.md`；将 `QClaw`、`WorkBuddy`、`ChatGPT Atlas` 加入 `MODEL_LABEL` 防断行，版本号升至 `6.3.0`。
- `skills/ai-wrapped/assets/report.css`：新增浅色阅读页（钴蓝上线标 / 绒红停服标）与深色新闻舞台（磨砂玻璃胶囊条）样式，并在 `.news-stage:has(.echo-strip) .events` 解除 `min-height: 0` 压缩以防止手机高竖屏碰撞。
- `skills/ai-wrapped/references/chronicle-2026.md`、`README.md`、`plugin.json` 与 `tests/test_ai_wrapped.py`：补齐核对口径与单测 `test_short_lived_project_callbacks_across_months`。

### 原因与踩坑
- 首次接入 `.echo-strip` 后，Chrome 布局检验在 `320×850`–`430×932` 竖屏捕获 `news-09` 的 `SPAN.ui` 与 `MARK.hl` 碰撞：根因是 `.events` 的 `min-height: 0` 与 `.event` 的 `flex: 1 0 auto` 导致第二张卡片向下溢出触及 `.echo-strip` 却未触发外层 `scrollHeight` 检测；改为 `.news-stage:has(.echo-strip) .events { min-height: auto; gap: 12px }` 后全部 90/90 导出及双语视口零冲突通过。

### 验证方式
- `python3 -m unittest -v tests/test_ai_wrapped.py` 45 / 45 全部通过。
- Chrome Playwright `tests/check_layout.cjs`（5 档分辨率 90/90 静态导出、9 种全景宽度、6 种双语故事视口）与 `tests/check_motion.cjs` 全部通过，零错误零外链，敏感词检出 0 次。
- 导出并目检 03 / 04 / 08 / 09 / 12 月共 5 张 1080 × 1440 高清回响海报。

## [6.2.0] - 2026-12-24

### 更新内容
- **全年科技月报升级为「多领域全球 2026 硬核爆点全集」**，打破单一航天主线，覆盖深空、芯片、机器人、量子、核聚变、消费硬件与游戏文化：
  - **01 月**：Intel 18A 2nm 级 Panther Lake 反击、DeepMind AlphaGenome 登《Nature》 + OpenClaw 破壳。
  - **02 月**：马年央视春晚宇树人形机器人《武BOT》3 米弹射空翻刷爆全球 + 全民「养龙虾」与 Claude Opus 4.6。
  - **03 月**：苹果突发 $599 A18 Pro MacBook Neo + NVIDIA GTC 发布 Vera Rubin 整机柜平台 + Hermes Agent。
  - **04 月**：**NASA 阿尔忒弥斯 2 号人类时隔 54 年重返月球轨道**，并配入 **2026.04.06 猎户座月球背面「地球落下」NASA 公共领域实拍原图**（`art002e021219`，零版权限制）。
  - **05 月**：中国中科大「九章四号」8,176 模式光量子计算机登顶《Nature》 + Antigravity 2.0 + 星舰第 12 飞。
  - **06 月**：WWDC Siri AI 跨应用接力 + Token 算力商品化 + Claude Sonnet 5。
  - **07 月**：Claude Opus 5 百万上下文 + **ASML×Intel High-NA EUV 光刻量产 & 橡树岭量子超算攻克核聚变氚提取**。
  - **09 月**：**等了十年！苹果发布史上首款折叠屏 iPhone Duo（9 月 9 日）** + GPT-6 Astra 超级发布月。
  - **10 月**：722 份 AI 数学手稿「Mathocalypse」 + **AI 数据中心扫空 HBM4 引发全球「RAMageddon」内存涨价潮**。
  - **11 月**：**等了 13 年！《GTA VI》全球发售（11 月 19 日）× Gemini 4 Neon「哈基米」翻盘** + 广义黎曼猜想 Lean 4 证明稿。
  - **12 月**：星舰第 16 飞双筷子回收压轴 + **《Science》评 AI 数学研究为 2026 年度头号突破**（同时完整保留独立星舰实拍与 5 飞飞行志）。

### 修改内容
- 新增 `skills/ai-wrapped/assets/news/news_04.jpg`（NASA Artemis II `art002e021219` Public Domain 实拍原图），并在 `NEWS_PHOTOS`、`NEWS_CAPTIONS`、`assets/news/NOTICE.txt` 与 `references/chronicle-2026.md` 补齐图注与公共领域归档说明。
- 新增 5 枚官方品牌矢量图标（`apple.svg`、`intel.svg`、`nasa.svg`、`nvidia.svg`、`rockstar.svg`，来自 `simple-icons` CC0 1.0 Public Domain）并注册至 `render_wrapped.py` `BRANDS` 与 `assets/logos/LICENSE`。
- `report.css`：为 `news_04.jpg` 增加 16:9 纯黑深空比例，并将无图品牌大标样式收窄至仅作用于 06 月。
- 同步更新 `tests/test_ai_wrapped.py` 与 `tests/check_layout.cjs` 覆盖新增爆点、5 张实图比例与双语校验。

### 原因与踩坑
- 旧版下半年 7/9/11/12 四个活跃月的新闻页大量重复 SpaceX 星舰，与独立星舰实拍及 5 飞飞行志重叠度过高；重构后星舰保留 5 飞完整战绩与 12 月双回收压轴，其余月份腾给全球最具讨论度的非马斯克科技核爆，并借助 NASA Public Domain 实拍补齐 4 月真图。

### 验证方式
- `python3 -m unittest -v tests/test_ai_wrapped.py` 全部 44 项单测通过。
- Chrome Playwright `tests/check_layout.cjs`（90/90 全分辨率导出、9 种全景宽度、6 种双语故事视口）与 `tests/check_motion.cjs` 全部零错误通过。
- 重新生成 36 页离线年报并目检新版 02/03/04/05/07/09/10/11 月新闻海报。

## [6.1.0] - 2026-12-24

### 更新内容
- 新增独立章节 **「字海回响」（`word-duel`）**，位于年度总览之后：超大得意黑滚轮数字正面对比**你输出的字数**与**AI 回复的字数**、自动计算回复放大倍数（如 `你发 1 字，AI 回 3.4 字`）、展示金蓝双色 GPU 发光能量对比条，并按总量自动换算为《三体》全集 / 长篇小说 / 深度长文与 A4 纸页数现实尺度。

### 修改内容
- `collect_chats.py`：在 `totals` 与各自然月统计中新增一等字段 `assistant_chars`，完整记录 AI 回复字符数；`SCRIPT_VERSION` 升至 `6.1.0`。
- `render_wrapped.py`：新增 `char_split()`（兼容不含 `assistant_chars` 的历史快照，自动回退 `total_chars - user_chars`）与 `word_duel_card()`，接入 `push-left` 水平左推转场与 `wrapped-summary.md` 字数对决汇总行。
- `report.css`：新增 `.word-duel` 网易云午夜钴蓝主题、超大香槟金/冰川蓝滚轮数字、`@keyframes openX` 纯 GPU 双色能量条与移动端紧凑自适应样式。
- `export_cards.py`、`plugin.json`、`README.md`：将 `word-duel` 加入默认核心分享卡 `DEFAULT_CARDS`，版本升至 `6.1.0`。
- `tests/test_ai_wrapped.py`、`tests/check_layout.cjs`、`tests/check_motion.cjs`：新增 `test_word_duel_card_counts_ratios_and_scales` 单测并将 `word-duel` 纳入全部视口排版、133 处滚轮数字与双色能量条动效校验。

### 原因与踩坑
- 历史 `raw-metrics.json` 仅记录 `user_chars` 与 `total_chars`；因为采集器每条消息均严格归类为 `user` 或 `assistant`，新增 `assistant_chars` 字段的同时通过 `total_chars - user_chars` 兼容旧快照，无需重新采集即可直接生成震撼字数对决页。

### 验证方式
- `python3 -m unittest -v tests/test_ai_wrapped.py` 全部 44 项单测通过（含零数据安全态、旧快照回退及三档文学尺度换算）。
- Chrome Playwright `tests/check_layout.cjs` 全量 90/90 导出组合、9 种全景宽度、6 种双语故事视口与交互流程零重叠零裁切通过。
- Chrome Playwright `tests/check_motion.cjs` 全部通过（23 页 133 处数字滚轮、7 种转场、双色能量条 `openX` 动效、7 段影片、零脚本错误、零外链请求）。
- 重新生成 36 页离线年报并导出目检中英文 `04-word-duel.png`。

## [6.0.0] - 2026-12-23

### 更新内容
- 网页默认中文，工具栏、`--lang` 和 `?lang=` 支持整份报告切换中英文。原话、署名和项目名保留原文。缺少英文编辑稿时，根据本地统计生成英文概述。
- 保留十二个月份入口。2026 年无记录的月份直接读当月新闻，有记录的月份先看个人海报，再进入独立新闻页。七月至十二月的双条新闻按滑动次序展开，可反向收起或就地阅读全文。全景和导出同时展示两条。每条都突出月份、日期、品牌和黄色重点。
- 故事改用横推、上推、鲸鱼娘推屏、品牌标志展开、立体摆入、星际穿行和光圈揭幕七种转场，移除方块过渡。新增星舰飞行志的轨道光弧与年度之最的液态玻璃金环，保留星舰发射与助推器回收实拍。七段影片共用九处播放位置，离屏暂停。

### 修改内容
- 手机热力图改为上下半年两排，放大月历、星轨、逐日消息曲线和时段图。个人月卡只留一条高光，深聊歌单单行显示，长手记保存在 Markdown。新闻全文精简为两段。导出器新增 `--cards news`，支持单独导出双条版和全文。
- 一月使用 OpenClaw Foundation 的深色项目横幅（项目 MIT），二月使用 OpenAI 的 Codex CLI 后续版本终端截图（项目 Apache-2.0），三月使用 Nous Research 的 Hermes Agent 像素横幅（项目 MIT）。五月采用 Steve Jurvetson 拍摄的《SpaceX Starship ignition during IFT-5》（CC BY 2.0），图注明示第 5 飞，正文讲述第 12 飞。四月和六月以品牌标志和标题排版。原图出处与许可见[新闻配图说明](skills/ai-wrapped/assets/news/NOTICE.txt)，署名随网页与相应 PNG 保存。
- 八月鲸鱼娘原设为上善无形，女仆鲸鱼娘二创为 ZipZipPipe（CC BY-NC-SA 4.0）。四帧奔跑精灵来自非官方[蓝色大肥鱼档案馆](https://fisharchive.cc/)与 [EDMOK/fishrunning](https://github.com/EDMOK/fishrunning/blob/github-public/ASSET-LICENSE.md)。上游 MIT 代码许可不涵盖运行时图片。精灵用于本地演示，公开分发前需另行确认授权，或用 `--no-mascot` 生成普通横推版。详见[角色署名](skills/ai-wrapped/assets/art/whale-NOTICE.txt)。

### 原因与踩坑
- 全年热力图挤在一行时手机难以辨认。按半年重新对齐周一，依据首日和天数计算列数，覆盖下半年需 28 列的年份。配图按原始比例排版，避免横幅和终端截图的文字被裁掉。
- 反向翻页、途中拖动和语言切换需保留当前新闻的阅读位置。让两条报道与全文共用页码，切换后重新测量文字。鲸鱼娘和旧页沿同一轨迹移动，中断时一并清理。
- 飞行志分开统计发射与返航。五次发射中，第 12、13、15 飞的助推器返航失利或中止，第 14 飞按计划溅落，第 16 飞完成双回收。数学报道标明手稿范围与核验阶段，刊期、实际事件日期和资料图片分开说明。

### 验证方式
- `python3 -m unittest discover -s tests -v` 通过 43 项。真实快照与五组合成输入通过 `tests/check_layout.cjs` 的 2,240 个静态组合，每组另查双语九种全景和六种故事视口。模拟 60 Hz 和 120 Hz 时间戳只用于验证动画时长。
- 真实快照与完整合成样本均通过 Chrome 的 `tests/check_motion.cjs`。检查 WebGL2、WebGL1、无 GPU 回退、减少动态效果、滚轮与触摸、七种转场、双条新闻正反向阅读、数字滚动、影片画面和离屏暂停。未发现脚本错误或外部请求。
- 重建 35 页离线报告，核对输入校验和，导出并目检 88 张 1080 × 1440 双语 PNG，复核八张配图卡的版权元数据。从暂存区独立安装到含中文与空格的路径，用 `python3 -S` 重建的 HTML 和 Markdown 逐字节一致。另测英语默认值、网址切换、无影片和无精灵选项、9:16 英文全文与 4:3 中文静帧。

## [5.0.0] - 2026-12-23

### 更新内容
- 保留十二个独立自然月。2026 年无聊天记录的月份展示双语科技新闻，有记录的月份展示个人海报与可展开的当月新闻。开场和封面能直达首个活跃月。个人海报和新闻网页各有六种版式，上半年新闻各配一张主题图。刊期、事件日期与报道出处分开记录。
- 引入离线得意黑子集、品牌图标、逐位滚动数字、动态曲线、热力图与四维雷达。新增星舰实拍页、模型榜、年度之最和 2026 年专属 GPT-Ada 邀请预览彩蛋。完整样本共 28 页。
- 故事模式可用双轴滚轮、触控板、触摸、鼠标拖动或键盘翻页。WebGL 星空随指针、章节和海报配色变化，五种转场支持中途打断。静态导出和减少动态效果直接显示终值。

### 修改内容
- 采集器按年份、时区、来源与采集截止时刻筛选 Claude 账号停用线索，按首条起 72 小时聚类。可用 `--claude-bans` 指定实际总数。网页仅呈现疑似次数与日期，不展示检测证据摘录。
- 更新渲染器、样式与浏览器脚本。五段影片按需生成 Blob URL，在七个位置播放。开场地平线、黑胶分别与封面、搭档榜共用，离屏停播。星舰保留提供的 SpaceX 资料片和静帧。
- 导出器按实际章节选择卡片，支持 `--lang zh|en` 与 `--edition full`。中英文共用同一份新闻配图。编辑稿可替换或关闭指定月新闻，其他年份默认不载入 2026 事件。补充字体构建脚本、授权文本、合成测试数据和双语编辑指南。

### 原因与踩坑
- 无记录的月份不代表用户没有使用 AI。单独展示当月行业事件并标明本地资料缺口，既能顺读全年，也能直接进入个人故事。刊期与发布日、预印本与学界认定、配图与实拍分别表述。
- 仅检查播放进度会漏掉被遮挡的影片。修正开场唱片只转动静帧的问题，用合成截图的像素变化检查每个播放位置。双语切换后重新测量版心，保留模型名和版本号的完整断行。

### 验证方式
- `python3 -m unittest discover -s tests -v` 通过 36 项。以真实快照和五组合成数据运行 `tests/check_layout.cjs`，覆盖 1,490 个静态组合，每组另检查 8 种全景宽度和 4 种故事视口。模拟 60 Hz 和 120 Hz 只核对动画时长。
- 用本机 Chrome 运行 `tests/check_motion.cjs`，检查 WebGL2、WebGL1、无 GPU 回退、减少动态效果、滑动翻页、五类转场、中英文新闻、黄标、数字滚轮、视频合成画面与离屏暂停。浏览器无脚本错误或外部请求。
- 保留原编辑稿与采集截止时刻，重建离线 HTML 和 Markdown，核对统计总量。导出并目检 55 张 1080 × 1440 PNG，涵盖全部章节、双语月卡与全文、开场背面、三色分享海报。
- 从暂存区独立安装到含空格与中文的目录，在不载入第三方 Python 包的环境重建。HTML 与 Markdown 均与原输出逐字节一致。另测 9:16 英文全文与无视频版静帧导出。

## [4.0.0] - 2026-12-23

### 更新内容
- 全面升级至 **AI Wrapped 4.0（网易云真实配色校准 × RTX 4090 Blender Cycles 3D 光追视效）**：
  - **4 组 Blender 4.3.2 Cycles OptiX 光追 3D 视效与 60fps 无缝循环**：在 RTX 4090 上建模并渲染 4 组 128-sample 静态高精底图与 180 帧 60fps 无缝 H.264 循环（`hero_horizon` 暮海星光地平线、`crystal_vinyl` 180g 网易云黑胶与哑光红标金环、`night_moon_sky` 弦月夜紫星空、`prism_aurora` 液态丝绸极光画框），全部去重内嵌进单个 `index.html`（总计仅 ~1.7 MB，完全离线零外链）。
  - **全量网易云配色校准 & 清除茶垢色**：彻底移除 10 月与微章/卡片背面的灰褐茶垢色（`#24150d` / `#713a21` / `#775109` / `#fae6cf`），12 个月与所有主题页统一对齐网易云音乐年度报告的星海皇室蓝、哑光松石绿、暮夜紫靛与绒红珠光体系；开场录制黑胶同步升级为 3D 红标黑胶。
- 新增 `--no-video` 渲染选项：默认内嵌 60fps 光追循环，按需可切纯静态高精图模式。

### 修改内容
- 新增 `skills/ai-wrapped/assets/cinema3d/{hero_horizon,crystal_vinyl,night_moon_sky,prism_aurora}_loop.mp4`（4 组 60fps 循环合计 353 KB），同步替换 `skills/ai-wrapped/assets/art/` 4 张 128-sample Cycles 光追静帧（合计 122 KB）。
- `render_wrapped.py`：更新 `MONTH_THEMES`、`APP_COLORS` 与 `embedded_cinema_loops()`；通过单个去重 `<script id="cinema-3d" type="application/json">` 注入循环视频，避免封面与开场重复打包。
- `report.css` & `report.js`：增加 `.cinema-bg` 零闪烁淡入层与 `IntersectionObserver` 联动 `Blob URL` 懒加载播控（离屏即停、零 GPU 浪费）；`?card=` 导出模式与 `prefers-reduced-motion` 自动隐藏视频并使用 128-sample 光追静帧。
- `tests/test_ai_wrapped.py` & `plugin.json`：新增茶垢色禁令、去重 3D 视频内嵌与 `--no-video` 断言，版本升至 `4.0.0`。

### 原因与踩坑
- 早期 3D 试渲偏冷霓虹青、3.0 版 10 月与榜首微章仍带褐色茶垢感；回看网易云十周年实机截图后，改为纯正星海蓝 + 哑光黑胶红标金环 + 夜紫弦月 + 霜雾玫瑰丝绸极光，且画面中心保持大留白不杂乱。
- 若把同一段 Base64 视频直接塞进多个 `<video src="data:...">`，既翻倍体积又拖慢首屏解码；改为单份 JSON 载荷按需转 `Blob URL` 并随视口启停，兼顾单文件离线与丝滑帧率。

### 验证方式
- `python3 -m unittest discover -s tests -v` 全部 19 项单测通过；Playwright `tests/check_layout.cjs` 覆盖全部导出尺寸、全景/故事交互与零外链校验。
- 基于 2026 真实本地记录重渲染 `index.html`（1.7 MB），导出 `cards-v4/` 并逐张目检封面、翻卡背面、榜首 3D 黑胶、星轨、深夜弦月楼群、10 月/12 月与三色尾页海报，验证零茶垢色、零裁切、实机 Chrome 视频无缝 60fps 播放。

## [3.0.0] - 2026-12-23

### 更新内容
- 将年报改为网易云音乐年度报告风格的 24 页离线故事。新增星空录制开场、第一问与偏爱翻卡、搭档唱片榜、可跳转的 12 列星轨、四季插画、夜间楼群、全年热力图、四维人格圆盘和三色分享海报。
- 每月保留独立色调、月景、指标、工具占比、主题和手记。空月份与缺少数据的章节保留补录提示。全部图片、图标和交互脚本随网页内嵌，独立复制 HTML 即可阅读。

### 修改内容
- 新增按月的 22:00–05:30 消息数、各搭档的活跃月份和可选采集截止时间 `--as-of`。兼容旧指标和已有编辑稿。修正月度助手消息计数、短提问、榜单并列、榜外应用占比与凭据片段脱敏。
- 故事支持键盘、触摸、进度条和快速翻页。全景支持吸顶月份栏、邻近页面预排版和离屏暂停。数字使用逐帧时间戳和固定字形条。动效仅改变位移、缩放、旋转与透明度，适配系统减少动态效果设置。
- 导出按实际卡片 ID 选择页面，增加 `--side` 和 `--theme`。每次截图使用独立浏览器配置，尺寸及非空检查通过后才替换成品。单卡失败时报告 ID 并返回非零状态。

### 原因与踩坑
- 大幅图片放入根元素继承变量、切换时测量全部卡片都会造成长帧。改成每种图片只写一条背景规则，临近视口再排版，楼群采用固定尺寸的独立图层。
- 单卡隐藏规则的优先级可能把目标页一起隐藏。月份标签、长数字、中文单位和日期也可能在不同比例下断行。为导出设置明确终态，检查文字边界和图表首尾，修复双栏跳转选错月份的问题。

### 验证方式
- `python3 -m unittest discover -s tests -v` 全部 18 项通过。用 Playwright 和本地 Chrome 运行 `tests/check_layout.cjs`，覆盖 135 个导出组合、8 种全景宽度、4 种故事视口、键盘、触摸、离线读取和模拟 60/120 Hz 的动画时长。
- 用原快照截止时间重新采集，核对总量及逐日数据，保留原编辑稿。实测导出 10 张 1080 × 1440 分享卡和 24 张 1080 × 1920 故事图，逐张检查。另测空记录、单次对话、闰年、跨年、长文案，以及独立安装后的单文件导出。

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

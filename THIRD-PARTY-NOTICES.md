# Licensing Scope & Third-Party Notices

Copyright © 2026 Yushu Studio (宇数工作室 / Jinan Yushu Cultural Communication Co., Ltd.)<br />
Repository: <https://github.com/yushu-ing/ai-wrapped>

To keep software copyleft protection clear while respecting the separate rights of original artwork, studio trademarks, and upstream third-party assets, this repository uses a **layered licensing structure**:

---

## 1. Source Code & Skill Specifications — `AGPL-3.0-only`

Unless explicitly noted below, all original source code, scripts, templates, stylesheets, tests, manifests, and skill specifications in this repository are licensed under the **GNU Affero General Public License v3.0 only (`AGPL-3.0-only`)** — see [LICENSE](LICENSE) for the full text.

Covered paths include:
- `skills/ai-wrapped/scripts/` (`collect_chats.py`, `render_wrapped.py`, `export_cards.py`)
- `skills/ai-wrapped/assets/report.css`, `skills/ai-wrapped/assets/report.js`, `skills/ai-wrapped/assets/chronicle-2026.json`, `skills/ai-wrapped/assets/family-mono-icons.json`, `skills/ai-wrapped/assets/cards/catalog.json`
- `skills/ai-wrapped/SKILL.md`, `skills/ai-wrapped/references/`
- `install.sh`, `install.ps1`, `docs/index.html`, `tests/`, `tools/`, `plugin.json`, `.claude-plugin/`

### Key Rights & Obligations
- **Personal & local use**: Running `ai-wrapped` locally to generate and share your own reports is completely free.
- **Network / SaaS / mini-program redistribution (AGPL-3.0 Section 13)**: If you modify this software and make it accessible to users over a network (e.g., hosted web generator, mini-program, or SaaS, whether free or paid), you must make the Corresponding Source of your modified version available under `AGPL-3.0-only` and preserve copyright notices.
- **Commercial dual-licensing**: If you need a proprietary / closed-source commercial license, white-label integration, or commercial rights to Yushu Studio's original visual assets, please contact Yushu Studio at [`jpay38324@yushu.ing`](mailto:jpay38324@yushu.ing).
- **License history note**: Earlier commits published prior to the `AGPL-3.0-only` transition remain available under the MIT License terms under which they were originally distributed; all versions from this transition onward are governed by `AGPL-3.0-only`.

---

## 2. Yushu Studio Brand Identity & Promotional Assets — All Rights Reserved

The following files represent Yushu Studio's brand identity, trademarks, QR codes, and promotional showcase materials and are **All Rights Reserved** (not granted under `AGPL-3.0-only`):

- `assets/` (`icon.png`, `assets/studio/*.svg`, `qr-wechat.png`, `qr-qq-channel.png`, `preview-*.png`)
- `docs/assets/`
- `skills/ai-wrapped/assets/brand/` (`yushu_qr.png`)

You may not use Yushu Studio names, logos, QR codes, or promotional assets to imply official endorsement or redistribute them commercially without prior written permission.

---

## 3. Original 3D Collector Cards & Visual Artwork — `CC BY-NC-SA 4.0`

Original visual artwork created by Yushu Studio for `ai-wrapped` is licensed under **Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International ([CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/))**:

- `skills/ai-wrapped/assets/cards/` — original collector card plates (`01-gpt-openai.webp` through `08-shockwave-chair.webp`, `11-miami-sunset.webp`, `13-return-to-moon.webp` through `16-cologne-major.webp`) and the 3D Blender-rendered sculpted back (`card_back.webp`)
- `skills/ai-wrapped/assets/cinema3d/` (`card_pack_open.mp4`, `crystal_vinyl_loop.mp4`, `hero_horizon_loop.mp4`, `night_moon_sky_loop.mp4`)
- `skills/ai-wrapped/assets/art/` (`card_pack_bg.jpg`, `card_pack_sealed.webp`, `hero_horizon.jpg`, `midnight_sky.jpg`, `vinyl_orb.jpg`)
- `skills/ai-wrapped/assets/almanac.webp`, `skills/ai-wrapped/assets/dawn.webp`, `skills/ai-wrapped/assets/stars.webp`

Personal local report rendering, sharing generated cards on social media, and non-commercial derivative sharing with attribution to Yushu Studio are permitted. Extracting or reselling these artwork assets for commercial templates, paid packs, or commercial products requires written permission from Yushu Studio.

---

## 4. Third-Party Fonts, Icons, News Banners & Artwork

All third-party assets bundled in `skills/ai-wrapped/assets/` remain subject to their respective upstream licenses and ownership notices:

### 4.1 Embedded Typography (`skills/ai-wrapped/assets/fonts/`) — `SIL OFL 1.1`
8 WOFF2 font subsets derived from SIL Open Font License 1.1 typefaces and renamed in compliance with Reserved Font Name requirements (Smiley Sans / 得意黑, Six Caps, Big Shoulders Display, Instrument Serif, Chakra Petch, Space Mono, Noto Serif SC / Source Han Serif, Ma Shan Zheng).
- Full provenance & notices: [skills/ai-wrapped/assets/fonts/FONTS-NOTICE.txt](skills/ai-wrapped/assets/fonts/FONTS-NOTICE.txt)
- Full license text: [skills/ai-wrapped/assets/fonts/OFL.txt](skills/ai-wrapped/assets/fonts/OFL.txt)

### 4.2 UI Icons (`skills/ai-wrapped/assets/lucide.svg`) — `ISC` & `MIT`
- Lucide Icons: ISC License (`Copyright (c) 2026 Lucide Icons and Contributors`)
- Feather-derived icons within Lucide: MIT License (`Copyright (c) 2013-present Cole Bemis`)
- Full embedded license header inside [skills/ai-wrapped/assets/lucide.svg](skills/ai-wrapped/assets/lucide.svg).

### 4.3 Brand Marks & Application Icons (`skills/ai-wrapped/assets/logos/`)
- **LobeHub Icons** (`anthropic.svg`, `claude.svg`, `cline.svg`, `cursor.svg`, `deepseek.svg`, `gemini.svg`, `github.svg`, `google.svg`, `grok.svg`, `kimi.svg`, `meta.svg`, `mistral.svg`, `moonshot.svg`, `nous.svg`, `ollama.svg`, `openai.svg`, `openclaw.svg`, `opencode.svg`, `qwen.svg`): **MIT License** (`Copyright (c) 2023 LobeHub`).
- **Simple Icons** (`apple.svg`, `intel.svg`, `nasa.svg`, `nvidia.svg`, `rockstar.svg`): **CC0 1.0 Universal (Public Domain)**; trademarks belong to their respective owners.
- **Proprietary Marks / All Rights Reserved** (`antigravity.png` — Google LLC; `kimi-app.png` — Moonshot AI; `spacex.svg` — Space Exploration Technologies Corp.): NOT covered by `AGPL-3.0-only`, MIT, or CC0; included solely for nominative product identification in locally generated personal reports.
- Full notice: [skills/ai-wrapped/assets/logos/LICENSE](skills/ai-wrapped/assets/logos/LICENSE).

### 4.4 2026 Chronicle News Banners (`skills/ai-wrapped/assets/news/`)
- `news_01.jpg`: OpenClaw dark project banner — OpenClaw Foundation (**MIT License**)
- `news_02.jpg`: OpenAI Codex CLI product illustration — OpenAI (**Apache-2.0**, including upstream `NOTICE` attribution for Ratatui under MIT License; Apache-2.0 is one-way compatible with AGPL-3.0)
- `news_03.jpg`: Hermes Agent banner — Nous Research (**MIT License**; excludes Nous Research's Google Cloud OAuth credentials)
- `news_04.jpg`: NASA Artemis II Earthset (`art002e021219`) — **NASA Public Domain**
- `news_05.jpg`: SpaceX Starship ignition during IFT-5 by Steve Jurvetson — **[CC BY 2.0](https://creativecommons.org/licenses/by/2.0/)**
- Full upstream texts & `NOTICE`: [skills/ai-wrapped/assets/news/NOTICE.txt](skills/ai-wrapped/assets/news/NOTICE.txt).

### 4.5 Attributed Third-Party Collector Card Plates (`skills/ai-wrapped/assets/cards/`)
- `09-naiwa-wanderer.webp`: Based on `Nailong-Studio/NaiWa-Wallpaper` (**MIT License**, `Copyright (c) 2026 Morningstar202604`) and the 1818 public-domain painting *Wanderer above the Sea of Fog*.
- `10-blue-whale-girl.webp`: Blue Whale Girl fan artwork — original character concept by **上善无形**, maid whale-girl fan sprite by **ZipZipPipe** (**[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)**), sourced via `fisharchive.cc` and `EDMOK/fishrunning`. Pass `--no-mascot` to exclude this card from automatic blind-box draws. See [skills/ai-wrapped/assets/art/whale-NOTICE.txt](skills/ai-wrapped/assets/art/whale-NOTICE.txt).
- `12-starship-f16.webp`: Derived from official SpaceX Starship Mechazilla tower catch press photography; all SpaceX trademarks and photography belong to Space Exploration Technologies Corp. No endorsement is implied.
- Full card attribution list: [skills/ai-wrapped/assets/cards/NOTICE.txt](skills/ai-wrapped/assets/cards/NOTICE.txt).

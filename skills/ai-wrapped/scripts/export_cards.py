#!/usr/bin/env python3
"""
AI Wrapped — Optional High-Res Spotify Poster Card PNG Exporter.

Uses local headless Chrome / Chromium / Edge (zero pip dependencies) to render
individual slides from `index.html` into crisp PNG share cards (`9:16` Story,
`3:4` Xiaohongshu/WeChat, or `16:10` Poster).
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import platform
import shutil
import subprocess
import sys
from typing import List, Optional, Sequence, Tuple


DEFAULT_CARDS = ["cover", "opening", "numbers", "month-echo", "seasons", "finale"]
ALL_MONTH_CARDS = [f"month-{m:02d}" for m in range(1, 13)]

ASPECT_PRESETS = {
    "story": (1080, 1920),   # 9:16 Spotify Story / Phone
    "card": (1080, 1440),    # 3:4 Xiaohongshu / WeChat Moments
    "poster": (1280, 960),   # 4:3 Desktop / Blog / X
}


def find_browser() -> Optional[str]:
    sys_name = platform.system()
    candidates: List[str] = []
    if sys_name == "Darwin":
        candidates.extend([
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
        ])
    elif sys_name == "Windows":
        for root in (os.environ.get("PROGRAMFILES", ""), os.environ.get("PROGRAMFILES(X86)", ""), os.environ.get("LOCALAPPDATA", "")):
            if not root:
                continue
            candidates.extend([
                os.path.join(root, "Google/Chrome/Application/chrome.exe"),
                os.path.join(root, "Microsoft/Edge/Application/msedge.exe"),
                os.path.join(root, "Chromium/Application/chrome.exe"),
            ])
    else:
        for cmd in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge"):
            found = shutil.which(cmd)
            if found:
                candidates.append(found)

    for c in candidates:
        if c and os.path.exists(c):
            return c
    return None


def export_card(browser: str, html_path: pathlib.Path, card_id: str, out_png: pathlib.Path, size: Tuple[int, int]) -> bool:
    w, h = size
    file_url = html_path.resolve().as_uri() + f"?card={card_id}"
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--hide-scrollbars",
        "--force-device-scale-factor=2",
        f"--window-size={w // 2},{h // 2}",
        f"--screenshot={str(out_png.resolve())}",
        file_url,
    ]
    res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
    return res.returncode == 0 and out_png.exists() and out_png.stat().st_size > 1000


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Export Spotify Wrapped HTML slides to crisp PNG poster cards")
    parser.add_argument("--html", required=True, help="Path to generated index.html")
    parser.add_argument("--out", default=None, help="Directory for exported PNG cards (default: <html_dir>/cards)")
    parser.add_argument("--preset", choices=list(ASPECT_PRESETS.keys()), default="card", help="Aspect ratio preset: story (9:16), card (3:4, default), poster (4:3)")
    parser.add_argument("--cards", default="core", help="'core' (6 highlight cards), 'months' (12 months), 'all' (all 20 slides), or comma-separated IDs e.g. cover,month-07,finale")
    args = parser.parse_args(argv)

    browser = find_browser()
    if not browser:
        print(json.dumps({"status": "error", "error": "Chrome/Chromium/Edge not found for headless PNG export"}, ensure_ascii=False))
        return 1

    html_path = pathlib.Path(args.html).expanduser().resolve()
    if not html_path.exists():
        print(json.dumps({"status": "error", "error": f"HTML not found: {html_path}"}, ensure_ascii=False))
        return 1

    out_dir = pathlib.Path(args.out).expanduser() if args.out else (html_path.parent / "cards")
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.cards == "core":
        card_ids = DEFAULT_CARDS
    elif args.cards == "months":
        card_ids = ALL_MONTH_CARDS
    elif args.cards == "all":
        card_ids = ["cover", "opening", "numbers", "apps", "month-echo", "seasons", "clock", "heatmap", "words"] + ALL_MONTH_CARDS + ["mixtape", "persona", "finale"]
    else:
        card_ids = [c.strip() for c in args.cards.split(",") if c.strip()]

    size = ASPECT_PRESETS[args.preset]
    exported = []
    failed = []
    for idx, cid in enumerate(card_ids, 1):
        out_png = out_dir / f"{idx:02d}-{cid}.png"
        if export_card(browser, html_path, cid, out_png, size):
            exported.append(str(out_png.resolve()))
        else:
            failed.append(cid)

    print(
        json.dumps(
            {
                "status": "ok" if exported else "error",
                "preset": args.preset,
                "resolution": f"{size[0]}x{size[1]}",
                "out_dir": str(out_dir.resolve()),
                "exported_count": len(exported),
                "exported": exported,
                "failed": failed,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if exported else 1


if __name__ == "__main__":
    raise SystemExit(main())

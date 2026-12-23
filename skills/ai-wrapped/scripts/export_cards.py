#!/usr/bin/env python3
"""
AI Wrapped — High-resolution offline PNG card exporter.

Uses local headless Chrome / Chromium / Edge (zero pip dependencies) to render
individual slides from `index.html` into crisp PNG share cards (`9:16` Story,
`3:4` Xiaohongshu/WeChat, or `4:3` Poster).
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import platform
import shutil
import struct
import subprocess
import tempfile
import zlib
from html.parser import HTMLParser
from urllib.parse import urlencode
from typing import List, Optional, Sequence, Tuple


DEFAULT_CARDS = ["cover", "opening", "numbers", "month-echo", "seasons", "finale"]
ALL_MONTH_CARDS = [f"month-{m:02d}" for m in range(1, 13)]

ASPECT_PRESETS = {
    "story": (1080, 1920),   # 9:16 Story / Phone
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


class CardIndex(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: List[str] = []

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag == "section" and "slide" in (attr.get("class") or "").split() and attr.get("id"):
            self.ids.append(attr["id"])


def png_size(path: pathlib.Path) -> Optional[Tuple[int, int]]:
    if not path.is_file():
        return None
    with path.open("rb") as handle:
        header = handle.read(24)
    if len(header) != 24 or not header.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"):
        return None
    return struct.unpack(">II", header[16:24])


def has_picture(path: pathlib.Path) -> bool:
    """Reject blank Chrome captures without requiring an image library.

    In a constant-color RGB(A) row every PNG filter repeats the same bytes
    after the first pixel. The second pixel onwards must differ on some row.
    """
    png = path.read_bytes()
    if len(png) < 33:
        return False
    width, height = struct.unpack(">II", png[16:24])
    stride = {2: 3, 6: 4}.get(png[25])
    if png[24] != 8 or not stride or png[28] != 0:
        return False
    offset = 8
    chunks = []
    while offset + 12 <= len(png):
        length = int.from_bytes(png[offset:offset+4], "big")
        if png[offset+4:offset+8] == b"IDAT":
            chunks.append(png[offset+8:offset+8+length])
        offset += length + 12
    try:
        data = zlib.decompress(b"".join(chunks))
    except zlib.error:
        return False
    step = width * stride + 1
    if len(data) != height * step:
        return False
    for pos in range(0, len(data), step):
        row = data[pos+1+stride:pos+step]
        if row[:stride] * (width-1) != row:
            return True
    return False


def export_card(browser: str, html_path: pathlib.Path, card_id: str, out_png: pathlib.Path,
                size: Tuple[int, int], theme: str = "blue", side: str = "A") -> bool:
    w, h = size
    query = urlencode({"card": card_id, "theme": theme, "side": side})
    file_url = html_path.resolve().as_uri() + "?" + query
    # A fresh output and profile prevent a previous capture or running Chrome from
    # masking a failure. Only publish a PNG with the exact requested dimensions.
    with tempfile.TemporaryDirectory(dir=out_png.parent) as tmp:
        dest = pathlib.Path(tmp).resolve() / "frame.png"
        cmd = [
            browser, "--headless=new", "--hide-scrollbars", "--no-first-run",
            "--disable-background-networking", "--disable-extensions",
            f"--user-data-dir={dest.parent / 'profile'}",
            "--force-device-scale-factor=2", "--run-all-compositor-stages-before-draw",
            f"--window-size={w // 2},{h // 2}", f"--screenshot={dest}", file_url,
        ]
        try:
            proc = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=40)
        except (OSError, subprocess.TimeoutExpired):
            return False
        if proc.returncode or png_size(dest) != size or not has_picture(dest):
            return False
        dest.replace(out_png)
    return True


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Export AI Wrapped HTML slides to crisp PNG poster cards")
    parser.add_argument("--html", required=True, help="Path to generated index.html")
    parser.add_argument("--out", default=None, help="Directory for exported PNG cards (default: <html_dir>/cards)")
    parser.add_argument("--preset", choices=list(ASPECT_PRESETS.keys()), default="card", help="Aspect ratio preset: story (9:16), card (3:4, default), poster (4:3)")
    parser.add_argument("--cards", default="core", help="'core' (6 highlight cards), 'months' (12 months), 'all' (all 24 slides), or comma-separated IDs e.g. cover,month-07,finale")
    parser.add_argument("--theme", choices=("blue", "green", "red"), default="blue", help="Finale poster theme")
    parser.add_argument("--side", choices=("A", "B"), default="A", help="Opening card side")
    args = parser.parse_args(argv)

    browser = find_browser()
    if not browser:
        print(json.dumps({"status": "error", "error": "Chrome/Chromium/Edge not found for headless PNG export"}, ensure_ascii=False))
        return 1

    html_path = pathlib.Path(args.html).expanduser().resolve()
    if not html_path.is_file():
        print(json.dumps({"status": "error", "error": f"HTML not found: {html_path}"}, ensure_ascii=False))
        return 1

    out_dir = pathlib.Path(args.out).expanduser() if args.out else (html_path.parent / "cards")
    out_dir.mkdir(parents=True, exist_ok=True)

    index = CardIndex()
    index.feed(html_path.read_text(encoding="utf-8"))
    if args.cards == "core":
        card_ids = DEFAULT_CARDS
    elif args.cards == "months":
        card_ids = ALL_MONTH_CARDS
    elif args.cards == "all":
        card_ids = index.ids
    else:
        card_ids = [c.strip() for c in args.cards.split(",") if c.strip()]

    if not card_ids or any(cid not in index.ids or not cid.replace("-", "").isalnum() for cid in card_ids):
        parser.error("Unknown or missing card ID. Available: " + ", ".join(index.ids))
    size = ASPECT_PRESETS[args.preset]
    exported = []
    failed = []
    for idx, cid in enumerate(card_ids, 1):
        out_png = out_dir / f"{idx:02d}-{cid}.png"
        if export_card(browser, html_path, cid, out_png, size, args.theme, args.side):
            exported.append(str(out_png.resolve()))
        else:
            failed.append(cid)

    print(
        json.dumps(
            {
                "status": "ok" if exported and not failed else "error",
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
    return 0 if exported and not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())

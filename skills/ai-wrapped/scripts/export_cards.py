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
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from html.parser import HTMLParser
from urllib.parse import urlencode
from typing import List, Optional, Sequence, Tuple


DEFAULT_CARDS = ("cover", "opening", "numbers", "word-duel", "apps", "month-echo", "seasons", "clock",
                 "month-02", "news-08", "news-10", "starship", "starship-log",
                 "models", "crowns", "finale", "ada-stinger")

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
                os.path.join(root, "BraveSoftware/Brave-Browser/Application/brave.exe"),
                os.path.join(root, "Chromium/Application/chrome.exe"),
            ])
        for cmd in ("chrome", "msedge", "brave", "chromium"):
            found = shutil.which(cmd)
            if found:
                candidates.append(found)
    else:
        for cmd in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "brave-browser"):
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
        self.illustrated = set()
        self._template_depth = 0
        self._template_id: Optional[str] = None

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag == "template":
            self._template_depth += 1
            tid = attr.get("id") or ""
            if tid.startswith("edition-"):
                self._template_id = tid[len("edition-"):]
            return
        if self._template_depth:
            if tag == "div" and attr.get("data-photo") and self._template_id:
                self.illustrated.add(self._template_id)
            return
        if tag == "section" and "slide" in (attr.get("class") or "").split() and attr.get("id"):
            self.ids.append(attr["id"])
        if tag == "div" and attr.get("data-photo") and self.ids:
            self.illustrated.add(self.ids[-1])

    def handle_endtag(self, tag):
        if tag == "template" and self._template_depth > 0:
            self._template_depth -= 1
            if self._template_depth == 0:
                self._template_id = None

    def illustrated_card(self, card_id: str, edition: str) -> bool:
        if edition == "full" and card_id.startswith("month-"):
            news_id = card_id.replace("month-", "news-", 1)
            if news_id in self.ids:
                card_id = news_id
        return card_id in self.illustrated


def select_cards(selection: str, ids: Sequence[str]) -> List[str]:
    if selection == "core":
        return [cid for cid in ids if cid in DEFAULT_CARDS]
    if selection == "months":
        return [cid for cid in ids if re.fullmatch(r"month-\d{2}(?:-\d{2})?", cid)]
    if selection == "news":
        return [cid for cid in ids if re.fullmatch(r"news-\d{2}", cid)]
    if selection == "all":
        return list(ids)
    return [cid.strip() for cid in selection.split(",") if cid.strip()]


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


def credit_news_image(path: pathlib.Path) -> None:
    """Carry the image notice with a detached card, without altering its pixels."""
    notice = pathlib.Path(__file__).resolve().parents[1] / "assets/news/NOTICE.txt"
    # Uncompressed UTF-8 PNG iTXt with empty language and translated keyword.
    data = b"Copyright\0\0\0\0\0" + notice.read_bytes()
    payload = b"iTXt" + data
    chunk = struct.pack(">I", len(data)) + payload + struct.pack(">I", zlib.crc32(payload))
    png = path.read_bytes()
    # A validated PNG starts with its signature and a fixed-size IHDR.
    path.write_bytes(png[:33] + chunk + png[33:])


def _win_short_path(p: pathlib.Path) -> str:
    """Return an 8.3 ASCII short path on Windows when the path has non-ASCII characters (e.g. Chinese username)."""
    s = str(p)
    if platform.system() == "Windows" and not s.isascii():
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(32768)
            if ctypes.windll.kernel32.GetShortPathNameW(s, buf, len(buf)):
                return buf.value
        except Exception:
            pass
    return s


def export_card(browser: str, html_path: pathlib.Path, card_id: str, out_png: pathlib.Path,
                size: Tuple[int, int], theme: str = "blue", side: str = "A", lang: str = "zh",
                edition: str = "auto", illustrated: bool = False) -> bool:
    w, h = size
    query = urlencode({"card": card_id, "theme": theme, "side": side, "lang": lang, "edition": edition})
    file_url = html_path.resolve().as_uri() + "?" + query
    # Keep the Chrome profile in an ASCII-safe temp dir (immune to WinError 32
    # Crashpad locks and Windows Chinese-username profile issues), while atomically
    # replacing out_png via a sibling temp file on the target filesystem.
    profile_dir = pathlib.Path(tempfile.mkdtemp(prefix="ai-wrapped-profile-")).resolve()
    out_png = out_png.resolve()
    dest = out_png.parent / f".{out_png.name}.{os.getpid()}.tmp.png"
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        base_cmd = [
            browser, "--headless=new", "--hide-scrollbars", "--no-first-run",
            "--disable-background-networking", "--disable-extensions",
            f"--user-data-dir={_win_short_path(profile_dir)}",
            "--force-device-scale-factor=2", "--run-all-compositor-stages-before-draw",
            "--virtual-time-budget=3000",
            f"--window-size={w // 2},{h // 2}", f"--screenshot={_win_short_path(dest)}", file_url,
        ]
        attempts = [base_cmd]
        if platform.system() == "Linux":
            attempts.append(base_cmd[:-1] + ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", file_url])
        ok = False
        for cmd in attempts:
            if dest.exists():
                dest.unlink(missing_ok=True)
            try:
                proc = subprocess.run(
                    cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    timeout=40, creationflags=creationflags,
                )
            except (OSError, subprocess.TimeoutExpired):
                continue
            if proc.returncode == 0 and png_size(dest) == size and has_picture(dest):
                ok = True
                break
        if not ok:
            return False
        if illustrated:
            credit_news_image(dest)
        dest.replace(out_png)
        return True
    finally:
        dest.unlink(missing_ok=True)
        shutil.rmtree(profile_dir, ignore_errors=True)


def main(argv: Optional[Sequence[str]] = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    parser = argparse.ArgumentParser(description="Export AI Wrapped HTML slides to crisp PNG poster cards")
    parser.add_argument("--html", required=True, help="Path to generated index.html")
    parser.add_argument("--out", default=None, help="Directory for exported PNG cards (default: <html_dir>/cards)")
    parser.add_argument("--preset", choices=list(ASPECT_PRESETS.keys()), default="card", help="Aspect ratio preset: story (9:16), card (3:4, default), poster (4:3)")
    parser.add_argument("--cards", default="core", help="core, months, news (standalone stories), all, or comma-separated IDs")
    parser.add_argument("--theme", choices=("blue", "green", "red"), default="blue", help="Finale poster theme")
    parser.add_argument("--side", choices=("A", "B"), default="A", help="Opening card side")
    parser.add_argument("--lang", choices=("zh", "en"), default="zh", help="Report language, including news and captions")
    parser.add_argument("--edition", choices=("auto", "full"), default="auto",
                        help="Export full articles for news-MM or month-MM IDs when available")
    args = parser.parse_args(argv)

    browser = find_browser()
    if not browser:
        print(json.dumps({"status": "error", "error": "Chrome/Chromium/Edge not found for headless PNG export"}, ensure_ascii=False))
        return 1

    html_path = pathlib.Path(args.html).expanduser().resolve()
    if not html_path.is_file():
        print(json.dumps({"status": "error", "error": f"HTML not found: {html_path}"}, ensure_ascii=False))
        return 1

    out_dir = (pathlib.Path(args.out).expanduser() if args.out else (html_path.parent / "cards")).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    index = CardIndex()
    index.feed(html_path.read_text(encoding="utf-8"))
    card_ids = select_cards(args.cards, index.ids)
    if not card_ids or any(cid not in index.ids or not cid.replace("-", "").isalnum() for cid in card_ids):
        parser.error("Unknown or missing card ID. Available: " + ", ".join(index.ids))
    size = ASPECT_PRESETS[args.preset]
    exported = []
    failed = []
    for idx, cid in enumerate(card_ids, 1):
        suffix = "-full" if args.edition == "full" and re.fullmatch(r"(?:month|news)-\d{2}", cid) else ""
        suffix += "-en" if args.lang == "en" else ""
        if cid == "opening" and args.side == "B":
            suffix += "-back"
        if cid == "finale" and args.theme != "blue":
            suffix += "-" + args.theme
        out_png = out_dir / f"{idx:02d}-{cid}{suffix}.png"
        if export_card(browser, html_path, cid, out_png, size, args.theme, args.side, args.lang,
                       edition=args.edition, illustrated=index.illustrated_card(cid, args.edition)):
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

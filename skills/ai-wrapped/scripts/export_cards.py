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
import secrets
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from html.parser import HTMLParser
from urllib.parse import urlencode
from typing import List, Optional, Sequence, Tuple


DEFAULT_CARDS = ("opening", "numbers", "apps", "families", "spend",
                 "orchestration", "clock", "heatmap", "words", "mixtape",
                 "before-active", "share-card")

ASPECT_PRESETS = {
    "story": (1080, 1920),   # 9:16 Story / Phone
    "card": (1080, 1440),    # 3:4 Xiaohongshu / WeChat Moments
    "poster": (1280, 960),   # 4:3 Desktop / Blog / X
}


def find_browsers() -> List[str]:
    sys_name = platform.system()
    candidates: List[str] = []
    if sys_name == "Darwin":
        home = pathlib.Path.home()
        for app_root in ("/Applications", str(home / "Applications")):
            candidates.extend([
                os.path.join(app_root, "Google Chrome.app/Contents/MacOS/Google Chrome"),
                os.path.join(app_root, "Chromium.app/Contents/MacOS/Chromium"),
                os.path.join(app_root, "Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
                os.path.join(app_root, "Brave Browser.app/Contents/MacOS/Brave Browser"),
            ])
        for cmd in ("google-chrome", "chromium", "microsoft-edge", "brave-browser"):
            found = shutil.which(cmd)
            if found:
                candidates.append(found)
    elif sys_name == "Windows":
        for root in (
            os.environ.get("PROGRAMFILES", ""),
            os.environ.get("ProgramW6432", ""),
            os.environ.get("PROGRAMFILES(X86)", ""),
            os.environ.get("LOCALAPPDATA", ""),
        ):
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
        for cmd in (
            "google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
            "microsoft-edge", "microsoft-edge-stable", "brave-browser",
        ):
            found = shutil.which(cmd)
            if found:
                candidates.append(found)
        candidates.extend([
            "/opt/google/chrome/chrome",
            "/snap/bin/chromium",
            "/usr/bin/chromium",
            "/usr/bin/chromium-browser",
            "/usr/bin/microsoft-edge-stable",
        ])

    browsers = []
    seen = set()
    for candidate in candidates:
        if not os.path.isfile(candidate) or (os.name == "posix" and not os.access(candidate, os.X_OK)):
            continue
        path = os.path.normcase(os.path.realpath(candidate))
        if path not in seen:
            browsers.append(candidate)
            seen.add(path)
    return browsers


def find_browser() -> Optional[str]:
    return next(iter(find_browsers()), None)


class CardIndex(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: List[str] = []
        self.illustrated = set()
        self.direct_illustrated = set()
        self._template_stack: List[Optional[str]] = []
        self._current_slide: Optional[str] = None
        self._section_depth = 0

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag == "template":
            tid = attr.get("id") or ""
            owner = tid[len("edition-"):] if tid.startswith("edition-") else (
                self._template_stack[-1] if self._template_stack else None
            )
            self._template_stack.append(owner)
            return
        if self._template_stack:
            if tag == "div" and attr.get("data-photo") and self._template_stack[-1]:
                self.illustrated.add(self._template_stack[-1])
            return
        if tag == "section":
            if "slide" in (attr.get("class") or "").split() and attr.get("id"):
                self.ids.append(attr["id"])
                self._current_slide = attr["id"]
                self._section_depth = 1
            elif self._section_depth > 0:
                self._section_depth += 1
        elif tag == "div" and attr.get("data-photo") and self._current_slide:
            self.illustrated.add(self._current_slide)
            self.direct_illustrated.add(self._current_slide)

    def handle_endtag(self, tag):
        if tag == "template" and self._template_stack:
            self._template_stack.pop()
        elif tag == "section" and self._section_depth > 0:
            self._section_depth -= 1
            if self._section_depth == 0:
                self._current_slide = None

    def illustrated_card(self, card_id: str, edition: str) -> bool:
        if edition == "full":
            if card_id.startswith("month-"):
                news_id = card_id.replace("month-", "news-", 1)
                if news_id in self.ids:
                    card_id = news_id
            return card_id in self.illustrated
        return card_id in self.direct_illustrated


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


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def has_picture(path: pathlib.Path) -> bool:
    """Validate PNG integrity (including IEND) and reject solid-color blank captures.

    Reconstructs standard PNG scanlines (None/Sub/Up/Average/Paeth) without
    third-party libraries so valid smooth gradients are accepted while flat
    blank frames and truncated PNGs lacking IEND are rejected.
    """
    try:
        png = path.read_bytes()
    except OSError:
        return False
    if len(png) < 45 or not png.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"):
        return False
    width, height = struct.unpack(">II", png[16:24])
    stride = {2: 3, 6: 4}.get(png[25])
    if width < 1 or height < 1 or png[24] != 8 or not stride or png[28] != 0:
        return False
    offset = 8
    chunks = []
    saw_iend = False
    while offset + 12 <= len(png):
        length = int.from_bytes(png[offset:offset + 4], "big")
        ctype = png[offset + 4:offset + 8]
        end = offset + 12 + length
        if end > len(png):
            return False
        if ctype == b"IDAT":
            chunks.append(png[offset + 8:offset + 8 + length])
        elif ctype == b"IEND":
            saw_iend = (length == 0)
            break
        offset = end
    if not saw_iend or not chunks:
        return False
    try:
        data = zlib.decompress(b"".join(chunks))
    except zlib.error:
        return False
    row_bytes = width * stride
    step = row_bytes + 1
    if len(data) != height * step:
        return False
    prev = bytearray(row_bytes)
    first_px: Optional[bytes] = None
    has_variation = False
    for r in range(height):
        pos = r * step
        ftype = data[pos]
        if ftype > 4:
            return False
        raw = data[pos + 1:pos + step]
        if ftype == 0:
            recon = bytearray(raw)
        elif ftype == 1:
            recon = bytearray(row_bytes)
            recon[:stride] = raw[:stride]
            for i in range(stride, row_bytes):
                recon[i] = (raw[i] + recon[i - stride]) & 0xFF
        elif ftype == 2:
            recon = bytearray((raw[i] + prev[i]) & 0xFF for i in range(row_bytes))
        elif ftype == 3:
            recon = bytearray(row_bytes)
            for i in range(row_bytes):
                left = recon[i - stride] if i >= stride else 0
                recon[i] = (raw[i] + ((left + prev[i]) >> 1)) & 0xFF
        else:
            recon = bytearray(row_bytes)
            for i in range(row_bytes):
                left = recon[i - stride] if i >= stride else 0
                up_left = prev[i - stride] if i >= stride else 0
                recon[i] = (raw[i] + _paeth(left, prev[i], up_left)) & 0xFF
        if first_px is None:
            first_px = bytes(recon[:stride])
        if recon != first_px * width:
            has_variation = True
            # Still validate remaining filter bytes quickly
            for rr in range(r + 1, height):
                if data[rr * step] > 4:
                    return False
            return True
        prev = recon
    return has_variation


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


def _is_link_or_reparse(path: pathlib.Path) -> bool:
    try:
        if path.is_symlink():
            return True
        st = os.lstat(path)
        if getattr(st, "st_file_attributes", 0) & 0x400:
            return True
    except OSError:
        return False
    return False


def _win_short_path(p: pathlib.Path) -> str:
    """Return an 8.3 ASCII short path on Windows when the path has non-ASCII characters.

    Works even when the final file does not exist yet by shortening the existing
    parent directory and rejoining the ASCII leaf name.
    """
    s = str(p)
    if platform.system() != "Windows" or s.isascii():
        return s
    try:
        import ctypes
        def _short(target: str) -> str:
            buf = ctypes.create_unicode_buffer(32768)
            if ctypes.windll.kernel32.GetShortPathNameW(target, buf, len(buf)):
                return buf.value
            return target
        if p.exists():
            return _short(s)
        parent = p.parent
        if parent.exists():
            return os.path.join(_short(str(parent)), p.name)
    except Exception:
        pass
    return s


def _make_ascii_profile_dir(fallback_root: pathlib.Path) -> pathlib.Path:
    p = pathlib.Path(tempfile.mkdtemp(prefix="ai-wrapped-profile-")).resolve()
    if platform.system() == "Windows" and not _win_short_path(p).isascii():
        shutil.rmtree(p, ignore_errors=True)
        for cand_root in (fallback_root, pathlib.Path(os.environ.get("SystemDrive", "C:") + "\\Temp")):
            try:
                cand_root.mkdir(parents=True, exist_ok=True)
                p2 = pathlib.Path(tempfile.mkdtemp(prefix="aiw-prof-", dir=str(cand_root))).resolve()
                if _win_short_path(p2).isascii():
                    return p2
                shutil.rmtree(p2, ignore_errors=True)
            except OSError:
                continue
        return pathlib.Path(tempfile.mkdtemp(prefix="ai-wrapped-profile-")).resolve()
    return p


def export_card(browser: str, html_path: pathlib.Path, card_id: str, out_png: pathlib.Path,
                size: Tuple[int, int], theme: str = "blue", side: str = "A", lang: str = "zh",
                edition: str = "auto", illustrated: bool = False,
                errors: Optional[List[str]] = None) -> bool:
    w, h = size
    # Resolve ONLY the output parent directory and reject final-component symlinks/reparse points
    # so export can never overwrite a file outside out_dir via a symlink.
    out_dir = out_png.parent.resolve()
    target_png = out_dir / out_png.name
    if _is_link_or_reparse(target_png):
        if errors is not None:
            errors.append("Refusing to replace a link or reparse point")
        return False

    query = urlencode({"card": card_id, "theme": theme, "side": side, "lang": lang, "edition": edition})
    file_url = html_path.resolve().as_uri() + "?" + query
    profile_dirs: List[pathlib.Path] = []
    token = secrets.token_hex(6)
    dest = out_dir / f".aiw-{os.getpid()}-{token}.tmp.png"
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        system = platform.system()
        extra_sets: List[List[str]] = [[]]
        if system == "Darwin":
            extra_sets.append(["--disable-gpu"])
            extra_sets.append(["--disable-gpu"])
        elif system == "Linux":
            extra_sets.append(["--disable-gpu", "--disable-dev-shm-usage"])
        else:
            extra_sets.append(["--disable-gpu"])

        ok = False
        last_error = "Could not export PNG"
        for extra_flags in extra_sets:
            if dest.exists():
                dest.unlink(missing_ok=True)
            profile_dir = _make_ascii_profile_dir(out_dir)
            profile_dirs.append(profile_dir)
            cmd = [
                browser, "--headless=new", "--hide-scrollbars", "--no-first-run",
                "--disable-background-networking", "--disable-extensions",
                f"--user-data-dir={_win_short_path(profile_dir)}",
                "--force-device-scale-factor=2", "--run-all-compositor-stages-before-draw",
                "--virtual-time-budget=3000",
                f"--window-size={w // 2},{h // 2}", f"--screenshot={_win_short_path(dest)}",
                *extra_flags, file_url,
            ]
            try:
                proc = subprocess.run(
                    cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                    timeout=40, creationflags=creationflags,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                last_error = str(exc)
                continue
            if proc.returncode == 0 and png_size(dest) == size and has_picture(dest):
                ok = True
                break
            stderr_tail = ""
            raw_err = getattr(proc, "stderr", None)
            if isinstance(raw_err, bytes):
                stderr_tail = raw_err.decode("utf-8", errors="replace")
            elif isinstance(raw_err, str):
                stderr_tail = raw_err
            if stderr_tail:
                lines = [ln.strip() for ln in stderr_tail.splitlines() if ln.strip()]
                stderr_tail = " | ".join(lines[-3:])[-240:]
            base_err = f"exit code {proc.returncode}" if proc.returncode else "invalid or blank PNG"
            last_error = f"{base_err} ({stderr_tail})" if stderr_tail else base_err
        if not ok:
            if errors is not None:
                errors.append(f"{browser}: {last_error}")
            return False
        if _is_link_or_reparse(target_png):
            return False
        if illustrated:
            credit_news_image(dest)
        dest.replace(target_png)
        return True
    finally:
        try:
            dest.unlink(missing_ok=True)
        except OSError:
            pass
        for profile_dir in profile_dirs:
            try:
                shutil.rmtree(profile_dir)
            except OSError:
                pass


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
    parser.add_argument("--cards", default="core", help="core, months, all, or comma-separated IDs")
    parser.add_argument("--theme", choices=("blue", "green", "red"), default="blue", help=argparse.SUPPRESS)
    parser.add_argument("--side", choices=("A", "B"), default="A", help="Card side for opening and share-card (A=front, B=back)")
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
    # A caller-supplied executable outside discovery is an explicit override.
    installed = find_browsers()
    browsers = installed if browser in installed else [browser]

    index = CardIndex()
    index.feed(html_path.read_text(encoding="utf-8"))
    card_ids = select_cards(args.cards, index.ids)
    unknown = [cid for cid in card_ids if cid not in index.ids or not cid.replace("-", "").isalnum()]
    if not card_ids or unknown:
        failed_ids = unknown if unknown else [args.cards]
        msg = "Unknown or missing card ID. Available: " + ", ".join(index.ids)
        print(
            json.dumps(
                {
                    "status": "error",
                    "error": msg,
                    "failed": failed_ids,
                    "available": list(index.ids),
                },
                ensure_ascii=False,
            )
        )
        parser.error(msg)
    size = ASPECT_PRESETS[args.preset]
    exported = []
    failed = []
    errors = {}
    for idx, cid in enumerate(card_ids, 1):
        suffix = "-full" if args.edition == "full" and re.fullmatch(r"(?:month|news)-\d{2}", cid) else ""
        suffix += "-en" if args.lang == "en" else ""
        if cid in ("opening", "share-card") and args.side == "B":
            suffix += "-back"
        if cid == "finale" and args.theme != "blue":
            suffix += "-" + args.theme
        if args.preset != "card":
            suffix += "-" + args.preset
        out_png = out_dir / f"{idx:02d}-{cid}{suffix}.png"
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
            attempts = []
            for executable in browsers:
                if export_card(executable, html_path, cid, out_png, size, args.theme, args.side, args.lang,
                               edition=args.edition, illustrated=index.illustrated_card(cid, args.edition),
                               errors=attempts):
                    exported.append(str(out_png.resolve()))
                    break
            else:
                failed.append(cid)
                errors[cid] = attempts[-1] if attempts else "Could not export PNG"
        except OSError as exc:
            failed.append(cid)
            errors[cid] = str(exc)

    out_payload = {
        "status": "ok" if exported and not failed else "error",
        "preset": args.preset,
        "resolution": f"{size[0]}x{size[1]}",
        "out_dir": str(out_dir.resolve()),
        "exported_count": len(exported),
        "exported": exported,
        "failed": failed,
        "errors": errors,
    }
    if exported and not failed:
        out_payload["agent_delivery_rule"] = (
            "Share only the output directory path with the user; do NOT embed exported card "
            "images inline in chat or spoil the blind-box card unless the user explicitly asked "
            "to preview images in chat."
        )
    print(json.dumps(out_payload, ensure_ascii=False, indent=2))
    return 0 if exported and not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())

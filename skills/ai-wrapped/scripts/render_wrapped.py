#!/usr/bin/env python3
"""Render AI Wrapped v8.7.0 as a standalone, offline story and Markdown archive."""

from __future__ import annotations

import argparse
import base64
import bisect
import calendar
import collections
import datetime as dt
import html
import json
import math
import os
import pathlib
import random
import re
import secrets
import sys
import urllib.parse
from typing import Any, Dict, List, Optional, Sequence

from collect_chats import FAMILY_LABELS, public_model_name, redact_text

ASSETS = pathlib.Path(__file__).resolve().parent.parent / "assets"

# Public editorial copy, separate from the chat metrics and author overrides.
ISSUES = json.loads((ASSETS / "chronicle-2026.json").read_text(encoding="utf-8"))
CARD_CATALOG: List[Dict[str, Any]] = json.loads((ASSETS / "cards" / "catalog.json").read_text(encoding="utf-8"))

_DISPLAY_CHARS_PATH = ASSETS / "fonts" / "wrapped-display.chars.txt"
_DISPLAY_GLYPHS = frozenset(_DISPLAY_CHARS_PATH.read_text(encoding="utf-8")) if _DISPLAY_CHARS_PATH.is_file() else frozenset()


def needs_sans_fallback(text: str) -> bool:
    """Return True when display text contains non-ASCII chars absent from wrapped-display.woff2."""
    if not text or not _DISPLAY_GLYPHS:
        return False
    for ch in text:
        cp = ord(ch)
        if cp < 128 or ch.isspace():
            continue
        if ch not in _DISPLAY_GLYPHS:
            return True
    return False


def _read_text_auto(path: pathlib.Path) -> str:
    """Read UTF-8, UTF-8 with BOM, or UTF-16 (Windows PowerShell Out-File) text safely."""
    raw = path.read_bytes()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    return raw.decode("utf-8-sig")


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


def _atomic_write_text(path: pathlib.Path, content: str) -> None:
    """Safely write UTF-8 text via sibling temp file and reject target symlinks/reparse points."""
    out_dir = path.parent.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / path.name
    if _is_link_or_reparse(target):
        raise OSError(f"Refusing to overwrite symlink or reparse point: {target}")
    tmp = out_dir / f".{path.name}.{os.getpid()}.{secrets.token_hex(4)}.tmp"
    try:
        tmp.write_text(content, encoding="utf-8")
        if _is_link_or_reparse(target):
            raise OSError(f"Refusing to overwrite symlink or reparse point: {target}")
        tmp.replace(target)
    finally:
        tmp.unlink(missing_ok=True)

MONTH_NAMES_EN = [
    "JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE",
    "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER",
]
MONTH_NAMES_SHORT = [
    "JAN", "FEB", "MAR", "APR", "MAY", "JUN",
    "JUL", "AUG", "SEP", "OCT", "NOV", "DEC",
]
MONTH_NAMES_CN = [
    "一月", "二月", "三月", "四月", "五月", "六月",
    "七月", "八月", "九月", "十月", "十一月", "十二月",
]

MONTH_THEMES = [
    # Authentic NetEase Cloud Music 2026 luminous night-jewel palette (night sky, horizon, accent)
    ("#08132b", "#163f7a", "#98dcff"),  # 01 Jan: Starlight Glacier Cobalt
    ("#190e2b", "#52235c", "#ffb8d6"),  # 02 Feb: Velvet Rose-Plum
    ("#082220", "#115049", "#94eccb"),  # 03 Mar: Matte Pine-Emerald
    ("#0f1536", "#313b82", "#c2c8ff"),  # 04 Apr: Starry Iris-Indigo
    ("#071d28", "#125068", "#84eef0"),  # 05 May: Deep Lagoon-Teal
    ("#150e34", "#3f2f7c", "#d4c0ff"),  # 06 Jun: Nocturnal Wisteria-Plum
    ("#091538", "#1d449b", "#a6d8ff"),  # 07 Jul: Royal Starry Cobalt
    ("#1b0d24", "#6b224b", "#ffc2d4"),  # 08 Aug: Berry Twilight-Crimson
    ("#0a162d", "#1e4673", "#a8dcff"),  # 09 Sep: Midnight Cerulean-Slate
    ("#111338", "#352f80", "#ffd994"),  # 10 Oct: Dusk Sapphire-Violet (contrasts golden moon)
    ("#140d30", "#3d2d75", "#d0bfff"),  # 11 Nov: Deep Amethyst-Indigo
    ("#1c0a1e", "#6c1d42", "#ffc4d2"),  # 12 Dec: Gala Ruby-Plum
]
APP_COLORS = ["#f7d97e", "#7ed6fa", "#c4b5ff", "#ff8fa3", "#7ee3be", "#b4c2de"]
HEATMAP_PALETTE = (
    "#204d78",  # 1: Deep Starlight Indigo-Blue
    "#267ba8",  # 2: Luminous Ocean Cerulean
    "#2fb0bd",  # 3: Glacier Turquoise
    "#4ce0be",  # 4: Aurora Mint-Emerald
    "#a7f2a8",  # 5: Starlight Seafoam-Lime
    "#ffe195",  # 6: Champagne Star-Gold
    "#ff8364",  # 7: Supernova Coral-Amber Peak
)
HEATMAP_CUTOFFS = (0.16, 0.32, 0.50, 0.68, 0.83, 0.93)
CINEMA_LOOPS = ("hero_horizon", "crystal_vinyl", "night_moon_sky")
PACK_VIDEO = "card_pack_open"
FAMILY_COLORS: Dict[str, str] = {
    "claude": "#F08A5D",
    "openai": "#7DE3FF",
    "gemini": "#B9A5FF",
    "deepseek": "#5EA6FF",
    "kimi": "#74EBD5",
    "qwen": "#FFB870",
    "minimax": "#FF8FB1",
    "other": "#8E9BB8",
}
DEFAULT_BRAND = {
    "id": "yushu",
    "studio_zh": "宇数工作室",
    "studio_en": "Yushu Studio",
    "account": "小宇Boi",
    "keyword": "AI年报",
    "url": "https://yushu-ing.github.io/ai-wrapped/",
    "repo_url": "https://github.com/yushu-ing/ai-wrapped",
    "qr_asset": "brand/yushu_qr.png",
}
NEWS_PHOTOS = {
    "01": "news/news_01.jpg",
    "02": "news/news_02.jpg",
    "03": "news/news_03.jpg",
    "04": "news/news_04.jpg",
    "05": "news/news_05.jpg",
}
NEWS_CAPTIONS = {
    "02": {"zh": "Codex CLI 产品资料图 · 后续版本", "en": "Codex CLI product image · later release"},
    "04": {"zh": "阿尔忒弥斯 2 号月球背面「地球落下」· NASA 公共领域实拍",
           "en": "Artemis II Earthset on the Far Side · NASA Public Domain"},
    "05": {"zh": "星舰第 5 飞资料图 · Steve Jurvetson · CC BY 2.0",
           "en": "Flight 5 archive · Steve Jurvetson · CC BY 2.0"},
}
POSTER_LAYOUTS = ("hero-stat", "orbital-ring", "cinematic-bleed",
                  "asymmetric-poster", "wave-sprint", "gala-climax")
READER_LAYOUTS = ("breaking-dispatch", "feature-hero", "dual-logo-clash",
                  "timeline-update", "clean-minimal-reader", "spotlight")


def month_layout(month: int, reader: bool = False) -> str:
    layouts = READER_LAYOUTS if reader else POSTER_LAYOUTS
    return layouts[(month - 1) % len(layouts)]


_ANSI_CSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
_CTRL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")


def _strip_ctrl(val: Any) -> str:
    """Strip ANSI CSI sequences and C0/C1 control characters except tab/LF/CR."""
    s = str(val if val is not None else "")
    if "\x1b" in s:
        s = _ANSI_CSI_RE.sub("", s)
    return _CTRL_CHARS_RE.sub("", s)


def esc(val: Any) -> str:
    return html.escape(_strip_ctrl(val), quote=True)


def excerpt(val: str, limit: int = 72) -> str:
    """Prefer an intact spoken phrase to a dangling URL or credential assignment."""
    text = " ".join(redact_text(val).split())
    head = re.split(r"(?i)(?:https?://|(?:openai_)?api(?:[_-]?key)?\s*[:：=]|\[REDACTED_)", text, 1)[0]
    if head != text:
        head = re.split(r"[:：]\s*(?:1\.|1、)", head, 1)[0].rstrip(" ：:，,。")
        return (head[:limit].rstrip() + "…") if head else "（隐私内容已省略）"
    return head[:limit].rstrip() + "…" if len(head) > limit else head


def excerpt_html(val: str, limit: int = 72) -> str:
    """Render an escaped excerpt with bilingual fallback when fully redacted."""
    out = excerpt(val, limit)
    if out == "（隐私内容已省略）":
        return ui("（隐私内容已省略）", "(Private content omitted)")
    return esc(out)


def fmt_num(n: int) -> str:
    if n >= 100_000_000:
        return f"{n / 100_000_000:.1f}亿"
    if n >= 100_000:
        return f"{n / 10_000:.1f}万"
    return f"{n:,}"


def fmt_chars_cn(n: int) -> str:
    if n >= 100_000_000:
        return fmt_num(n) + "字"
    if n >= 10_000_000:
        return f"{n / 10_000:,.0f}万字"
    if n >= 10_000:
        return f"{n / 10_000:.1f}万字"
    return f"{n:,}字"


def compact_english(n: int) -> str:
    if n < 100_000:
        return f"{n:,}"
    divisor, suffix = (10**9, "B") if n >= 10**9 else (10**6, "M") if n >= 10**6 else (10**3, "K")
    return f"{n / divisor:.1f}{suffix}"


def build_default_editorial(metrics: Dict[str, Any]) -> Dict[str, Any]:
    t = metrics["totals"]
    top_app = metrics["top_apps"][0]["label"] if metrics["top_apps"] else "AI"
    peak_m = metrics["peak_month"]["month"]
    peak_m_cn = MONTH_NAMES_CN[peak_m - 1] if 1 <= peak_m <= 12 else "这一年"

    months_ed: Dict[str, Dict[str, Any]] = {}
    # Pick at most ONE night-owl headline month (highest late-night ratio) so months don't repeat identical copy
    night_headline_month: Optional[int] = None
    best_night_ratio = 0.0
    for m in metrics["months"]:
        if m["active"] and m["month"] != peak_m and m["late_night_count"] >= max(8, int(m["user_messages"] * 0.25)):
            ratio = m["late_night_count"] / max(1, m["user_messages"])
            if ratio > best_night_ratio:
                best_night_ratio = ratio
                night_headline_month = m["month"]
    for m in metrics["months"]:
        mk = m["key"]
        idx = m["month"] - 1
        if not m["active"]:
            months_ed[mk] = {
                "headline": "离线充电 · 留白之月",
                "vibe": "留白",
                "topics": ["本月无本地记录"],
                "highlight": "本月未检测到本地 AI 聊天日志。如果你曾主要在 ChatGPT / Claude / DeepSeek 网页端对话，可通过 --import 导入导出包点亮这个月。",
                "summary": f"{MONTH_NAMES_CN[idx]}没有留下本地对话痕迹，也许是在离线生活，也许灵感都留在了网页端。",
            }
            continue

        top_a = m["top_apps"][0]["label"] if m["top_apps"] else "AI"
        projs = [x["name"] for x in m["top_projects"][:2] if x.get("name")]
        kws = [x["word"] for x in m["top_keywords"][:4] if x.get("word")]
        # Spoken keywords lead ("你常提到「…」"); blend at most 1 clean real repo name if distinct
        topics: List[str] = []
        seen_t = set()
        for w in kws:
            if w.lower() not in seen_t:
                topics.append(w)
                seen_t.add(w.lower())
            if len(topics) >= 3:
                break
        if len(topics) < 3:
            for proj_name in projs:
                if proj_name.lower() not in seen_t:
                    topics.append(proj_name)
                    seen_t.add(proj_name.lower())
                if len(topics) >= 3:
                    break
        elif projs and projs[0].lower() not in seen_t and len(projs[0]) <= 22:
            topics = topics[:2] + [projs[0]]
        if not topics:
            topics = ["多主题探索"]

        if m["month"] == peak_m and t["active_months"] >= 2:
            headline = f"{topics[0]}，聊得最多的一个月"
            vibe = "高峰"
        elif m["month"] == night_headline_month:
            headline = f"夜里还和 {top_a} 说了很多话"
            vibe = "夜猫子"
        elif len(m["top_apps"]) >= 2 and m["top_apps"][1]["share"] >= 0.2:
            headline = f"{m['top_apps'][0]['label']} × {m['top_apps'][1]['label']}"
            vibe = "多工具协作"
        else:
            headline = f"这个月，你常提到「{topics[0]}」"
            vibe = "专注"

        ls = m.get("longest_session") or {}
        if ls.get("turns", 0) >= 4 and ls.get("title"):
            clean_ls_title = re.sub(r"\[([^\]]+)\]\([^)]*\)?", r"\1", str(ls["title"]))
            clean_ls_title = re.sub(r"https?://", "", clean_ls_title).strip()
            highlight = f"{ls['date']} 在 {ls['app']} 连续深聊 {ls['turns']} 轮：《{clean_ls_title[:50]}》"
        elif m["peak_day"]["date"]:
            highlight = f"{m['peak_day']['date']} 是最忙的一天，你和 AI 互发了 {m['peak_day']['messages']} 条消息。"
        else:
            highlight = f"本月共开启 {m['sessions']} 段对话，留下 {fmt_chars_cn(char_split(m)[2])} 的思维轨迹。"

        summary = (
            f"{MONTH_NAMES_CN[idx]}你活跃了 {m['active_days']} 天，主力搭档是 {top_a}。"
            f"核心精力集中在「{' / '.join(topics[:2])}」"
            + (f"，凌晨时段也留下了 {m['late_night_count']} 次深夜追问。" if m["late_night_count"] >= 3 else "。")
        )
        # Choose a verifiable angle for each month when an editor has not
        # supplied a translation. Do not translate quotations or project names.
        apps = m["top_apps"]
        if m["month"] == peak_m and t["active_months"] >= 2:
            headline_en = "Your busiest month"
        elif apps and apps[0]["messages"] == m["total_messages"]:
            headline_en = f"Every message with {top_a}"
        elif len(apps) >= 2 and apps[1]["share"] >= .2:
            headline_en = f"{top_a} and {apps[1]['label']}"
        elif ls.get("turns", 0) >= 45:
            headline_en = f"{ls['turns']:,} turns in one chat"
        elif apps and apps[0]["share"] >= .9:
            headline_en = f"Mostly {top_a}"
        else:
            headline_en = f"{top_a} led the mix"
        peak = m["peak_day"]
        unit = "message" if peak["messages"] == 1 else "messages"
        highlight_en = f'{peak["date"]} was your busiest day, with {peak["messages"]:,} {unit}.'
        if 4 <= ls.get("turns", 0) < 45 and ls.get("date") and ls.get("app"):
            highlight_en = f'A chat with {ls["app"]} that began on {ls["date"]} ran for {ls["turns"]:,} turns.'
        chats = "chat" if m["sessions"] == 1 else "chats"
        days = "day" if m["active_days"] == 1 else "days"
        months_ed[mk] = {
            "headline": headline,
            "vibe": vibe,
            "topics": topics[:3],
            **({"topics_en": ["Multi-topic exploration"]} if topics == ["多主题探索"] else {}),
            "highlight": highlight,
            "summary": summary,
            "headline_en": headline_en,
            "highlight_en": highlight_en,
            "summary_en": (f'{m["sessions"]:,} {chats} over {m["active_days"]} active {days}. '
                           f'You and your AI tools exchanged {char_split(m)[2]:,} characters.'),
        }

    late_quote = ""
    if metrics["clock"]["late_night_moments"]:
        sorted_late = sorted(metrics["clock"]["late_night_moments"], key=lambda q: len(q.get("snippet", "")) > 38)
        lm = next((q for q in sorted_late if "00:00" <= q.get("time", "") <= "05:30" and q.get("snippet")), sorted_late[0])
        late_quote = f"{lm['date']} 凌晨 {lm['time']}，你还在 {lm['app']} 里追着「{lm['project'] or lm['title'] or lm['snippet'][:24]}」不放。"
    else:
        late_quote = f"你最常聊天的时段是 {metrics['clock']['peak_hour']:02d}:00。"

    period = f"{metrics['year']} 年" if metrics.get("target_year_int") else "这些年"
    subtitle = f"{period}，你和 {t['ai_apps_used']} 款 AI 一共聊了 {fmt_num(t['total_messages'])} 条消息。"
    letter = (
        f"{period}，你在 {t['active_days']} 个日子里打开 AI，敲下了 {fmt_chars_cn(t['user_chars'])}。"
        f"{peak_m_cn}，你们交换的消息最多。愿下一个让你好奇的问题，也有人陪你慢慢想。"
    )
    if not t["total_messages"]:
        subtitle = "这里还没有留下对话。等第一句提问，点亮第一颗星。"
        letter = "这一页，留给还没写下的问题。如果你的对话留在网页端，导入记录之后，再来看看那些日子。"
    if t["total_messages"]:
        subtitle_en = f'{t["total_messages"]:,} messages across {t["ai_apps_used"]} AI tools.'
        letter_en = (f'You came back on {t["active_days"]:,} days and wrote {t["user_chars"]:,} characters. '
                     f'Your busiest month was {MONTH_NAMES_EN[peak_m-1].title()}. '
                     'May you always have time to follow an unexpected question.')
    else:
        subtitle_en = "Your first question will light up this page."
        letter_en = "Your next question belongs here. Import your web chats to fill in more of your story."
    return {
        "hero_subtitle": subtitle,
        "hero_subtitle_en": subtitle_en,
        "year_end_letter_en": letter_en,
        "apps_commentary_en": (f'{top_app} accounted for {metrics["top_apps"][0]["share"]:.0%} of all messages.'
                               if metrics["top_apps"] else ""),
        "clock_commentary_en": f'Your busiest hour began at {metrics["clock"]["peak_hour"]:02d}:00.',
        "catchphrase_commentary_en": "It only takes a few words to recognize your voice.",
        "apps_commentary": f"和 {top_app} 聊过的那些问题，占了这份记录的 {metrics['top_apps'][0]['share']:.0%}。" if metrics["top_apps"] else "",
        "clock_commentary": late_quote,
        "catchphrase_commentary": "有些话，读到第二遍，就听得出你的语气。",
        "year_end_letter": letter,
        "months": months_ed,
    }


def _clean_str_list(val: Any) -> Optional[List[str]]:
    if isinstance(val, str):
        s = val.strip()
        return [s] if s else None
    if isinstance(val, list):
        out = [str(x).strip() for x in val if isinstance(x, (str, int, float)) and str(x).strip()]
        return out or None
    return None


def _normalize_month_key(raw_key: Any) -> Optional[str]:
    """Normalize '3', '03', '2026-03', '3月', '03月' safely (never crash on superscripts like '²')."""
    s = str(raw_key if raw_key is not None else "").strip()
    if not s:
        return None
    if s.isdecimal():
        n = int(s)
        return f"{n:02d}" if 1 <= n <= 12 else None
    m = re.fullmatch(r"(?:20\d{2}[-/.])?0?(\d{1,2})月?", s)
    if m and m.group(1).isdecimal():
        n = int(m.group(1))
        return f"{n:02d}" if 1 <= n <= 12 else None
    return None


def merge_editorial(default_ed: Dict[str, Any], custom_ed: Optional[Dict[str, Any]],
                    diagnostics: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if not isinstance(custom_ed, dict) or not custom_ed:
        return default_ed
    merged = dict(default_ed)
    known_top = {
        "hero_subtitle", "hero_subtitle_en", "apps_commentary", "apps_commentary_en",
        "clock_commentary", "clock_commentary_en", "catchphrase_commentary",
        "catchphrase_commentary_en", "personality_verdict", "personality_verdict_en",
        "year_end_letter", "year_end_letter_en", "top_topics", "top_topics_en",
        "opening_snippet", "late_night_quote", "months", "note",
    }
    applied_months: List[str] = []
    warnings: List[str] = []
    for k, v in custom_ed.items():
        if k == "months":
            pairs: List[tuple[Any, Any]] = []
            if isinstance(v, dict):
                pairs = list(v.items())
            elif isinstance(v, list):
                for item in v:
                    if isinstance(item, dict):
                        mk = item.get("key") or item.get("month")
                        pairs.append((mk, item))
                    else:
                        warnings.append(f"Ignored non-object entry in editorial months list: {type(item).__name__}")
            else:
                warnings.append(f"Ignored invalid editorial 'months' type: {type(v).__name__}")
            m_out = dict(default_ed["months"])
            for mk, mv in pairs:
                norm_mk = _normalize_month_key(mk)
                if not norm_mk or norm_mk not in m_out or not isinstance(mv, dict):
                    warnings.append(f"Ignored unrecognized editorial month entry: {mk!r}")
                    continue
                base_m = dict(m_out[norm_mk])
                changed = False
                for kk, vv in mv.items():
                    if kk in ("key", "month") or vv is None or vv == "":
                        continue
                    if kk in ("topics", "topics_en"):
                        cleaned = _clean_str_list(vv)
                        if cleaned:
                            base_m[kk] = cleaned
                            changed = True
                    elif kk == "chronicle":
                        if isinstance(vv, (bool, str, dict)):
                            base_m[kk] = vv
                            changed = True
                    elif isinstance(vv, (str, int, float)):
                        base_m[kk] = str(vv)
                        changed = True
                if changed and norm_mk not in applied_months:
                    applied_months.append(norm_mk)
                m_out[norm_mk] = base_m
            merged["months"] = m_out
        elif k in ("top_topics", "top_topics_en"):
            cleaned = _clean_str_list(v)
            if cleaned:
                merged[k] = cleaned
        elif isinstance(v, (str, int, float)) and str(v) != "":
            merged[k] = str(v)
            if k not in known_top:
                warnings.append(f"Unknown top-level editorial key: {k!r}")
        elif k not in known_top:
            warnings.append(f"Ignored unknown editorial key: {k!r}")
    if diagnostics is not None:
        diagnostics["applied_months"] = sorted(applied_months)
        diagnostics["warnings"] = warnings
    return merged


def icon(name: str) -> str:
    return (f'<svg class="icon" fill="none" stroke="currentColor" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
            f'<use href="#i-{name}"/></svg>')


def landscape(month: int, extra: str = "") -> str:
    j = month - 1
    return (f'<span aria-hidden="true" class="landscape {extra}" '
            f'style="--x:{j % 4 * 100 / 3:g}%;--y:{j // 4 * 50}%"></span>')


def count(value: Any) -> str:
    """The final, copyable label exists even without JS, including decimal units."""
    label = f"{value:,}" if isinstance(value, int) else str(value)
    raw = re.sub(r"[^0-9.+-]", "", label)
    return (f'<span class="counter" data-final="{esc(label)}" data-count="{esc(raw)}">'
            f'<span>{esc(label)}</span></span>')


def counted_text(text: str) -> str:
    """Mark numbers in authored display copy without treating model or product versions as statistics."""
    num_re = r"(?<![A-Za-z0-9.])(?<![A-Za-z]-)(\d+(?:,\d{3})*(?:\.\d+)?[万亿%]?)(?![A-Za-z0-9])"
    out: List[str] = []
    for idx, chunk in enumerate(MODEL_LABEL.split(text)):
        if idx % 2:
            out.append(esc(chunk))
        else:
            pieces = re.split(num_re, chunk)
            out.append("".join(count(part) if i % 2 else esc(part) for i, part in enumerate(pieces)))
    return "".join(out)


def language_switch() -> str:
    """A single unobtrusive toolbar control, outside the artwork."""
    return ('<button type="button" id="language" title="切换到英语" aria-label="切换到英语">'
            '<svg viewBox="0 0 24 24" aria-hidden="true" class="icon" fill="none" stroke="currentColor" stroke-width="1.65">'
            '<circle cx="12" cy="12" r="9.5"/><ellipse cx="12" cy="12" rx="4.25" ry="9.5"/>'
            '<path d="M2.8 9h18.4M2.8 15h18.4"/></svg>'
            '<span>中文</span></button>')


def ui(zh: str, en: str) -> str:
    """Translate interface copy only. Neither language is parsed as HTML."""
    return f'<span class="ui" data-en="{esc(en)}">{esc(zh)}</span>'


def edition_html(zh: str, en: str) -> str:
    """Two formatted phrases assembled by the renderer, with escaped inputs."""
    return f'<span data-edition="zh" lang="zh-CN">{zh}</span><span data-edition="en" lang="en">{en}</span>'


def counted_pair(zh: str, en: str) -> str:
    return edition_html(counted_text(zh), counted_text(en))


def local_list(zh: list, en: Optional[list], tag: str, limit: int) -> str:
    """Keep the original names when an editor supplied no translation."""
    if not en:
        return "".join(f"<{tag}>{esc(name)}</{tag}>" for name in zh[:limit])
    return "".join(f'<{tag} data-edition="{lang}">{esc(name)}</{tag}>'
                   for lang, items in (("zh", zh), ("en", en)) for name in items[:limit])


def _as_of_date(metrics: Dict[str, Any]) -> Optional[dt.date]:
    raw = metrics.get("as_of")
    if not raw or not isinstance(raw, str):
        return None
    s = raw.strip()
    if s.endswith(("Z", "z")):
        s = s[:-1] + "+00:00"
    try:
        return dt.datetime.fromisoformat(s).date()
    except ValueError:
        try:
            return dt.date.fromisoformat(s[:10])
        except ValueError:
            return None


def month_news(metrics: Dict[str, Any], month: int, entry: Dict[str, Any]) -> Dict[str, Any]:
    """Issue text is editorial material, never inferred from the reader's activity."""
    item = entry.get("chronicle")
    if item is False:
        return {}
    issue = {}
    if metrics.get("target_year_int") == 2026:
        cutoff_d = _as_of_date(metrics)
        if cutoff_d is None or cutoff_d.year > 2026 or (cutoff_d.year == 2026 and month <= cutoff_d.month):
            issue = ISSUES.get(f"{month:02d}", {})
    if not item:
        return issue
    # A custom news item replaces the whole original story. This avoids pairing
    # a custom headline with unrelated stock reporting or the wrong brand.
    if isinstance(item, str):
        item = {"zh": item, "en": item}
    if not isinstance(item, dict):
        return issue
    zh, en = item.get("zh") or item.get("en"), item.get("en") or item.get("zh")
    if not (zh and en):
        return issue
    # Never inherit a publication day or a quotation from an unrelated issue.
    year = metrics.get("target_year_int")
    date = item.get("date") or (f"{year}.{month:02d}" if year else "")
    custom = {"brands": [str(item.get("brand", ""))], "date": str(date)}
    for lang, text in (("zh", zh), ("en", en)):
        focus = item.get("highlight", "")
        if isinstance(focus, dict):
            focus = focus.get(lang, "")
        custom[lang] = {"brief": str(text), "focus": [str(focus)] if focus else []}
    return custom


# Keep model names and version numbers intact in both previews and full stories.
MODEL_LABEL = re.compile(
    r"(GPT-(?:4o|Ada|\d+(?:\.\d+)?(?: (?:Astra|Terra|Sol)|-Codex)?)|"
    r"ChatGPT Images 2\.0|ChatGPT Atlas|DeepSeek[- ]V4(?:-(?:Pro|Flash))?|"
    r"(?:DeepSeek-)?V4-(?:Pro|Flash)|Gemini [34](?:\.\d)?(?: (?:Argon|Neon|Flash|Pro))?|"
    r"Claude (?:Opus |Sonnet |Haiku |Fable |Mythos )?\d+(?:\.\d+)?|(?:Opus|Sonnet|Haiku|Fable|Mythos) \d+(?:\.\d+)?|"
    r"iPhone 18 Pro|iPhone Duo|iOS \d+|Llama \d+(?:\.\d+)?|A(?:18|20) Pro|MacBook Neo|Intel 18A|Vera Rubin|HBM4|"
    r"High-NA EUV|Jiuzhang 4\.0|Flight \d+|MiniMax-M\d+|Re\(s\) > 7/8|"
    r"WorkBuddy|QClaw|Lean 4|Kimi K2\.6|Grok 4\.5|GPT Image 2|Antigravity 2\.0|"
    r"\d{4} 年(?:\s*\d{1,2} 月)?|(?:\d{1,2} 月 )?\d{1,2} 日|\d{1,2} 月|\d+ 万星|9,000 万美元)"
)


def press_names(text: str) -> str:
    return "".join(f'<span class="model-name">{esc(word)}</span>' if i % 2 else esc(word)
                   for i, word in enumerate(MODEL_LABEL.split(text)))


def press_copy(text: str, article: Dict[str, Any]) -> str:
    """Match literal phrases in plain text. Only the renderer may emit markup."""
    ink = [word for word in article.get("focus", []) if word and word in text]
    if not ink:
        return press_names(text)
    segments = re.split("(" + "|".join(map(re.escape, ink)) + ")", text)
    return "".join(f'<mark class="hl">{esc(part)}</mark>' if i % 2 else press_names(part)
                   for i, part in enumerate(segments))


def press_date(issue: Dict[str, Any]) -> str:
    return f'<span class="press-date">{esc(issue["date"])}</span>' if issue.get("date") else ""


def issue_month(month: int) -> str:
    return f'<strong class="issue-month">{ui(f"{month:02d} 月", MONTH_NAMES_EN[month-1].title())}</strong>'


def jump_active(month: Optional[int], extra: str = "") -> str:
    if not month:
        return ""
    label = f"直达 {month} 月发力期"
    content = ui(label, f"Jump to {MONTH_NAMES_EN[month-1].title()}")
    return (f'<button type="button" class="jump-active {extra}" data-to="month-{month:02d}">'
            f'{content}<span aria-hidden="true"> →</span></button>')


def issue_echo(issue: Dict[str, Any], include_flight: bool = True) -> str:
    """Render monthly Starship flight status and/or short-lived project callbacks."""
    strips = []
    flight = issue.get("flight") if include_flight else None
    if isinstance(flight, dict):
        zh, en = flight.get("zh") or {}, flight.get("en") or {}
        if zh.get("text") and en.get("text"):
            status = flight.get("status")
            kind = status if status in ("fail", "mixed", "ok") else "fail"
            badge = ui(zh.get("badge", ""), en.get("badge", ""))
            copy = edition_html(press_names(zh["text"]), press_names(en["text"]))
            strips.append(f'<aside class="echo-strip flight-strip" data-kind="{kind}"><b>{badge}</b><span class="echo-text">{copy}</span></aside>')
    echo = issue.get("echo")
    if isinstance(echo, dict):
        zh, en = echo.get("zh") or {}, echo.get("en") or {}
        if zh.get("text") and en.get("text"):
            kind = "launch" if echo.get("kind") == "launch" else "sunset"
            badge = ui(zh.get("badge", ""), en.get("badge", ""))
            copy = edition_html(press_names(zh["text"]), press_names(en["text"]))
            strips.append(f'<aside class="echo-strip" data-kind="{kind}"><b>{badge}</b><span class="echo-text">{copy}</span></aside>')
    if not strips:
        return ""
    if len(strips) == 1:
        return strips[0]
    return f'<div class="echo-stack">{"".join(strips)}</div>'


def issue_card(month: int, year: str, issue: Dict[str, Any]) -> str:
    """An offline reader with the month and date above the story."""
    header = (f'<header class="reader-bar">{issue_month(month)}{press_date(issue)}'
              '<i class="traffic" aria-hidden="true"></i></header>')
    brands = [logo(brand) for brand in dict.fromkeys(issue["brands"]) if brand]
    logos = "".join(brands)
    if "paragraphs" not in issue["zh"]:
        title = edition_html(*(press_copy(issue[lang]["brief"], issue[lang]) for lang in ("zh", "en")))
        return header + f'<div class="custom-issue">{logos}<h2>{title}</h2></div>'

    art = ""
    layout = month_layout(month, reader=True)
    if layout == "feature-hero" and brands:
        art = f'<span class="reader-hero" aria-hidden="true">{brands[0]}</span>'
        logos = "".join(brands[1:])
    elif layout == "dual-logo-clash" and len(brands) >= 2:
        art = f'<span class="reader-duo" aria-hidden="true">{brands[0]} × {brands[1]}</span>'
        logos = "".join(brands[2:])
    category = ui(issue["zh"]["desk"], issue["en"]["desk"])
    if logos:
        logos = f'<span class="press-brands">{logos}</span>'
    meta = (f'<div class="reader-meta">{logos}'
            f'{category}</div>')
    # Both translations share one inline image rule. A product screenshot or
    # an earlier flight should never be mistaken for the dated event above.
    photo = ""
    key = f"{month:02d}"
    if str(year) == "2026" and key in NEWS_PHOTOS and (ASSETS / NEWS_PHOTOS[key]).is_file():
        photo = f'<div class="news-hero" data-photo="{key}" aria-hidden="true"></div>'
    bodies = []
    for language, tag in (("zh", "zh-CN"), ("en", "en")):
        article = issue[language]
        picture = photo
        if photo and key in NEWS_CAPTIONS:
            picture = (f'<figure>{photo}<figcaption>{esc(NEWS_CAPTIONS[key][language])}'
                       '</figcaption></figure>')
        paragraphs = "".join(f'<p>{press_copy(text, article)}</p>' for text in article["paragraphs"])
        bodies.append(f'<div class="reader-copy" data-edition="{language}" lang="{tag}">'
                      f'<div class="reader-title"><h2>{esc(article["title"])}</h2>'
                      f'<h3>{press_names(article["deck"])}</h3>{art}</div>{picture}{paragraphs}</div>')
    return header + f'<div class="reader-body">{meta}{"".join(bodies)}{issue_echo(issue)}</div>'


def calendar_year(metrics: Dict[str, Any]) -> int:
    # ALL-TIME folds matching dates together, including Feb 29.
    return metrics.get("target_year_int") or 2000


def calendar_counts(metrics: Dict[str, Any]) -> Dict[str, int]:
    counts: Dict[str, int] = collections.Counter()
    year = metrics.get("target_year_int")
    for date, total in metrics["daily_heatmap"].items():
        if not year or str(year) == date[:4]:
            counts[date[5:]] += total
    return counts


def _heatmap_tone(value: int, mx: int, nonzero: Sequence[int]) -> str:
    """Map an active day's message count to a 7-tier Aurora-to-Supernova spectrum."""
    if value <= 0:
        return "#ffffff1a"
    if value >= mx:
        return HEATMAP_PALETTE[-1]
    n = len(nonzero)
    if n >= 8 and nonzero[-1] > nonzero[0]:
        lo = bisect.bisect_left(nonzero, value)
        hi = bisect.bisect_right(nonzero, value)
        rank = (lo + hi - 1) / (2.0 * (n - 1))
        for idx, cut in enumerate(HEATMAP_CUTOFFS):
            if rank < cut:
                return HEATMAP_PALETTE[idx]
        return HEATMAP_PALETTE[-1]
    tone = math.sqrt(value / max(1, mx))
    idx = min(len(HEATMAP_PALETTE) - 1, int(tone * len(HEATMAP_PALETTE)))
    return HEATMAP_PALETTE[idx]


def render_heatmap_svg(metrics: Dict[str, Any]) -> str:
    """Start a fresh Monday-aligned grid in July, doubling the space per week."""
    year = calendar_year(metrics)
    daily = calendar_counts(metrics)
    mx = max(daily.values(), default=1) or 1
    nonzero = sorted(v for v in daily.values() if v > 0)
    cells, labels = [], []
    step, cell, gap_y = 17, 14, 166
    halves = (
        (dt.date(year, 1, 1), dt.date(year, 6, 30), 0),
        (dt.date(year, 7, 1), dt.date(year, 12, 31), gap_y),
    )
    max_cols = 0
    for band_idx, (start, end, y0) in enumerate(halves):
        length = (end - start).days + 1
        cols = math.ceil((length + start.weekday()) / 7)
        max_cols = max(max_cols, cols)
        for day in range(length):
            date = start + dt.timedelta(days=day)
            week, row = divmod(day + start.weekday(), 7)
            x = step * week + 2
            y = y0 + 28 + row * step
            if date.day == 15:
                labels.append(
                    f'<text x="{x+7}" y="{y0+18}" data-en="{MONTH_NAMES_SHORT[date.month-1]}">{date.month}月</text>')
            value = daily.get(date.strftime("%m-%d"), 0)
            fill = _heatmap_tone(value, mx, nonzero)
            when = date.isoformat() if metrics.get("target_year_int") else date.strftime("%m-%d")
            wave = (band_idx * 27 + week) * 14 + row * 24
            cells.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="3.5" fill="{fill}" '
                         f'style="--wave:{wave}ms">'
                         f'<title data-en="{when} · {value:,} messages">{when} · {value:,} 条消息</title></rect>')
    total_days = 366 if calendar.isleap(year) else 365
    width = max_cols * step + 2
    height = gap_y * 2 - 14
    return (f'<svg class="heatmap-svg" viewBox="0 0 {width} {height}" role="img" '
            f'aria-label="{total_days} 天星光热力图" data-en-label="{total_days}-day activity chart">{"".join(labels)}{"".join(cells)}</svg>')


def render_busiest_calendar_html(bday: Dict[str, Any]) -> str:
    if not bday["date"]:
        return ""
    d = dt.date.fromisoformat(bday["date"])
    cells = [f'<span class="weekday" data-en="{day}">{w}</span>' for w, day in zip("一二三四五六日", "MTWTFSS")]
    for week in calendar.Calendar().monthdayscalendar(d.year, d.month):
        for day in week:
            css = ' class="focus" aria-current="date"' if day == d.day else ""
            cells.append(f'<span{css}>{day or ""}</span>')
    return (f'<div class="calendar"><b data-en="{MONTH_NAMES_EN[d.month-1].title()} {d.year}">{d.year} 年 {d.month} 月</b>'
            f'<div class="cal-grid">{"".join(cells)}</div></div>')


def light_tracks(metrics: Dict[str, Any]) -> str:
    daily = calendar_counts(metrics)
    # Ten bands per month. The last band includes every remaining day after the 27th.
    bins = [[sum(daily.get(f"{m:02d}-{d:02d}", 0) for d in range(day, day+3 if day < 28 else 32))
             for day in range(1, 29, 3)] for m in range(1, 13)]
    mx = max(max(row) for row in bins) or 1
    peak = metrics["peak_month"]["messages"] or 1
    rows = "".join(f"<span>{d:02d}</span>" for d in range(1, 29, 3))
    tracks = [f'<div aria-hidden="true" class="dates"><b data-en="Day">日</b><div>{rows}</div></div>']
    for i, m in enumerate(metrics["months"]):
        key = m["key"]
        total = m["total_messages"]
        dots = []
        for j, value in enumerate(bins[i]):
            if not value:
                continue
            power = (value / mx) ** .48
            intensity = .6 * power + .4 * math.sqrt(total / peak)
            hue = ("255,182,89", "124,151,255", "160,127,255", "79,216,255", "255,150,91")[j % 5]
            day = 1+j*3
            last = min(calendar.monthrange(calendar_year(metrics), i+1)[1], day+2 if j < 9 else 31)
            dots.append(
                f'<i class="light" style="--row:{j*10+5}%;--band:{j};--rgb:{hue};--r:{7+power*30:.1f}px;'
                f'--intensity:{.42+intensity*.58:.2f}" title="{i+1} 月 {day}–{last} 日 · {value:,} 条" '
                f'data-en-title="{MONTH_NAMES_SHORT[i].title()} {day}–{last} · {value:,} messages"></i>')
        css = "peak" if total == peak else "live" if total else ""
        destination = f"month-{key}"
        tracks.append(
            f'<button data-to="{destination}" class="string {css}" style="--i:{i}" '
            f'aria-label="{i+1} 月 · {total:,} 条消息" title="{i+1} 月 · {total:,} 条消息" '
            f'data-en-label="{MONTH_NAMES_EN[i].title()} · {total:,} messages">'
            f'<b>{key}</b><span class="filament"><span class="pulse">{"".join(dots)}</span></span></button>')
    return f'<div class="matrix rise">{"".join(tracks)}</div>'


def night_city(metrics: Dict[str, Any]) -> str:
    months = metrics["months"]
    enriched = all("night_messages" in m for m in months)
    values = [m["night_messages" if enriched else "late_night_count"] for m in months]
    mx = max(values) or 1
    colors = ("#93befc", "#c5b1ff", "#ffc397", "#ffe5a6")
    rng = random.Random(714)
    # Two distant, unlit silhouettes recede behind the twelve data columns.
    blocks = ['<defs><linearGradient id="haze" x2="0" y2="1">'
              '<stop stop-color="#a58cef" stop-opacity="0"/>'
              '<stop offset="1" stop-color="#ad90ff" stop-opacity=".4"/></linearGradient></defs>'
              '<path d="M0 66H420V161H0Z" fill="url(#haze)"/>']
    for layer, tone in enumerate(("#423963", "#2f2851")):
        x, path = 0, "M0 161"
        while x < 420:
            width = rng.randint(6, 21)
            roof = rng.randrange(102+layer*20, 152)
            path += f"V{roof}H{min(x+width,420)}"
            x += width
        blocks.append(f'<path d="{path}V161Z" fill="{tone}"/>')
    towers = []
    for i, val in enumerate(values):
        x = i*35+5
        power = math.sqrt(val/mx)
        floors = 3 + round(24*power)
        h = 5*floors+5
        y = 161-h
        # Three unlit foundation floors keep zero months distinct from missing labels.
        windows = [[], [], []]
        lit = set(rng.sample(range(floors*4), max(1, round(floors*4*(.12+.43*power))) if val else 0))
        for w in range(floors*4):
            k = (1 if rng.random() < .77 else 2) if w in lit else 0
            windows[k].append(f'M{x+3+(w%4)*5} {y+3+w//4*5}h3v3h-3Z')
        color = colors[i % len(colors)]
        unit = "条" if enriched else "次"
        # Composite a fixed-size HTML layer instead of re-evaluating an SVG
        # group's object bounding box on every frame of the vertical reveal.
        glints = (f'<path class="blink" d="{"".join(windows[2])}" fill="#fff5e4"/>'
                  if windows[2] else "")
        tooltip = f'{MONTH_NAMES_EN[i].title()} · {val:,} {"messages" if enriched else "questions"}'
        towers.append(
            f'<span class="tower" style="--i:{i};left:{x/420:.5%}">'
            f'<svg viewBox="{x} {y} 24 {h}"><title data-en="{tooltip}">{i+1} 月 · {val:,} {unit}</title>'
            f'<rect x="{x}" y="{y}" width="24" height="{h}" fill="#100d27"/>'
            f'<path d="{"".join(windows[0])}" fill="#241e42"/>'
            f'<path d="{"".join(windows[1])}" stroke="{color}" stroke-width="2" stroke-opacity=".2" fill="{color}"/>'
            f'{glints}</svg></span>')
        blocks.append(
            f'<text class="tower-number" x="{x+12}" y="{y-6}">{fmt_num(val) if val else "·"}</text>'
            f'<text x="{x+12}" y="178">{i+1:02d}</text>')
    return ('<div class="city rise"><div class="skyline-caption">'
            f'<b>{ui("逐月夜间消息", "Monthly night messages")}</b>'
            f'<span>{ui("01–12 月", "Months 01–12")}</span></div><div class="buildings">'
            '<svg viewBox="0 0 420 184" class="skyline" role="img" aria-label="逐月夜间亮灯楼群" data-en-label="Night activity by month">'
            + "".join(blocks) + "</svg>" + "".join(towers) + "</div></div>")


def smooth_line(pts: Sequence[tuple]) -> str:
    # Horizontal tangents interpolate the observations without overshooting a peak.
    curve = f"M{pts[0][0]:.2f} {pts[0][1]:.2f}"
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        mid = (x0+x1)/2
        curve += f"C{mid:.2f} {y0:.2f} {mid:.2f} {y1:.2f} {x1:.2f} {y1:.2f}"
    return curve


def rhythm(hourly: Sequence[int], peak: int, quiet_window: Optional[Dict[str, Any]] = None) -> str:
    mx = max(hourly) or 1
    pts = [(10+17.4*i, 50-42*val/mx) for i, val in enumerate(hourly)]
    curve = smooth_line(pts)
    px, py = pts[peak]
    quiet_svg = ""
    if quiet_window and int(quiet_window.get("length") or 0) >= 3:
        q_from = int(quiet_window["from"]) % 24
        q_len = int(quiet_window["length"])
        spans = ([(q_from, 24), (0, q_from + q_len - 24)] if q_from + q_len > 24 else [(q_from, q_from + q_len)])
        rects = []
        for s_h, e_h in spans:
            x0 = 10 + 17.4 * s_h
            x1 = 10 + 17.4 * min(23, e_h) + (8.7 if e_h >= 24 else 0)
            if x1 > x0:
                rects.append(f'<rect class="quiet-band" x="{x0:.1f}" y="4" width="{x1 - x0:.1f}" height="49" rx="3"/>')
        quiet_svg = "".join(rects)
    ticks = "".join(f'<text x="{pts[i][0]:g}" y="68">{i:02d}</text>' for i in (0, 4, 8, 12, 16, 20, 23))
    dots = "".join(f'<circle class="hour" style="--i:{i}" cx="{x:g}" cy="{y:.2f}" r="{4.2 if i==peak else 2.0}" '
                   f'fill="{"#ffe7a8" if i==peak else "#cbc5f9"}"><title data-en="{i:02d}:00 · {hourly[i]:,} messages">{i:02d}:00 · {hourly[i]:,} 条</title></circle>'
                   for i, (x, y) in enumerate(pts))
    return (f'<svg class="rhythm" viewBox="0 0 420 72" role="img" aria-label="24 小时消息曲线" data-en-label="Messages by hour">'
            '<defs><linearGradient id="ink" x2="0" y2="1"><stop stop-color="#d5b6ff" stop-opacity=".46"/>'
            '<stop offset="1" stop-color="#a394f7" stop-opacity="0"/></linearGradient></defs>'
            f'{quiet_svg}<path class="wash" d="{curve}V53H10Z" fill="url(#ink)"/>'
            f'<path class="trace" d="{curve}" pathLength="1" fill="none" stroke="#d9c8ff" stroke-width="2.1"/>'
            f'<path class="comet" d="{curve}" pathLength="1" fill="none" stroke="#fffbe0" '
            f'stroke-width="4.5" stroke-linecap="round" stroke-dasharray=".002 1"/>'
            f'{dots}<circle class="beacon" cx="{px:g}" cy="{py:.2f}" r="5.8" fill="none" stroke="#ffe290" stroke-width="1.6"/>{ticks}</svg>')


def daily_sparkline(metrics: Dict[str, Any], month: int, wide: bool = False) -> str:
    daily = calendar_counts(metrics)
    n = calendar.monthrange(calendar_year(metrics), month)[1]
    values = [daily.get(f"{month:02}-{day:02}", 0) for day in range(1, n+1)]
    peak = max(values)
    if not peak:
        return ""
    baseline, height = (104, 74) if wide else (48, 44)
    pts = [(3+410*i/(n-1), baseline-height*val/peak) for i, val in enumerate(values)]
    line = smooth_line(pts)
    day = values.index(peak)
    x, y = pts[day]
    marks = "".join(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="1.5">'
                    f'<title data-en="{MONTH_NAMES_SHORT[month-1].title()} {i+1} · {values[i]:,} messages">{month} 月 {i+1} 日 · {values[i]:,} 条</title></circle>'
                    for i, (x, y) in enumerate(pts))
    crest = ""
    if wide:
        # Keep labels for the first and last days clear of the crop as well.
        tx = max(65, min(351, x))
        crest = (f'<circle class="beacon" cx="{x:.2f}" cy="{y:.2f}" r="5.6" fill="none" stroke="#ffe8a0"/>'
                 f'<text class="summit" x="{tx:.2f}" y="17" text-anchor="middle" data-en="Day {day+1} · {compact_english(peak)}">{day+1} 日 · {fmt_num(peak)} 条</text>')
    return (f'<svg class="sparkline" viewBox="0 0 416 {baseline+4}" role="img" '
            f'aria-label="{month} 月每日消息量，{day+1} 日最多，共 {peak:,} 条" '
            f'data-en-label="{MONTH_NAMES_EN[month-1].title()} activity. Peak of {peak:,} messages on day {day+1}.">'
            f'<defs><linearGradient id="tide-{month}" x2="0" y2="1">'
            '<stop stop-color="currentColor" stop-opacity=".46"/>'
            '<stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs>'
            f'<path class="wash" d="{line}V{baseline+3}H3Z" fill="url(#tide-{month})"/>'
            f'<path class="trace" d="{line}" pathLength="1" stroke="currentColor" stroke-width="1.65" fill="none"/>'
            f'<g class="wash" fill="currentColor">{marks}</g>'
            f'<circle class="crest" cx="{x:.2f}" cy="{y:.2f}" r="3.3" fill="#fff2b4"/>{crest}</svg>')


def cinema_video(loop_key: str) -> str:
    return (f'<video class="cinema-bg" data-loop="{loop_key}" loop muted '
            f'playsinline preload="none" aria-hidden="true"></video>')


# Resolve names to a finite set of local assets. No chat-derived filenames.
BRANDS = (
    (r"antigravity", "antigravity"), (r"pi(?:$|[-_ ]agent)", "pi"),
    (r"codex|openai|chatgpt|gpt|o[134](?:[-._]|$)|ada", "openai"),
    (r"gemini|bard", "gemini"), (r"google", "google"),
    (r"claude|opus|sonnet|haiku", "claude"), (r"anthropic", "anthropic"),
    (r"deepseek", "deepseek"), (r"kimi[-_ ]code", "kimi-app"),
    (r"kimi|k[23](?:[-.]|$)", "kimi"), (r"moonshot", "moonshot"),
    (r"qwen", "qwen"), (r"grok", "grok"), (r"cursor", "cursor"),
    (r"opencode", "opencode"), (r"openclaw|clawdbot|moltbot", "openclaw"),
    (r"hermes|nous", "nous"), (r"ollama", "ollama"), (r"cline", "cline"),
    (r"meta|muse|llama", "meta"), (r"mistral|mixtral|codestral", "mistral"),
    (r"github|copilot", "github"), (r"spacex|starship", "spacex"),
    (r"apple|iphone|macbook|siri", "apple"), (r"nvidia|rubin|gtc", "nvidia"),
    (r"intel|asml|panther", "intel"), (r"nasa|artemis", "nasa"),
    (r"rockstar|gta", "rockstar"),
)


def brand_key(value: str) -> str:
    slug = value.strip().lower().rsplit("/", 1)[-1]
    return next((name for pattern, name in BRANDS if re.match(pattern, slug)), "")


def logo(value: str) -> str:
    name = brand_key(value)
    if not name:
        return f'<span class="brand initial" aria-hidden="true">{esc(value.strip()[:1].upper())}</span>'
    return (f'<svg class="brand" data-brand="{name}" viewBox="0 0 24 24" aria-hidden="true">'
            f'<use href="#brand-{name}"/></svg>')


def brand_symbols(pages: str) -> str:
    """Include each referenced logo once, even with several models from the same family."""
    keys = set(re.findall(r'href="#brand-([a-z-]+)"', pages))
    symbols = []
    for key in sorted(keys.intersection(name for _, name in BRANDS)):
        box = "0 0 24 24"
        if key == "pi":
            body = '<text x="12" y="20" text-anchor="middle" font-family="Georgia,serif" font-size="28">π</text>'
        elif key in ("antigravity", "kimi-app"):
            data = base64.b64encode((ASSETS / "logos" / f"{key}.png").read_bytes()).decode("ascii")
            body = f'<image width="24" height="24" href="data:image/png;base64,{data}"/>'
        else:
            # Keep the original drawing coordinates, gradients and fill rules.
            source = (ASSETS / "logos" / f"{key}.svg").read_text(encoding="utf-8")
            box = re.search(r'viewBox="([0-9. ]+)"', source)[1]
            body = re.sub(r"<title>.*?</title>", "", source.split(">", 1)[1].rsplit("</svg>", 1)[0])
            if 'fill-rule="evenodd"' in source.partition(">")[0]:
                body = f'<g fill-rule="evenodd">{body}</g>'
        symbols.append(f'<symbol id="brand-{key}" fill="currentColor" viewBox="{box}">{body}</symbol>')
    license_text = (ASSETS / "logos/LICENSE").read_text(encoding="utf-8")
    return ('<svg width="0" height="0" style="position:absolute" aria-hidden="true">'
            + f'<!-- Lobe Icons\n{license_text}-->' + "".join(symbols) + "</svg>")


def vinyl(include_video: bool, app: Dict[str, Any]) -> str:
    vid = cinema_video("crystal_vinyl") if include_video else ""
    return f'<span class="emblem" aria-hidden="true">{vid}{logo(app["id"])}</span>'


def app_moment(app: Dict[str, Any], metrics: Dict[str, Any]) -> str:
    if not metrics.get("target_year_int"):
        return ui(f'{app["sessions"]:,} 段对话', f'{app["sessions"]:,} chats')
    months = metrics["months"]
    seen = app.get("active_months") or [
        m["month"] for m in months if any(a["id"] == app["id"] for a in m["top_apps"])]
    if not seen:
        return ui(f'{app["sessions"]:,} 段对话', f'{app["sessions"]:,} chats')
    if len(seen) > 2 and max(seen)-min(seen)+1 == len(seen):
        return ui(f"连续活跃 {len(seen)} 个月", f"{len(seen)} months in a row")
    return ui(f"首次相遇于 {min(seen)} 月", f"First met in {MONTH_NAMES_EN[min(seen)-1].title()}")


def note(label: str, content: str) -> str:
    return (f'<aside class="insight rise"><span>{label}</span><p>{content}</p></aside>'
            if content else "")


def quiet_scene(month: int, caption: str) -> str:
    return (f'<div class="quiet-scene rise">{landscape(month)}</div>'
            f'<p class="quiet-note rise">{caption}</p>')


def headline(text: str, sub: str = "") -> str:
    return (f'<header class="rise"><h2>{text}</h2>'
            + (f'<p class="sub">{sub}</p>' if sub else "") + '</header>')


def title_lockup(year: str, tag: str = "h1") -> str:
    archive = year == "ALL-TIME"
    modifier = " archive" if archive else ""
    heading = ui("历年 AI 报告" if archive else "年度 AI 报告", "AI Wrapped")
    label = ui("回望", "All time") if archive else year
    return (f'<{tag} class="lockup{modifier}"><span class="year-line"><strong>{label}</strong>'
            f'</span>{heading}</{tag}>')


def sky(include_video: bool = True) -> str:
    vid = cinema_video("hero_horizon") if include_video else ""
    return f'<div class="sky" aria-hidden="true">{vid}<div class="aurora"></div><div class="dust"></div></div>'


def intro(year: str, username: str, include_video: bool = True, first_active: Optional[int] = None,
          brand: Optional[Dict[str, str]] = None, subtitle_html: str = "") -> str:
    action = "开启历年记忆" if year == "ALL-TIME" else f"开启你的 {year} 记忆"
    action_en = "Start your story" if year == "ALL-TIME" else f"Start your {year} story"
    disc = cinema_video("crystal_vinyl") if include_video else ""
    credit = (f'<p class="intro-credit" aria-hidden="true">✦ {ui(brand["studio_zh"] + " 出品", "Crafted by " + brand["studio_en"])}</p>'
              if brand else "")
    sub_p = f'<p class="intro-sub">{subtitle_html}</p>' if subtitle_html else ""
    return f"""
<dialog id="intro-theater" aria-label="年度 AI 报告开场" data-en-label="Opening credits" autofocus>
  {sky(include_video)}
  <button id="skip" title="跳过开场" data-en-title="Skip intro">{ui("跳过", "Skip")} {icon("ChevronsRight")}</button>
  <div class="recording">
    <div class="record" aria-hidden="true">{disc}</div>
    <p>{ui("正在录制这一年的回声", "Recording your year")} <strong id="percent"><span>0%</span></strong></p>
    <div class="tape"><i></i></div>
  </div>
  <div class="curtain" inert>
    {title_lockup(year, "div")}
    <p class="byline">@{username}</p>
    {sub_p}
    <div class="choices">
      <button id="start">{icon("Play")} {ui(action, action_en)}</button>
    </div>
  </div>
  {credit}
</dialog>"""


def opening_card(metrics: Dict[str, Any], ed: Optional[Dict[str, Any]] = None) -> str:
    first = metrics.get("opening_chat") or {}
    obsession = metrics.get("first_obsession") or {}
    front = '<strong data-en="Waiting for your first question">等待第一句提问</strong>'
    back = '<strong data-en="Until we meet again">期待下一次重逢</strong>'
    if first:
        raw_snippet = (ed or {}).get("opening_snippet") or first["snippet"]
        front = (f'<time>{esc(first["date"])}　{esc(first["time"])}</time>'
                 f'<strong class="quotation">“{excerpt_html(raw_snippet, 120)}”</strong>'
                 f'<span class="origin">{esc(first["app"])}'
                 + (f'　·　{esc(first["model"])}' if first.get("model") else "") + '</span>')
    if obsession:
        back = (f'<time>{esc(obsession["first_date"])}　{esc(obsession["first_time"])}</time>'
                f'<strong>{excerpt_html(obsession["name"])}</strong>'
                f'<span class="origin">{esc(obsession["app"])}　·　{count(obsession["days"])} {ui("天", "days")}'
                f'　·　{count(obsession["messages"])} {ui("条消息", "messages")}</span>')
    edition = (esc(metrics["year"]) + " 年") if metrics.get("target_year_int") else "记录里"
    heading = ("今年" if metrics.get("target_year_int") else "") + "第一个反复回头的偏爱"
    heading_en = "The first favorite you kept returning to"
    toggle_zh, toggle_en = "看看第一个偏爱", "See the first favorite"
    if obsession.get("days", 0) <= 1:
        heading_en = "Your longest conversation" if obsession else "What will you ask next?"
        heading = "记得那段最长的对话吗" if obsession else "下一次，会再聊起什么"
        toggle_zh = "看看那段最长对话" if obsession else "看看下一次重逢"
        toggle_en = "See your longest chat" if obsession else "See what comes next"
    return f"""
    <div class="flip-scene rise">
      <button type="button" class="flip-card" aria-pressed="false" aria-label="翻到另一面" data-en-label="Turn the card over" title="翻到另一面" data-en-title="Turn the card over" data-back-zh="{esc(toggle_zh)}" data-back-en="{esc(toggle_en)}">
        <span class="face side-a">
          <span class="side-tag" data-en="Front">正面</span>
          <span class="face-title" data-en="Your first question">{edition}的第一句提问</span>
          {landscape(first.get("month", 1), "print")}{front}
        </span>
        <span class="face side-b" aria-hidden="true">
          <span class="side-tag" data-en="Back">背面</span>
          <span class="face-title">{ui(heading, heading_en)}</span>
          {landscape(2, "print")}{back}
        </span>
      </button>
    </div>
    <button class="flip-toggle rise" title="翻到另一面" data-en-title="Turn the card over">{icon("RefreshCcw")} <span>{esc(toggle_zh)}</span></button>"""


def orbit(share: float, label: str, mark: str = "", en: str = "Message share") -> str:
    """Single-turn arc. Its static dash offset is the actual final proportion."""
    value = min(1, max(0, share))
    caption = esc(f"{label} {value:.1%}")
    return (f'<span class="orbit" role="img" aria-label="{caption}" title="{caption}" data-en-label="{esc(en)} {value:.1%}">'
            '<svg viewBox="0 0 100 100" aria-hidden="true" fill="none">'
            '<circle cx="50" cy="50" r="46" stroke="#ffffff23" stroke-width="3"/>'
            f'<circle class="arc" cx="50" cy="50" r="46" transform="rotate(-90 50 50)" pathLength="1" '
            f'stroke="currentColor" stroke-width="4" stroke-dasharray="1 1" stroke-dashoffset="{1-value:.5f}"/>'
            f'</svg>{mark}</span>')


def share_line(share: float) -> str:
    return (f'<span class="share-line" aria-hidden="true"><i style="width:{min(1,max(0,share)):.4%}">'
            '</i></span>')


def claude_was_used(metrics: Dict[str, Any]) -> bool:
    """Return True if local Claude usage or ban evidence exists (prevents '0 bans' praise when never used)."""
    ev = metrics.get("claude_bans") or {}
    if ev.get("manual_override") is not None or ev.get("detected_incidents", 0) > 0:
        return True
    if "claude_used" in ev:
        return bool(ev["claude_used"])
    # Backward-compatible inference for older raw-metrics.json files without claude_used
    if any((a.get("id") or "") in ("claude-code", "claude-web", "claude") for a in metrics.get("top_apps") or ()):
        return True
    if any(re.search(r"claude|anthropic", m.get("model") or "", re.I) for m in metrics.get("top_models") or ()):
        return True
    return False


def ban_radar(metrics: Dict[str, Any], markdown: bool = False) -> str:
    """Never publish an evidence excerpt or imply that a local check queries account status."""
    evidence = metrics.get("claude_bans")
    if evidence is None:
        return ""
    manual = evidence.get("manual_override")
    total = manual if manual is not None else evidence["detected_incidents"]
    used = claude_was_used(metrics)
    dates = [event["date"] for event in evidence["incidents"] if re.fullmatch(r"\d{4}-\d\d-\d\d", event["date"])]
    if manual is not None:
        suffix = "手动指定总数" + (f" · 本地线索 {len(dates)} 次" if dates else "")
        text = "手动记录 Claude 封号 {} 次"
    elif total:
        suffix = "高危幸存者　" + " · ".join(d[5:].replace("-", "/") if metrics.get("target_year_int") else d
                                         for d in dates[:4]) + (" …" if len(dates) > 4 else "")
        text = "疑似被 Claude 封号 {} 次"
    elif not used:
        text, suffix = "未检测到本地 Claude 使用记录", "未用过不计入 0 封号 · 仅据本机记录"
    else:
        text, suffix = "本地检测到 {} 次 Claude 封号", "仅据本机聊天与错误记录"
    if markdown:
        if manual is None and not total and not used:
            return f"**Claude 封号雷达**　{text}（{suffix}）"
        info = ("本地记录日期　" + "、".join(dates)) if dates and manual is None else suffix
        return f"**Claude 封号雷达**　{text.format(total)}（{info}）"
    if manual is not None:
        zh_title = text.format(count(total))
        status = f'Claude bans reported by you · {count(total)}'
        note_en = f'{len(dates)} local signals' if dates else "Manual total"
    elif total:
        zh_title = text.format(count(total))
        status = f'Possible Claude bans · {count(total)}'
        note_en = "Local signals · " + " · ".join(dates[:4])
    elif not used:
        zh_title = text
        status = "No local Claude usage detected"
        note_en = "Not counted as 0 bans · local logs only"
    else:
        zh_title = text.format(count(total))
        status = f'Claude bans detected locally · {count(0)}'
        note_en = "Based only on local chat and error logs"
    used_attr = "true" if used else "false"
    return (f'<aside class="ban-radar rise" data-claude-used="{used_attr}" aria-label="Claude 封号雷达" data-en-label="Claude ban signals">{logo("claude")}'
            f'<div><strong>{edition_html(zh_title, status)}</strong>'
            f'<p>{ui(suffix, note_en)}</p></div></aside>')


def char_split(totals: Dict[str, Any]) -> tuple[int, int, int]:
    """Return (user_chars, assistant_chars, total_chars) for both v6 and older raw-metrics."""
    user = max(0, int(totals.get("user_chars") or 0))
    raw_total = max(0, int(totals.get("total_chars") or 0))
    raw_asst = totals.get("assistant_chars")
    if raw_asst is None or (int(raw_asst) == 0 and raw_total > user):
        asst = max(0, raw_total - user)
    else:
        asst = max(0, int(raw_asst))
    return user, asst, user + asst


def _fmt_duel_share_pair(user_chars: int, asst_chars: int) -> tuple[str, str]:
    total = user_chars + asst_chars
    if not total:
        return "0%", "0%"
    if user_chars <= 0:
        return "0%", "100%"
    if asst_chars <= 0:
        return "100%", "0%"
    u_share = user_chars / total
    if u_share < 0.001:
        return "<0.1%", ">99.9%"
    if u_share > 0.999:
        return ">99.9%", "<0.1%"
    u_tenths = max(1, min(999, round(u_share * 1000)))
    a_tenths = 1000 - u_tenths
    return f"{u_tenths / 10:.1f}%", f"{a_tenths / 10:.1f}%"


def _fmt_duel_books(val: float, chars: int) -> str:
    if chars <= 0:
        return "0"
    if val < 0.05:
        return "<0.1"
    return f"{val:.1f}"


def numbers_card(metrics: Dict[str, Any]) -> str:
    """v8 Unified Overview × Human-vs-AI Word Duel (replaces separate numbers + word-duel)."""
    t = metrics["totals"]
    user_chars, asst_chars, total = char_split(t)
    kpi_strip = (
        '<div class="kpi-strip rise">'
        f'<div><b>{count(int(t["active_days"]))}</b><span>{ui("活跃天", "Days")}</span></div>'
        f'<div><b>{counted_pair(fmt_num(int(t["sessions"])), compact_english(int(t["sessions"])))}</b><span>{ui("段对话", "Chats")}</span></div>'
        f'<div><b>{counted_pair(fmt_num(int(t["total_messages"])), compact_english(int(t["total_messages"])))}</b><span>{ui("条消息", "Msgs")}</span></div>'
        f'<div><b>{count(int(t["ai_apps_used"]))}</b><span>{ui("款 AI", "Tools")}</span></div>'
        '</div>'
    )
    if not total:
        return (headline(ui("你和 AI 说过的话", "Your year in numbers"))
                + kpi_strip
                + quiet_scene(4, ui("等第一段长对话，点亮这片字海。", "Your first long chat will light up this scale.")))

    ratio = (asst_chars / user_chars) if user_chars else 0.0
    if user_chars and asst_chars:
        if ratio >= 1.0:
            ratio_txt = f"{ratio:,.0f}" if ratio >= 100 else f"{ratio:.1f}"
            title = edition_html(
                f'你发 <em>1</em> 字，AI 回 <em>{count(ratio_txt)}</em> 字',
                f'<em>1</em> char in, <em>{count(ratio_txt)}</em> back',
            )
            sub = ui("全年互动总览与人机字数正面硬刚", "Annual totals & human-vs-AI words traded")
        else:
            inv = user_chars / asst_chars
            inv_txt = f"{inv:,.0f}" if inv >= 100 else f"{inv:.1f}"
            title = edition_html(
                f'AI 回 <em>1</em> 字，你写了 <em>{count(inv_txt)}</em> 字',
                f'<em>{count(inv_txt)}</em> chars in, <em>1</em> back',
            )
            sub = ui("这一次，是你在输出更长的思考", "You wrote more than AI replied this time")
    elif user_chars:
        title = ui("全是你的独白", "All in your own words")
        sub = ui("本机仅记录到你的提问正文", "Only your own prompts were captured locally")
    else:
        title = ui("满屏都是 AI 的回音", "A wall of AI replies")
        sub = ui("本机记录到的 AI 回复字数", "Characters returned by your AI tools")

    u_pct, a_pct = _fmt_duel_share_pair(user_chars, asst_chars)
    u_msgs = max(0, int(t.get("user_messages") or 0))
    raw_a_msgs = t.get("assistant_messages")
    a_msgs = (max(0, int(raw_a_msgs)) if raw_a_msgs is not None
              else max(0, int(t.get("total_messages") or 0) - u_msgs))
    u_meta = edition_html(f'{count(u_msgs)} 次提问', f'{count(u_msgs)} prompts')
    a_meta = edition_html(f'{count(a_msgs)} 条回答', f'{count(a_msgs)} replies')

    if total >= 880_000:
        tot_b = round(total / 880_000, 1)
        books = f"{tot_b:.1f}"
        if user_chars >= 44_000 and asst_chars >= 44_000:
            u_b = round(user_chars / 880_000, 1)
            a_b = max(0.1, round(tot_b - u_b, 1))
            u_books, a_books = f"{u_b:.1f}", f"{a_b:.1f}"
        else:
            u_books = _fmt_duel_books(user_chars / 880_000, user_chars)
            a_books = _fmt_duel_books(asst_chars / 880_000, asst_chars)
        lit_val = count(books)
        lit_unit = ui("套《三体》全集", "Three-Body trilogies")
        lit_sub = edition_html(f"你写 {u_books} 套 · AI 回 {a_books} 套", f"{u_books} by you · {a_books} by AI")
    elif total >= 100_000:
        books = f"{total / 100_000:.1f}"
        lit_val = count(books)
        lit_unit = ui("部长篇小说", "full-length novels")
        lit_sub = edition_html("按每部 10 万字折算", "At 100k chars per novel")
    else:
        essays = max(1, round(total / 2_000))
        lit_val = count(essays)
        lit_unit = ui("篇深度长文", "long essays")
        lit_sub = edition_html("按每篇 2,000 字折算", "At 2,000 chars per essay")

    pages = max(1, round(total / 1_000))
    total_sub = edition_html(f"合写 {fmt_chars_cn(total)}", f"{compact_english(total)} chars total")

    beam = (
        '<div class="duel-beam rise" role="img" '
        f'aria-label="你输出 {esc(u_pct)}，AI 回复 {esc(a_pct)}" '
        f'data-en-label="You wrote {esc(u_pct)}, AI replied {esc(a_pct)}">'
        '<div class="duel-track">'
        f'<i class="duel-you{" nonzero" if user_chars else ""}" style="flex:{int(max(user_chars, 0))}"></i>'
        f'<i class="duel-ai{" nonzero" if asst_chars else ""}" style="flex:{int(max(asst_chars, 0))}"></i>'
        '</div>'
        f'<div class="duel-axis"><span>{ui("你输出", "You")} <b>{count(u_pct)}</b></span>'
        f'<span>{ui("AI 回复", "AI")} <b>{count(a_pct)}</b></span></div>'
        '</div>'
    )

    delegated = int(t.get("delegated_sessions") or 0)
    excluded_chars = int(t.get("excluded_input_chars") or 0)
    footnote = ""
    if excluded_chars > 0 and delegated > 0:
        fn_zh = f"仅计真人输入（已剔除 {fmt_chars_cn(excluded_chars)}系统注入）· 另含 {delegated:,} 场 AI 委派"
        fn_en = f"Human prompts only ({compact_english(excluded_chars)} injected chars filtered) · {delegated:,} delegated runs"
        footnote = f'<p class="duel-footnote rise">{ui(fn_zh, fn_en)}</p>'
    elif excluded_chars > 0:
        fn_zh = f"仅计真人提问，已剔除 {fmt_chars_cn(excluded_chars)}技能/代理注入"
        fn_en = f"Human prompts only ({compact_english(excluded_chars)} injected chars filtered)"
        footnote = f'<p class="duel-footnote rise">{ui(fn_zh, fn_en)}</p>'
    elif delegated > 0:
        fn_zh = f"另在后台驱动了 {delegated:,} 场 AI 委派协作"
        fn_en = f"Plus {delegated:,} delegated AI runs"
        footnote = f'<p class="duel-footnote rise">{ui(fn_zh, fn_en)}</p>'

    return (
        headline(title, sub)
        + kpi_strip
        + '<div class="duel-stack">'
        + '<div class="duel-side you rise">'
        + f'<div class="duel-head"><span>{ui("你敲下了", "You wrote")}</span><small>{u_meta}</small></div>'
        + f'<strong>{count(user_chars)}<small data-edition="zh">字</small></strong>'
        + '</div>'
        + beam
        + '<div class="duel-side ai rise">'
        + f'<div class="duel-head"><span>{ui("AI 回复了", "AI replied")}</span><small>{a_meta}</small></div>'
        + f'<strong>{count(asst_chars)}<small data-edition="zh">字</small></strong>'
        + '</div>'
        + '</div>'
        + '<div class="duel-scale rise">'
        + f'<div><b>{lit_val}</b><span>{lit_unit}</span><small>{lit_sub}</small></div>'
        + f'<div><b>{count(pages)}</b><span>{ui("页 A4 纸", "A4 pages")}</span><small>{total_sub}</small></div>'
        + '</div>'
        + footnote
    )


# Backward-compatible alias: v8 unified overview + word duel into numbers_card.
word_duel_card = numbers_card


def apps_card(metrics: Dict[str, Any], ed: Dict[str, Any], include_video: bool = True) -> str:
    """v8 Unified Top Apps × Model Reign × Ban Radar (replaces separate apps + models + crowns)."""
    apps = metrics["top_apps"][:4]
    models = metrics.get("top_models") or []
    reign = metrics.get("model_reign") or {}
    reign_rank = reign.get("ranking") or []
    result = headline(ui("年度搭档 × 模型主权", "Top tools & models"))
    radar = ban_radar(metrics)
    if not apps:
        return result + quiet_scene(7, ui("等待第一位搭档。", "Waiting for your first conversation.")) + radar
    best = apps[0]
    result += f"""
    <div class="champion rise">
      {orbit(best["share"], "消息占比", vinyl(include_video, best))}
      <div class="champion-copy">
        <div class="badge-line">{app_moment(best, metrics)}</div>
        <strong>{esc(best["label"])}</strong>
        <div class="pair"><div><b>{count(best["messages"])}</b>{ui("条消息", "messages")}</div>
        <div><b>{count(best["sessions"])}</b>{ui("段对话", "chats")}</div></div>
      </div>
    </div>"""
    rows = []
    top_msgs = max(1, int(best["messages"]))
    for rank, app in enumerate(apps[1:4], 2):
        rel = app["messages"] / top_msgs
        rows.append(
            f'<li class="rise"><b>{rank:02d}</b>{logo(app["id"])}'
            f'<strong>{esc(app["label"])}{share_line(rel)}</strong>'
            f'<span>{count(app["messages"])} <small data-edition="zh">条</small></span></li>')
    if rows:
        result += f'<ol class="rankings compact-rank">{"".join(rows)}</ol>'

    # Model Reign mini-section (daily crown ribbon + top 3 models)
    if reign_rank or models:
        reign_html = ""
        if reign_rank:
            r0 = reign_rank[0]
            r_days = reign.get("days") or []
            reign_lead = edition_html(
                f'<b>{esc(r0["model"])}</b> 统治了你 <em>{count(r0["days"])}</em> 天',
                f'<b>{esc(r0["model"])}</b> led for <em>{count(r0["days"])}</em> days',
            )
            strip_cells = "".join(
                f'<i style="background:{FAMILY_COLORS.get(d_it["family"], "#8E9BB8")}" '
                f'title="{esc(d_it["day"])} · {esc(d_it["model"])}"></i>'
                for d_it in r_days
            )
            top_m_chips = "".join(
                f'<span>{logo(item["model"])}<b>{esc(item["model"])}</b><small>{item["days"]}{ui("天", "d")}</small></span>'
                for item in reign_rank[:3]
            )
            reign_html = (
                '<div class="model-reign-box rise">'
                f'<div class="reign-head"><span>{ui("主力模型主权", "Main model reign")}</span><p>{reign_lead}</p></div>'
                f'<div class="reign-strip" aria-hidden="true">{strip_cells}</div>'
                f'<div class="reign-chips">{top_m_chips}</div>'
                '</div>'
            )
        elif models:
            top_m_chips = "".join(
                f'<span>{logo(m["model"])}<b>{esc(public_model_name(m["model"]) or m["model"])}</b>'
                f'<small>{round(m["share"]*100)}%</small></span>'
                for m in models[:3]
            )
            reign_html = (
                '<div class="model-reign-box rise">'
                f'<div class="reign-head"><span>{ui("常用模型", "Top models")}</span></div>'
                f'<div class="reign-chips">{top_m_chips}</div>'
                '</div>'
            )
        result += reign_html
    return result + radar


def _fmt_period_label(start_iso: str, unit: str, lang: str = "zh") -> str:
    try:
        d = dt.date.fromisoformat(start_iso)
    except ValueError:
        return start_iso[-5:]
    if unit == "month":
        return f"{d.month}月" if lang == "zh" else MONTH_NAMES_SHORT[d.month - 1].title()
    return f"{d.month}/{d.day}"


_FAMILY_MONO_CACHE: Dict[str, Any] = {"path": None, "mtime": -1, "data": {}}


def _load_family_mono_icons() -> Dict[str, str]:
    """Load monochrome redrawn SVG icons for the families stacked-bar slide."""
    path = ASSETS / "family-mono-icons.json"
    try:
        mtime = path.stat().st_mtime_ns
    except OSError:
        return {}
    if _FAMILY_MONO_CACHE["path"] == path and _FAMILY_MONO_CACHE["mtime"] == mtime:
        return _FAMILY_MONO_CACHE["data"]
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        data = {str(k): str(v) for k, v in raw.items() if isinstance(v, str)} if isinstance(raw, dict) else {}
    except (OSError, ValueError):
        data = {}
    _FAMILY_MONO_CACHE["path"] = path
    _FAMILY_MONO_CACHE["mtime"] = mtime
    _FAMILY_MONO_CACHE["data"] = data
    return data


def _family_mono_css_rule(key: str, raw_svg: str) -> str:
    """Compile a pure currentColor SVG into a GPU-cached CSS data-URI background texture."""
    clean = re.sub(r"<title>.*?</title>", "", raw_svg, flags=re.S | re.I).strip()
    clean = re.sub(r"\s+", " ", clean)
    if "xmlns=" not in clean:
        clean = clean.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
    inked = clean.replace("currentColor", "#0b0e18")
    encoded = urllib.parse.quote(inked, safe=":/,;=()!$'*-_.~")
    return f'.fam-ico-{esc(key)}{{background-image:url("data:image/svg+xml,{encoded}")}}'


def _family_mono_use(key: str, icons: Dict[str, str], cls: str = "fam-ico") -> str:
    if key in icons:
        return f'<span class="{cls} fam-ico-{esc(key)}" data-mono-family="{esc(key)}" aria-hidden="true"></span>'
    return f'<span class="{cls} fam-ico-fallback" aria-hidden="true">{esc(key[:1].upper())}</span>'


def families_card(metrics: Dict[str, Any]) -> str:
    """Model Ecosystem Shift Timeline (adaptive month/week/day stacked share chart with mono SVG seals)."""
    ft = metrics.get("family_timeline") or {}
    periods = ft.get("periods") or []
    leaders = ft.get("leaders") or []
    switches = int(ft.get("switches") or 0)
    unit = ft.get("unit") or "month"
    fams_present = ft.get("families_present") or []
    if not periods or not leaders:
        return ""

    def fam_lbl(f: str) -> tuple[str, str]:
        return FAMILY_LABELS.get(f, (f.title(), f.title()))

    l0_zh, l0_en = fam_lbl(leaders[0])
    if len(leaders) < 2 or switches == 0:
        title = edition_html(f'这一年，<em>{esc(l0_zh)}</em> 稳坐你的主场', f'<em>{esc(l0_en)}</em> anchored your stack')
    else:
        l1_zh, l1_en = fam_lbl(leaders[1])
        if switches == 1:
            title = edition_html(f'阵营迁徙：从 <em>{esc(l0_zh)}</em> 到 <em>{esc(l1_zh)}</em>',
                                 f'Stack Shift: <em>{esc(l0_en)}</em> to <em>{esc(l1_en)}</em>')
        else:
            title = edition_html(f'多模轮换：<em>{esc(l0_zh)}</em> × <em>{esc(l1_zh)}</em>',
                                 f'Multi-Lab Shift: <em>{esc(l0_en)}</em> × <em>{esc(l1_en)}</em>')
    unit_zh = {"month": "按月", "week": "按周", "day": "按日"}.get(unit, "按月")
    unit_en = {"month": "Monthly", "week": "Weekly", "day": "Daily"}.get(unit, "Monthly")
    if switches:
        sub = edition_html(
            f"{unit_zh}模型家族份额演变 · 全年主力换挡 {count(switches)} 次",
            f"{unit_en} model ecosystem share · {count(switches)} lead change{'s' if switches != 1 else ''}",
        )
    else:
        sub = ui(f"{unit_zh}模型家族份额演变 · 全程稳固主场", f"{unit_en} model ecosystem share · Single steady lead")

    mono_icons = _load_family_mono_icons()
    extra_totals: Dict[str, float] = collections.defaultdict(float)
    for p in periods:
        for f, raw_sh in (p.get("shares") or {}).items():
            sh_val = float(raw_sh or 0.0)
            if sh_val >= 0.02:
                extra_totals[f] += sh_val
    all_fams = list(dict.fromkeys(fams_present))
    extras = sorted(
        (f for f in extra_totals if f not in all_fams),
        key=lambda f: (f == "other", -extra_totals[f], f),
    )
    all_fams.extend(extras)
    if "other" in all_fams and all_fams[-1] != "other":
        all_fams = [f for f in all_fams if f != "other"] + ["other"]
    if len(all_fams) > 8:
        non_other = [f for f in all_fams if f != "other"]
        shown_fams = non_other[:7] + ["other"]
    else:
        shown_fams = all_fams
    shown_set = set(shown_fams)
    legend_fams = shown_fams
    icon_rules = "".join(_family_mono_css_rule(f, mono_icons[f]) for f in shown_fams if f in mono_icons)
    defs_svg = f'<style class="fam-mono-defs">{icon_rules}</style>' if icon_rules else ""

    legend_items = []
    for k_idx, f in enumerate(legend_fams):
        f_zh, f_en = fam_lbl(f)
        color = FAMILY_COLORS.get(f, "#8E9BB8")
        legend_items.append(
            f'<button type="button" class="fam-key" data-family="{esc(f)}" '
            f'data-family-zh="{esc(f_zh)}" data-family-en="{esc(f_en)}" '
            f'aria-pressed="false" style="--k:{k_idx};--fam-c:{color}" '
            f'title="点击高亮 {esc(f_zh)} 全年走势" data-en-title="Highlight {esc(f_en)} across timeline">'
            f'<span class="fam-swatch" style="background:{color}" aria-hidden="true">'
            f'{_family_mono_use(f, mono_icons)}</span>'
            f'<span class="fam-name">{ui(f_zh, f_en)}</span></button>'
        )

    n_cols = len(periods)
    density_cls = " is-ultra" if n_cols >= 13 else (" is-dense" if n_cols >= 10 else "")
    col_step = 56 if n_cols <= 6 else (42 if n_cols <= 9 else (32 if n_cols <= 12 else 22))
    min_logo_sh = 0.085 if n_cols <= 12 else 0.115
    step = 1 if n_cols <= 8 else max(2, math.ceil(n_cols / 6))

    cols = []
    for i, p in enumerate(periods):
        raw_shares = p.get("shares") or {}
        shares: Dict[str, float] = {}
        for fam_k, raw_v in raw_shares.items():
            val = float(raw_v or 0.0)
            if val <= 0.0:
                continue
            target_k = fam_k if fam_k in shown_set else ("other" if "other" in shown_set else None)
            if target_k is not None:
                shares[target_k] = shares.get(target_k, 0.0) + val
        lead = p.get("leader")
        if lead not in shown_set:
            lead = "other" if "other" in shown_set else None
        period_zh = _fmt_period_label(p["start"], unit, "zh")
        period_en = _fmt_period_label(p["start"], unit, "en")
        segs = []
        seg_idx = 0
        for f in shown_fams:
            sh = float(shares.get(f) or 0.0)
            if sh < 0.02:
                continue
            pct = round(sh * 100)
            color = FAMILY_COLORS.get(f, "#8E9BB8")
            f_zh, f_en = fam_lbl(f)
            is_lead = (f == lead)
            show_logo = sh >= min_logo_sh
            show_pct = show_logo and is_lead and sh >= 0.24 and n_cols <= 9
            if show_logo:
                size_cls = " is-lg" if sh >= 0.26 else (" is-md" if sh >= 0.15 else " is-sm")
                if show_pct:
                    size_cls += " has-pct"
                mark_html = f'<span class="fam-mark" aria-hidden="true">{_family_mono_use(f, mono_icons)}</span>'
                pct_html = f'<b class="fam-pct">{pct}%</b>' if show_pct else ""
                inner = mark_html + pct_html
            else:
                size_cls = " is-thin"
                inner = ""
            segs.append(
                f'<i class="fam-seg{size_cls}" role="button" tabindex="0" '
                f'data-family="{esc(f)}" data-family-zh="{esc(f_zh)}" data-family-en="{esc(f_en)}" '
                f'data-pct="{pct}" data-period="{esc(period_zh)}" data-period-en="{esc(period_en)}" '
                f'data-color="{esc(color)}" data-leader="{"1" if is_lead else "0"}" '
                f'aria-label="{esc(period_zh)} · {esc(f_zh)} {pct}%" '
                f'data-en-label="{esc(period_en)} · {esc(f_en)} {pct}%" '
                f'title="{esc(period_zh)} · {esc(f_zh)} {pct}%" '
                f'data-en-title="{esc(period_en)} · {esc(f_en)} {pct}%" '
                f'style="flex:{sh * 100:.3f} 0 0;--seg:{seg_idx};--seg-c:{color}">{inner}</i>'
            )
            seg_idx += 1
        show_lbl = (i == 0 or i == n_cols - 1 or (i % step == 0 and (n_cols - 1 - i) >= step))
        lbl = ui(period_zh, period_en) if show_lbl else ""
        cols.append(
            f'<div class="fam-col" style="--col:{i}">'
            f'<div class="fam-rail"><div class="fam-stack">{"".join(segs)}</div></div><span>{lbl}</span></div>'
        )

    tip_bar = (
        '<p class="fam-tip" role="status" aria-live="polite" '
        'data-default-zh="点按图例高亮阵营 · 悬停或轻触色块看份额" '
        'data-default-en="Tap legend to spotlight · Inspect any bar">'
        '<i class="fam-tip-dot" aria-hidden="true"></i>'
        f'<span class="fam-tip-text">{ui("点按图例高亮阵营 · 悬停或轻触色块看份额", "Tap legend to spotlight · Inspect any bar")}</span>'
        '</p>'
    )

    reign_foot = ""
    reign = (metrics.get("model_reign") or {}).get("ranking") or []
    if len(reign) >= 2:
        r0, r1 = reign[0], reign[1]
        zh_f = (f'日度榜首：{esc(r0["model"])}<span class="nowrap">（<b>{count(int(r0["days"]))}</b> 天）</span>'
                f'领先 {esc(r1["model"])}<span class="nowrap">（{count(int(r1["days"]))} 天）</span>。')
        en_f = (f'Daily leader: {esc(r0["model"])} <span class="nowrap">(<b>{count(int(r0["days"]))}</b>d)</span> '
                f'ahead of {esc(r1["model"])} <span class="nowrap">({count(int(r1["days"]))}d)</span>.')
        reign_foot = note(ui("阵营脉络", "Ecosystem pulse"), edition_html(zh_f, en_f))
    return (
        defs_svg
        + headline(title, sub)
        + f'<div class="fam-legend rise" role="group" aria-label="模型家族图例" data-en-label="Model families">{"".join(legend_items)}</div>'
        + tip_bar
        + f'<div class="fam-chart{density_cls}" style="--col-step:{col_step}ms">{"".join(cols)}</div>'
        + reign_foot
    )


def spend_card(metrics: Dict[str, Any]) -> str:
    """Airy editorial Annual Compute Bill (borderless NetEase/Apple layout, zero boxed cards)."""
    sp = metrics.get("spend")
    if not sp or float(sp.get("total_usd") or 0) < 5.0:
        return ""
    tot_f = float(sp["total_usd"])
    tot = round(tot_f)
    sub_mos = float(sp.get("pro_sub_months") or round(tot_f / 200.0, 1))
    title = ui("年度账单", "Annual Compute Bill")
    sub = ui(
        f'{sp.get("since", "")} 至 {sp.get("until", "")} · 按公开 API 牌价折算',
        f'{sp.get("since", "")} to {sp.get("until", "")} · Public API list-rate estimate',
    )

    cols_data = list(sp.get("models") or [])[:3]
    rest_usd = float(sp.get("rest_usd") or 0.0)
    if rest_usd >= 1.0:
        cols_data.append({"model": "__rest__", "family": "other", "usd": rest_usd})
    max_u = max((float(c["usd"]) for c in cols_data), default=1.0) or 1.0

    item_rows = []
    for col in cols_data:
        u = float(col["usd"])
        pct = round(u / max(1.0, tot_f) * 100)
        bar_w = max(4.0, (u / max_u) * 100.0)
        is_rest = col["model"] == "__rest__"
        label_html = ui("其余模型", "Other models") if is_rest else esc(col["model"])
        mark = '<span class="bill-dot" aria-hidden="true"></span>' if is_rest else logo(col["model"])
        bar_c = "#7a958d" if is_rest else FAMILY_COLORS.get(col.get("family", ""), "#6ee7b7")
        item_rows.append(
            f'<li class="bill-row rise{" is-rest" if is_rest else ""}">'
            f'{mark}'
            f'<div class="bill-main"><div class="bill-top"><b>{label_html}</b>'
            f'<span><strong>${round(u):,}</strong><small>{pct}%</small></span></div>'
            f'<div class="bill-bar"><i style="width:{bar_w:.1f}%;background:{bar_c}"></i></div></div>'
            '</li>'
        )

    contrast = sp.get("contrast")
    pday = sp.get("peak_day")
    insight_parts_zh, insight_parts_en = [], []
    if contrast:
        cpct = round(float(contrast["spend_share"]) * 100)
        p_lbl = esc(contrast["prompt_label"])
        s_lbl = esc(contrast["spend_label"])
        insight_parts_zh.append(f"你问 <b>{p_lbl}</b> 最多，但 <b>{cpct}%</b> 账单落在 <b>{s_lbl}</b>")
        insight_parts_en.append(f"Most prompts went to <b>{p_lbl}</b>, while <b>{s_lbl}</b> took <b>{cpct}%</b>")
    if pday:
        d_s = esc(pday["day"][5:])
        u_s = f'${round(pday["usd"]):,}'
        insight_parts_zh.append(f"单日峰值 {d_s}（<b>{u_s}</b>）")
        insight_parts_en.append(f"Peak day {d_s} (<b>{u_s}</b>)")
    insight_html = ""
    if insight_parts_zh:
        insight_html = (
            f'<p class="bill-insight rise">{edition_html(" · ".join(insight_parts_zh), " · ".join(insight_parts_en))}</p>'
        )

    hero = (
        '<div class="bill-hero rise">'
        f'<strong>${count(tot)}</strong>'
        f'<p>{edition_html(f"约等于 <b>{sub_mos:.1f}</b> 个月 $200 顶配订阅", f"≈ <b>{sub_mos:.1f}</b> months of $200 Max plans")}</p>'
        '</div>'
    )
    foot = ui(
        "按缓存折扣后的 Token × 公开 API 牌价折算，并非实际订阅支出（珍藏卡不印金额）。",
        "Cache-adjusted tokens × public API rates, not subscription spend (omitted from share card).",
    )
    return (
        headline(title, sub)
        + hero
        + f'<ul class="bill-list">{"".join(item_rows)}</ul>'
        + insight_html
        + f'<p class="spend-foot rise">{foot}</p>'
    )


def _crew_dispatch_board(handoffs: Sequence[Dict[str, Any]], total_handoffs: int) -> str:
    """Clean borderless cross-model collaboration list (3 rows, zero nested boxes)."""
    rows = list(handoffs)[:3]
    if not rows:
        return ""
    lead_from = rows[0]["from"]
    top_to = rows[0]["to"]
    top_tasks = int(rows[0]["tasks"])
    max_t = max(int(r["tasks"]) for r in rows) or 1
    tot_disp = max(1, int(total_handoffs) or sum(int(r["tasks"]) for r in rows))

    items_html = []
    for idx, r in enumerate(rows):
        t_cnt = int(r["tasks"])
        share_pct = round(t_cnt / tot_disp * 100)
        bar_w = max(8.0, (t_cnt / max_t) * 100.0)
        col = FAMILY_COLORS.get(r["to_family"], "#7CF3C2")
        items_html.append(
            f'<button type="button" class="crew-row{" is-top" if idx == 0 else ""}" '
            f'data-from="{esc(r["from"])}" data-to="{esc(r["to"])}" data-tasks="{t_cnt}">'
            f'{logo(r["to"])}'
            f'<div class="cr-mid"><div class="cr-top"><b>{esc(r["to"])}</b>'
            f'<span class="cr-num"><strong>{t_cnt}</strong> {ui("次", "×")}<small>{share_pct}%</small></span></div>'
            f'<span class="cr-meter"><i style="width:{bar_w:.1f}%;--cr-c:{col}"></i></span></div>'
            '</button>'
        )

    head = edition_html(
        f'跨模型协作：<b>{esc(lead_from)}</b> 最常叫 <b>{esc(top_to)}</b> 帮忙 · <em>{count(top_tasks)}</em> 次',
        f'Teamwork: <b>{esc(lead_from)}</b> called on <b>{esc(top_to)}</b> · <em>{count(top_tasks)}</em>×',
    )
    return (
        '<div class="crew-board rise">'
        f'<p class="crew-line" data-default-zh="跨模型协作：{esc(lead_from)} 最常叫 {esc(top_to)} 帮忙 · {top_tasks:,} 次" '
        f'data-default-en="Teamwork: {esc(lead_from)} called on {esc(top_to)} · {top_tasks:,}×">{head}</p>'
        f'<div class="crew-list">{"".join(items_html)}</div>'
        '</div>'
    )


def orchestration_card(metrics: Dict[str, Any]) -> str:
    """Airy, plain-language Multi-Agent Parallelism slide (2-second clarity, zero nested boxes)."""
    orch = metrics.get("orchestration") or {}
    sw = orch.get("super_workday")
    aw = orch.get("away_work")
    pk = orch.get("peak_concurrent")
    hf = orch.get("handoffs") or []
    if not (sw or aw or pk or hf):
        return ""

    visual = ""
    if sw:
        hrs_f = float(sw["agent_hours"])
        laps = float(sw["laps"])
        human_pct = max(14.0, min(88.0, (24.0 / max(24.1, hrs_f)) * 100.0))
        title = edition_html(
            f'一天 24 小时，AI 替你<br>干了 <em>{count(f"{hrs_f:.1f}")}</em> 小时',
            f'In One 24h Day,<br>AI Put In <em>{count(f"{hrs_f:.1f}")}h</em>',
        )
        sub = edition_html(
            f'{esc(sw["date"])} · {count(sw["thread_count"])} 个任务并行，跑出 <b>{laps:.1f} 天</b>的工作量',
            f'{esc(sw["date"])} · {count(sw["thread_count"])} parallel tasks = <b>{laps:.1f} days</b> of work',
        )
        visual = (
            '<div class="day-compare rise">'
            f'<div class="dc-ref" style="left:{human_pct:.1f}%" aria-hidden="true"><span>24h</span></div>'
            '<div class="dc-row">'
            f'<div class="dc-meta"><span>{ui("人类的一天", "A human day")}</span><b>24h</b></div>'
            f'<div class="dc-track"><i class="dc-human" style="width:{human_pct:.1f}%"></i></div>'
            '</div>'
            '<div class="dc-row is-ai">'
            f'<div class="dc-meta"><span>{ui("你的 AI 巅峰日", "Your peak AI day")}</span>'
            f'<b>{hrs_f:.1f}h <small>· {laps:.1f}{ui(" 天", "d")}</small></b></div>'
            f'<div class="dc-track"><i class="dc-ai" style="--cut:{human_pct:.1f}%"></i></div>'
            '</div>'
            '</div>'
        )
    elif aw:
        away_h = float(aw["away_hours"])
        agent_h = float(aw["agent_hours"])
        away_pct = max(16.0, min(88.0, (away_h / max(away_h + 0.1, agent_h)) * 100.0))
        title = edition_html(
            f'你离开 <em>{away_h}</em> 小时，<br>AI 替你干了 <em>{agent_h}</em> 小时',
            f'Away <em>{away_h}h</em>,<br>AI Worked <em>{agent_h}h</em>',
        )
        sub = edition_html(
            f'{esc(aw["date"])} {esc(aw["start_time"])}–{esc(aw["end_time"])} · 最多 <b>{aw["max_lanes"]}</b> 个任务同时推进',
            f'{esc(aw["date"])} {esc(aw["start_time"])}–{esc(aw["end_time"])} · Up to <b>{aw["max_lanes"]}</b> parallel tasks',
        )
        visual = (
            '<div class="day-compare rise">'
            '<div class="dc-row">'
            f'<div class="dc-meta"><span>{ui("你离开电脑", "Time away")}</span><b>{away_h}h</b></div>'
            f'<div class="dc-track"><i class="dc-human" style="width:{away_pct:.1f}%"></i></div>'
            '</div>'
            '<div class="dc-row is-ai">'
            f'<div class="dc-meta"><span>{ui("AI 后台产出", "AI worked")}</span><b>{agent_h}h</b></div>'
            f'<div class="dc-track"><i class="dc-ai" style="--cut:{away_pct:.1f}%"></i></div>'
            '</div>'
            '</div>'
        )
    elif pk:
        title = edition_html(
            f'同一瞬间，最多 <em>{count(pk["count"])}</em> 个<br>AI 同时替你干活',
            f'Up to <em>{count(pk["count"])} Agents</em><br>Working at Once',
        )
        sub = edition_html(
            f'巅峰时刻：{esc(pk["date"])} {esc(pk["time"])}',
            f'Peak moment: {esc(pk["date"])} {esc(pk["time"])}',
        )
        lanes = "".join(
            f'<div class="conc-lane"><i class="pre" style="left:{sp["start_rel"]*64:.1f}%;width:{max(3.0, (1-sp["start_rel"])*64):.1f}%"></i>'
            f'<i class="post" style="left:64%;width:{max(2.0, sp["end_rel"]*36):.1f}%"></i></div>'
            for sp in pk.get("spans", [])[:10]
        )
        visual = f'<div class="conc-chart rise"><div class="conc-now"><span>{esc(pk["time"])}</span></div>{lanes}</div>'
    else:
        title = ui("跨模型协作", "Multi-model teamwork")
        sub = ui("你的 AI 搭档们正在互相配合", "Your AI tools teamed up across models")

    badges = []
    if pk:
        badges.append(f'<div><b>{count(pk["count"])}</b><span>{ui("同时并行峰值", "Peak parallel")}</span></div>')
    if aw:
        aw_h = aw["away_hours"]
        aw_agent_h = f'{aw["agent_hours"]}h'
        badges.append(f'<div><b>{count(aw_agent_h)}</b><span>{ui(f"离座 {aw_h}h 产出", f"In {aw_h}h away")}</span></div>')
    if orch.get("handoffs_total"):
        badges.append(f'<div><b>{count(orch["handoffs_total"])}</b><span>{ui("次跨模协作", "Team handoffs")}</span></div>')
    elif metrics["totals"].get("phone_prompts"):
        badges.append(f'<div><b>{count(metrics["totals"]["phone_prompts"])}</b><span>{ui("次手机遥控", "Mobile prompts")}</span></div>')
    badge_strip = f'<div class="orch-stats rise">{"".join(badges[:3])}</div>' if badges else ""
    board = _crew_dispatch_board(hf, int(orch.get("handoffs_total") or 0)) if hf else ""
    return headline(title, sub) + visual + board + badge_strip


def _format_month_ranges(months: Sequence[int]) -> tuple[str, str]:
    """Format a sorted sequence of month numbers into accurate contiguous ZH/EN spans."""
    uniq = sorted({int(m) for m in months if 1 <= int(m) <= 12})
    if not uniq:
        return "", ""
    runs: List[tuple[int, int]] = []
    start = prev = uniq[0]
    for m in uniq[1:]:
        if m == prev + 1:
            prev = m
        else:
            runs.append((start, prev))
            start = prev = m
    runs.append((start, prev))
    zh_parts = [f"{a}–{b}" if a != b else f"{a}" for a, b in runs]
    en_parts = [
        f"{MONTH_NAMES_SHORT[a - 1].title()}–{MONTH_NAMES_SHORT[b - 1].title()}" if a != b
        else MONTH_NAMES_SHORT[a - 1].title()
        for a, b in runs
    ]
    return "、".join(zh_parts) + " 月", ", ".join(en_parts)


def before_active_card(metrics: Dict[str, Any], editorial: Dict[str, Any],
                       quiet_months: Sequence[int], first_active: Optional[int]) -> str:
    """Compress all leading/empty 2026 months into ONE crisp fast-forward chronicle slide."""
    rows = []
    for mo in quiet_months:
        mk = f"{mo:02d}"
        issue = month_news(metrics, mo, editorial["months"][mk])
        if not issue:
            continue
        if issue.get("beats"):
            b0 = issue["beats"][0]
            brand = b0.get("brand", "")
            date_s = b0.get("date", f"2026.{mk}")
            t_zh = b0["zh"]["title"]
            t_en = b0["en"]["title"]
        else:
            brand = (issue.get("brands") or [""])[0]
            date_s = issue.get("date", f"2026.{mk}")
            t_zh = issue["zh"].get("title") or issue["zh"].get("brief", "")
            t_en = issue["en"].get("title") or issue["en"].get("brief", "")
        rows.append(
            f'<li class="rise"><span class="bf-mo">{mk}</span>{logo(brand) if brand else ""}'
            f'<div><time>{esc(date_s)}</time><strong>{ui(t_zh, t_en)}</strong></div></li>'
        )
    span_zh, span_en = _format_month_ranges(quiet_months)
    all_before = bool(first_active and all(m < first_active for m in quiet_months))
    if all_before:
        title = ui("在你开聊前，世界已加速", "Before your first chat")
        sub = ui(f"{span_zh}暂无本地记录 · 一页速览同期 AI 大事", f"No local logs in {span_en} · Quick catch-up")
    elif first_active is None:
        title = ui("这一年，AI 世界没有停", "AI kept moving all year")
        sub = ui(f"{span_zh}暂无本地记录 · 一页速览同期 AI 大事", f"No local logs in {span_en} · Quick catch-up")
    else:
        title = ui("在你暂离的月份，世界仍在加速", "While you were offline")
        sub = ui(f"{span_zh}暂无本地记录 · 一页补齐同期 AI 大事", f"No local logs in {span_en} · Quick catch-up")
    cta = f'<div class="bf-cta rise">{jump_active(first_active, "jump-bf")}</div>' if first_active else ""
    list_cls = "bf-timeline is-dense" if len(rows) > 6 else "bf-timeline"
    return headline(title, sub) + f'<ol class="{list_cls}">{"".join(rows)}</ol>' + cta


def clock_card(metrics: Dict[str, Any], ed: Dict[str, Any]) -> str:
    clock = metrics["clock"]
    nights = sum(m["late_night_count"] for m in metrics["months"])
    enriched = all("night_messages" in m for m in metrics["months"])
    total = sum(m.get("night_messages", 0) for m in metrics["months"]) if enriched else nights
    heading = f'夜深了，还有<br><em>{count(total)}</em> 条消息' if enriched else f'凌晨的 <em>{count(nights)}</em> 次提问'
    qw = clock.get("quiet_window")
    if qw:
        detail = f'22:00–05:30 亮灯 · 安静睡眠带 {qw["from"]:02d}:00–{qw["to"]:02d}:00'
        detail_en = f'22:00–05:30 active · Quiet {qw["from"]:02d}:00–{qw["to"]:02d}:00'
    else:
        detail = "22:00–05:30 的对话" if enriched else "00:00–05:30 的提问"
        detail_en = "22:00–05:30" if enriched else "00:00–05:30"
    en = f'After dark<br><em>{count(total)}</em> {"messages" if enriched else "questions"}'
    result = (headline(edition_html(heading, en) if total else ui("今夜，灯火安静", "A quiet night"),
                       ui(detail, detail_en))
              + night_city(metrics))
    if metrics["totals"]["total_messages"]:
        result += (f'<div class="curve rise"><p>{ui("24 小时消息节奏", "Around the clock")} <b>{ui("高峰", "Peak")} {count(str(clock["peak_hour"]).zfill(2))}:00</b></p>'
                   + rhythm(clock["hourly"], clock["peak_hour"], qw) + '</div>')
    quote_time = ''
    quote_date = ''
    for item in sorted(clock["late_night_moments"], key=lambda q: len(q.get("snippet", "")) > 38):
        if "00:00" <= item["time"] <= "05:30" and item.get("snippet"):
            quote_time = item["time"]
            quote_date = item["date"]
            q_text = ed.get("late_night_quote") or item["snippet"]
            result += (f'<div class="night-quotes rise"><b>{ui("凌晨提问（00:00–05:30）", "After midnight (00:00–05:30)")} {count(nights)} {ui("次", "prompts")}</b>'
                       f'<blockquote><time>{esc(item["date"][5:])}　{esc(quote_time)}　·　{esc(item["app"])}</time>'
                       f'“{excerpt_html(q_text, 42)}”</blockquote></div>')
            break
    if total and ed.get("clock_commentary"):
        note_text = ed["clock_commentary"]
        if (quote_time and quote_time in note_text) or (quote_date and quote_date in note_text):
            clauses = [c.strip() for c in re.split(r"[。；;]", note_text) if c.strip()]
            non_dup = [c for c in clauses if (not quote_time or quote_time not in c) and (not quote_date or quote_date not in c)]
            if non_dup:
                note_text = non_dup[0] + "。"
            elif clauses:
                note_text = clauses[0] + "。"
        result += f'<p class="clock-note rise">{ui(note_text, ed["clock_commentary_en"])}</p>'
    return result


def heatmap_card(metrics: Dict[str, Any]) -> str:
    """Original 365-Day Starlight Frequency Spectrum Canvas + 2-Band Activity Heatmap."""
    d, streak = metrics["busiest_day"], metrics["streak"]
    days = 366 if calendar.isleap(calendar_year(metrics)) else 365
    result = (headline(ui("全年星光声纹", "365-Day Activity Pulse")) if d["date"] else
              headline(ui("星光日历", "Your activity calendar")))
    daily_pairs = [
        {"day": dk, "prompts": int(cnt)}
        for dk, cnt in sorted((metrics.get("daily_heatmap") or {}).items())
        if int(cnt) > 0
    ]
    if d["date"] and daily_pairs:
        date = dt.date.fromisoformat(d["date"])
        wave_json = json.dumps({"daily": daily_pairs, "record": d["date"], "year": calendar_year(metrics)}, ensure_ascii=False).replace("<", "\\u003c")
        result += (
            '<div class="pulse-stage rise">'
            '<div class="pulse-head">'
            f'<b data-en="{MONTH_NAMES_EN[date.month-1].title()} {date.day} · Peak {d["messages"]:,} msgs">'
            f'最高峰 {date.month} 月 {date.day} 日 · {d["messages"]:,} 条</b>'
            f'<span class="pulse-tip">{ui("滑动声波查看任意一天", "Scrub spectrum for any day")}</span>'
            '</div>'
            '<canvas class="wave-canvas" width="840" height="250" aria-label="全年星光频率声波谱" data-en-label="365-day starlight activity waveform"></canvas>'
            f'<script type="application/json" class="wave-data">{wave_json}</script>'
            '</div>'
        )
    else:
        result += quiet_scene(1, ui("还没有点亮的日子。可以导入网页端的聊天记录补全日历。", "Import your web chats to fill in the calendar."))
    map_label = f"{days} 天星光热力图" if metrics.get("target_year_int") else "历年同日合计"
    label_en = f"{days}-day activity map" if metrics.get("target_year_int") else "All years combined"
    result += (f'<div class="calendar-year rise"><div><b>{ui(map_label, label_en)}</b>'
               f'<span>{ui("周一至周日 · 少", "Mon–Sun · Less")} <i></i> {ui("多", "More")}</span></div>{render_heatmap_svg(metrics)}</div>')
    if streak["days"]:
        result += (f'<div class="streak rise"><div>{ui("最长连续活跃", "Longest streak")} <b>{count(streak["days"])}</b> {ui("天", "days")}</div>'
                   f'<span>{esc(streak["start"])} {ui("至", "to")} {esc(streak["end"])}</span></div>')
    r = metrics.get("reunion")
    if r:
        zh = f'隔了 <b>{count(r["gap_days"])} 天</b>，你在 <time>{esc(r["return_date"])}</time> 又回到了项目「{esc(r["name"])}」。'
        en = f'After <b>{count(r["gap_days"])} days</b>, you returned to project “{esc(r["name"])}” on {esc(r["return_date"])}.'
        result += note(ui("久别重逢", "Reunion"), edition_html(zh, en))
    return result


def words_card(metrics: Dict[str, Any], ed: Dict[str, Any]) -> str:
    phrases = metrics["top_catchphrases"]
    keywords = metrics["top_keywords"]
    if not (phrases or keywords):
        return headline(ui("你的年度口头禅", "Your favorite phrase")) + quiet_scene(8, ui("还没有足够多的重复词句。", "No recurring phrases yet."))
    first = (phrases or keywords)[0]
    title = first.get("phrase") or first.get("word")
    lines = []
    for field, items, label in (("phrase", phrases[1:4], "口头禅"), ("word", keywords[:3] if phrases else keywords[1:4], "常用词")):
        if items:
            row = "".join(f'<span>{esc(item[field])} <b>{count(item["count"])}</b></span>' for item in items)
            lines.append(f'<div class="phrases" role="group" aria-label="{label}" '
                         f'data-en-label="{"Phrases" if field=="phrase" else "Keywords"}">{row}</div>')
    return (headline(ui("这一句，很像你。", "That sounds like you")) +
            f'<div class="saying rise"><strong>“{esc(title)}”</strong><p>{ui("在提问里出现了", "In your prompts")} <b>{count(first["count"])}</b> {ui("次", "times")}</p></div>'
            f'<div class="word-list rise">{"".join(lines)}</div>'
            f'<blockquote class="word-note rise">{ui(ed["catchphrase_commentary"], ed["catchphrase_commentary_en"])}</blockquote>')


def share_entries(m: Dict[str, Any]) -> list:
    total = m["total_messages"]
    entries = [(a["label"], a["messages"], a["id"]) for a in m["top_apps"][:4]]
    rest = total - sum(value for _, value, _ in entries)
    if rest > 0:
        entries.append(("其他", rest, ""))
    return entries


def month_ring(m: Dict[str, Any]) -> str:
    """A clockwise, non-overlapping segment for every item in the visible key."""
    entries = share_entries(m)
    if not entries or not m["total_messages"]:
        return ""
    segments, cursor = [], 0
    for j, (name, value, _) in enumerate(entries):
        share = value / m["total_messages"]
        segments.append(f'<circle class="segment" cx="50" cy="50" r="43" pathLength="1" '
                        f'transform="rotate({cursor*360-90:.6f} 50 50)" stroke="{APP_COLORS[j]}" '
                        f'style="--portion:{share:.7f}" stroke-dasharray="{share:.7f} 1">'
                        f'<title data-en="{esc(name) if name != "其他" else "Other"} · {value:,} messages">{esc(name)} · {value:,} 条</title></circle>')
        cursor += share
    mark = logo(entries[0][2]) if entries[0][2] else ""
    return ('<div class="month-ring rise"><svg viewBox="0 0 100 100" role="img" '
            'aria-label="本月各应用消息占比" data-en-label="Share of messages by tool" fill="none" stroke-width="6">'
            '<circle cx="50" cy="50" r="49" stroke="#ffffff45" stroke-width=".7" stroke-dasharray=".65 4.48"/>'
            + "".join(segments) + f'</svg>{mark}</div>')


def app_share(m: Dict[str, Any], separate: bool = False) -> str:
    total = m["total_messages"]
    if not total:
        return ""
    bars, legend = [], []
    for j, (name, value, app_id) in enumerate(share_entries(m)):
        share = value / total
        label = f"{share:.1%}".replace(".0%", "%") if share >= .001 else "<0.1%"
        style = f'--ink:{APP_COLORS[j]}'
        title = (f'title="{esc(name)} · {value:,} 条" '
                 f'data-en-title="{esc(name) if app_id else "Other"} · {value:,} messages"')
        bar = ""
        if separate:
            bar = f'<i class="bar" {title}><i style="width:{share:.5%}"></i></i>'
        else:
            bars.append(f'<i style="{style};flex:{int(max(0, value))}" {title}></i>')
        legend.append(f'<span style="{style}">{logo(app_id) if app_id else ""}{esc(name) if app_id else ui(name, "Other")}{bar}<b>{count(label)}</b></span>')
    ribbon = "" if separate else '<div class="bar">' + "".join(bars) + '</div>'
    return f'<div class="mix rise">{ribbon}<div class="key">{"".join(legend)}</div></div>'


def month_card(m: Dict[str, Any], ed: Dict[str, Any], metrics: Dict[str, Any]) -> str:
    month = m["month"]
    issue = month_news(metrics, month, ed)
    if not m["active"]:
        if issue:
            return issue_card(month, metrics["year"], issue)
        return headline(ui(f"{month} 月", MONTH_NAMES_EN[month-1].title())) + quiet_scene(month, ui("本月未检测到本地记录 · 可导入网页端补全", "No local messages. Import a web archive to fill in this month."))
    if not metrics.get("target_year_int"):
        delta, delta_en = "历年同月合计", "Across all years"
    elif m["mom_delta_pct"] is None:
        delta, delta_en = "首次点亮", "First active month"
    else:
        prev = metrics["months"][month-2]
        against = "环比" if prev["active"] else "较上个活跃月"
        comparison = "last month" if prev["active"] else "last active month"
        if m["mom_delta_pct"] == 0:
            delta = f"{against}持平"
            delta_en = f"Flat vs {comparison}"
        else:
            delta = f'{against} {m["mom_delta_pct"]:+,}%'
            delta_en = f'{m["mom_delta_pct"]:+,}% vs {comparison}'
    if month == metrics["peak_month"]["month"]:
        delta += "　·　全年峰值" if metrics.get("target_year_int") else "　·　峰值"
        delta_en += " · Peak"
    stats = (("活跃天数", "Days", "active_days"), ("对话段数", "Chats", "sessions"),
             ("消息总数", "Messages", "total_messages"), ("对话字数", "Characters", "total_chars"))
    layout = month_layout(month)
    values = []
    for label, en, key in stats:
        n = char_split(m)[2] if key == "total_chars" else int(m[key])
        zh_number = fmt_chars_cn(n)[:-1] if key == "total_chars" else fmt_num(n)
        en_number = compact_english(n)
        figure = count(zh_number) if zh_number == en_number else edition_html(count(zh_number), count(en_number))
        values.append(f'<div><b>{figure}</b><span>{ui(label, en)}</span></div>')
    kpis = f'<div class="kpis rise">{"".join(values)}</div>'
    topics = local_list(ed["topics"], ed.get("topics_en"), "li", 3)
    title = "".join(f'<span data-edition="zh">{counted_text(line)}</span>' for line in ed["headline"].split(" · ", 1))
    title += "".join(f'<span data-edition="en">{counted_text(line)}</span>' for line in ed["headline_en"].split(" · ", 1))
    h2_cls = ' class="sans-fallback"' if needs_sans_fallback(ed["headline"]) else ""
    header = f"""<header class="month-title rise">
      <div><b>{ui(f"{month:02d} 月", MONTH_NAMES_EN[month-1].title())}</b> <small>{counted_pair(delta, delta_en)}</small></div>
      <h2{h2_cls}>{title}</h2>
    </header>"""
    quote = f'<p class="highlight rise">{edition_html(press_names(ed["highlight"]), press_names(ed["highlight_en"]))}</p>'

    subjects = f'<ol class="topics rise">{topics}</ol>'
    scene = f'<div class="month-scene" aria-hidden="true">{landscape(month)}</div>'
    spark = daily_sparkline(metrics, month, wide=layout == "wave-sprint")
    mix = app_share(m, separate=layout == "asymmetric-poster")
    momentum = f'<div class="momentum">{spark}{mix}</div>'
    if layout == "hero-stat":
        body = f'{kpis}{momentum}<div class="month-pair">{subjects}{scene}</div>{quote}'
    elif layout == "orbital-ring":
        body = (f'<div class="orbital-pair">{month_ring(m)}{kpis}</div>{momentum}'
                f'{quote}{subjects}')
    elif layout == "cinematic-bleed":
        body = f'{scene}{kpis}{momentum}{subjects}{quote}'
    elif layout == "asymmetric-poster":
        body = (f'{kpis}<div class="month-pair">{scene}<div>{subjects}{quote}</div></div>'
                f'<div class="momentum">{mix}{spark}</div>')
    elif layout == "wave-sprint":
        body = f'{spark}{kpis}{mix}{subjects}{quote}'
    else:
        body = f'{kpis}{momentum}{quote}{subjects}'

    # v8 Dual-Track Anchor: embed concise world-news anchor bar directly inside the active month slide
    # (click "阅读月报" to flip/read full bilingual dispatch on demand, eliminating forced extra news swipes!)
    dispatch_bar = ""
    if issue:
        if issue.get("beats"):
            b0 = issue["beats"][0]
            b_brand = b0.get("brand", "")
            b_date = b0.get("date", f"2026.{month:02d}")
            b_zh = b0["zh"]["title"]
            b_en = b0["en"]["title"]
        else:
            b_brand = (issue.get("brands") or [""])[0]
            b_date = issue.get("date", f"2026.{month:02d}")
            b_zh = issue["zh"].get("title") or issue["zh"].get("brief", "")
            b_en = issue["en"].get("title") or issue["en"].get("brief", "")
        echo_tag = ""
        if isinstance(issue.get("echo"), dict) and issue["echo"].get("zh", {}).get("badge"):
            echo_tag = f'<em class="md-tag">{ui(issue["echo"]["zh"]["badge"], issue["echo"]["en"]["badge"])}</em>'
        elif isinstance(issue.get("flight"), dict) and issue["flight"].get("zh", {}).get("badge"):
            echo_tag = f'<em class="md-tag">{ui(issue["flight"]["zh"]["badge"], issue["flight"]["en"]["badge"])}</em>'
        dispatch_bar = (
            '<div class="month-dispatch rise">'
            f'{logo(b_brand) if b_brand else ""}'
            f'<div class="md-copy"><span class="md-meta">{esc(b_date)}{echo_tag}</span>'
            f'<strong>{ui(b_zh, b_en)}</strong></div>'
            f'<button type="button" class="issue-toggle md-btn">{ui("月报", "News")} ↗</button>'
            '</div>'
        )
    return header + body + dispatch_bar


def _fmt_duration(mins: Any) -> Tuple[str, str, str]:
    """Return (zh_long, en_long, short) duration strings from active minutes."""
    try:
        m = float(mins or 0)
    except (TypeError, ValueError):
        return "", "", ""
    if m >= 60.0:
        hrs = round(m / 60.0, 1)
        h_s = f"{int(hrs)}" if hrs.is_integer() else f"{hrs:.1f}"
        return f"{h_s} 小时", f"{h_s}h", f"{h_s}h"
    if m >= 1.0:
        mi = int(round(m))
        return f"{mi} 分钟", f"{mi}m", f"{mi}m"
    return "", "", ""


def _short_chat_date(iso_s: str, single_year: bool) -> str:
    """Format YYYY-MM-DD compactly as M/D inside a single-year deck."""
    text = (iso_s or "").strip()
    if single_year and len(text) >= 10 and text[4] == "-" and text[7] == "-":
        try:
            return f"{int(text[5:7])}/{int(text[8:10])}"
        except ValueError:
            pass
    return text


def mixtape_card(metrics: Dict[str, Any]) -> str:
    """1-second-clarity Longest Chats slide: #01 Hero + labeled daily bar chart + #02–#05 proportional bars."""
    top_list = list(metrics.get("mixtape_top10") or [])
    ls = metrics.get("longest_session") or {}
    ls_days_raw = [d for d in (metrics.get("longest_session_days") or []) if int(d.get("prompts") or 0) > 0]
    if not top_list and not int(ls.get("turns") or 0):
        return headline(ui("聊到忘了时间", "The longest chats")) + quiet_scene(
            9, ui("这张清单暂时留白。", "No conversations yet."))

    single_year = bool(metrics.get("target_year_int"))
    hero: Dict[str, Any]
    runners: List[Dict[str, Any]]
    ls_days: List[Dict[str, Any]] = []

    if int(ls.get("turns") or 0) > 0:
        ls_turns = int(ls["turns"])
        match_idx = next(
            (idx for idx, s in enumerate(top_list)
             if (s.get("date") == ls.get("date") and int(s.get("turns") or 0) == ls_turns and s.get("app") == ls.get("app"))
             or (ls.get("title") and s.get("title") == ls.get("title") and int(s.get("turns") or 0) == ls_turns)),
            -1,
        )
        if match_idx >= 0:
            hero = dict(top_list[match_idx])
            if ls.get("duration_min") and not hero.get("duration_min"):
                hero["duration_min"] = ls["duration_min"]
            if ls.get("messages") and not hero.get("messages"):
                hero["messages"] = ls["messages"]
            runners = [s for j, s in enumerate(top_list) if j != match_idx]
            ls_days = ls_days_raw
        elif (ls.get("title") or "").strip() or not top_list:
            hero = dict(ls)
            runners = list(top_list)
            ls_days = ls_days_raw
        else:
            hero = dict(top_list[0])
            runners = list(top_list[1:])
    else:
        hero = dict(top_list[0])
        runners = list(top_list[1:])

    hero_turns = int(hero.get("turns") or 0)
    hero_msgs = int(hero.get("messages") or 0)
    hero_app = str(hero.get("app") or "")
    raw_hero_title = str(hero.get("title") or "").strip()
    hero_title_html = excerpt_html(raw_hero_title, 42) if raw_hero_title else ui("未命名对话", "Untitled chat")
    dur_zh, dur_en, dur_short = _fmt_duration(hero.get("duration_min"))
    day_cnt = len(ls_days)

    if day_cnt >= 2 and dur_zh:
        sub = edition_html(
            f'最长一段深聊 <b>{esc(dur_zh)}</b> · <b>{day_cnt} 天</b>陆续聊完 <b>{hero_turns:,} 轮</b>',
            f'Longest chat: <b>{esc(dur_en)}</b> across <b>{day_cnt} active days</b> · <b>{hero_turns:,} turns</b>',
        )
    elif day_cnt >= 2:
        sub = edition_html(
            f'最长一段深聊 <b>{hero_turns:,} 轮</b> · <b>{day_cnt} 个活跃日</b>陆续返场',
            f'Longest chat: <b>{hero_turns:,} turns</b> across <b>{day_cnt} active days</b>',
        )
    elif dur_zh:
        sub = edition_html(
            f'最长一段连聊 <b>{esc(dur_zh)}</b> · 一口气深聊 <b>{hero_turns:,} 轮</b>',
            f'Longest marathon: <b>{esc(dur_en)}</b> · <b>{hero_turns:,} turns</b>',
        )
    elif hero_msgs:
        sub = edition_html(
            f'最长一段深聊 <b>{hero_turns:,} 轮</b> · 共往返 <b>{hero_msgs:,} 条</b>消息',
            f'Longest chat: <b>{hero_turns:,} turns</b> · <b>{hero_msgs:,}</b> messages',
        )
    else:
        sub = ""

    if day_cnt >= 2:
        first_d = _short_chat_date(str(ls_days[0]["day"]), single_year)
        last_d = _short_chat_date(str(ls_days[-1]["day"]), single_year)
        span_text = f"{first_d}–{last_d}" if first_d != last_d else first_d
    else:
        span_text = _short_chat_date(str(hero.get("date") or ""), single_year)

    meta_parts_zh: List[str] = []
    meta_parts_en: List[str] = []
    if dur_short:
        meta_parts_zh.append(esc(dur_short))
        meta_parts_en.append(esc(dur_short))
    if hero_msgs:
        meta_parts_zh.append(f"{hero_msgs:,} 条")
        meta_parts_en.append(f"{hero_msgs:,} msgs")
    hero_meta_html = (
        f'<span class="mt-hero-meta">{edition_html(" · ".join(meta_parts_zh), " · ".join(meta_parts_en))}</span>'
        if meta_parts_zh else ""
    )

    days_html = ""
    if day_cnt >= 2:
        shown_days = ls_days
        if len(shown_days) > 24:
            peak_idx = max(range(len(shown_days)), key=lambda idx: int(shown_days[idx]["prompts"]))
            step = (len(shown_days) - 1) / 23.0
            picks = {0, len(shown_days) - 1, peak_idx}
            for k in range(24):
                picks.add(round(k * step))
            shown_days = [shown_days[idx] for idx in sorted(picks)[:24]]

        total_day_p = sum(int(d["prompts"]) for d in ls_days) or max(1, hero_turns)
        max_day_p = max(int(d["prompts"]) for d in shown_days)
        peak_day = max(shown_days, key=lambda d: int(d["prompts"]))
        peak_label = _short_chat_date(str(peak_day["day"]), single_year)
        peak_p = int(peak_day["prompts"])
        def_tip_zh = f"峰值 {peak_label} · {peak_p} 轮"
        def_tip_en = f"Peak {peak_label} · {peak_p} turns"

        cols = []
        for idx, d in enumerate(shown_days):
            p = int(d["prompts"])
            short_d = _short_chat_date(str(d["day"]), single_year)
            h_pct = max(10.0, (p / max_day_p) * 100.0)
            alpha = 0.56 + 0.44 * (p / max_day_p)
            pct = max(1, round((p / total_day_p) * 100))
            is_peak = d is peak_day
            cls = "mt-col is-peak" if is_peak else "mt-col"
            cols.append(
                f'<button type="button" class="{cls}" style="--i:{idx}" '
                f'data-day="{esc(short_d)}" data-prompts="{p}" data-pct="{pct}" '
                f'aria-label="{esc(short_d)} {p} 轮" data-en-label="{esc(short_d)} {p} turns">'
                f'<em class="mt-val">{p}</em>'
                f'<span class="mt-rail"><i class="mt-bar" style="height:{h_pct:.1f}%;--bar-a:{alpha:.2f}"></i></span>'
                f'<span class="mt-day">{esc(short_d)}</span>'
                '</button>'
            )
        dense_cls = " is-dense" if len(shown_days) > 9 else ""
        range_html = ""
        if dense_cls:
            d0 = _short_chat_date(str(ls_days[0]["day"]), single_year)
            d1 = _short_chat_date(str(ls_days[-1]["day"]), single_year)
            range_html = (
                f'<div class="mt-range"><span>{esc(d0)}</span>'
                f'<span>{ui(f"共 {day_cnt} 个活跃日", f"{day_cnt} active days")}</span>'
                f'<span>{esc(d1)}</span></div>'
            )
        days_html = (
            '<div class="mt-days">'
            '<div class="mt-days-head">'
            f'<span class="mt-days-label">{ui("每日提问分布", "Turns by day")}'
            + (f' <small>· {esc(span_text)}</small>' if span_text else '')
            + '</span>'
            f'<span class="mt-days-tip" data-default-zh="{esc(def_tip_zh)}" data-default-en="{esc(def_tip_en)}">'
            f'{ui(def_tip_zh, def_tip_en)}</span>'
            '</div>'
            f'<div class="mt-bars{dense_cls}" role="group" aria-label="最长单聊每日提问分布" data-en-label="Longest chat daily turns">{"".join(cols)}</div>'
            f'{range_html}'
            '</div>'
        )

    app_chip = f'{logo(hero_app)}<span>{esc(hero_app)}</span>' if hero_app else ""
    span_chip = f'<span class="mt-span">{esc(span_text)}</span>' if (span_text and not days_html) else ""
    sep = '<i class="mt-dot" aria-hidden="true">·</i>'
    eyebrow_bits = [f'<span class="mt-rank-pill">01</span>', f'<span class="mt-tag">{ui("年度最长单聊", "Longest chat")}</span>']
    if app_chip:
        eyebrow_bits.append(f'{sep}<span class="mt-app">{app_chip}</span>')
    if span_chip:
        eyebrow_bits.append(f'{sep}{span_chip}')

    hero_html = (
        '<div class="mt-hero rise">'
        '<div class="mt-hero-top">'
        '<div class="mt-hero-info">'
        f'<div class="mt-eyebrow">{"".join(eyebrow_bits)}</div>'
        f'<h3 class="mt-title">{hero_title_html}</h3>'
        '</div>'
        '<div class="mt-hero-stat">'
        f'<strong>{count(hero_turns)} <small>{ui("轮", "turns")}</small></strong>'
        f'{hero_meta_html}'
        '</div>'
        '</div>'
        f'{days_html}'
        '</div>'
    )

    limit = 4 if days_html else 5
    shown_runners = runners[:limit]
    max_turns = max([hero_turns] + [int(s.get("turns") or 0) for s in shown_runners] + [1])

    def runner_row(rank: int, s: Dict[str, Any]) -> str:
        t_val = int(s.get("turns") or 0)
        rel_pct = max(6.0, min(100.0, (t_val / max_turns) * 100.0))
        d_short = _short_chat_date(str(s.get("date") or ""), single_year)
        app_s = str(s.get("app") or "")
        msgs_v = int(s.get("messages") or 0)
        raw_runner_title = str(s.get("title") or "").strip()
        runner_title_html = excerpt_html(raw_runner_title, 30) if raw_runner_title else ui("未命名对话", "Untitled chat")
        zh_bits = [b for b in (d_short, app_s, f"{msgs_v:,} 条消息" if msgs_v else "") if b]
        en_bits = [b for b in (d_short, app_s, f"{msgs_v:,} msgs" if msgs_v else "") if b]
        return (
            '<li class="rise">'
            f'<span class="mt-rank">{rank:02d}</span>'
            '<div class="mt-mid">'
            f'<b>{runner_title_html}</b>'
            f'<span class="mt-meter" aria-hidden="true"><i style="width:{rel_pct:.1f}%"></i></span>'
            f'<p>{edition_html(esc(" · ".join(zh_bits)), esc(" · ".join(en_bits)))}</p>'
            '</div>'
            f'<strong>{count(t_val)} <small>{ui("轮", "turns")}</small></strong>'
            '</li>'
        )

    list_html = ""
    if shown_runners:
        rows = "".join(runner_row(rank, s) for rank, s in enumerate(shown_runners, 2))
        list_html = (
            '<div class="mt-list-head rise">'
            f'<span>{ui("其他高能长聊", "More long chats")}</span>'
            f'<span>{ui("长度按 #01 比例", "Scaled to #01")}</span>'
            '</div>'
            f'<ol class="tracks">{rows}</ol>'
        )

    return headline(ui("聊到忘了时间", "The longest chats"), sub) + hero_html + list_html


def studio_modal(brand: Optional[Dict[str, str]]) -> str:
    """Offline studio attribution & same-Skill pickup modal (zero external links or requests)."""
    if not brand:
        return ""
    studio_zh_raw = str(brand["studio_zh"])
    studio_en_raw = str(brand["studio_en"])
    account_raw = str(brand["account"])
    keyword_raw = str(brand["keyword"])
    studio_zh = esc(studio_zh_raw)
    studio_en = esc(studio_en_raw)
    account = esc(account_raw)
    keyword = esc(keyword_raw)
    url = esc(brand["url"])
    repo_url_raw = str(brand.get("repo_url") or "").strip()
    repo_url = esc(repo_url_raw)
    star_btn = (
        f'\n      <button type="button" class="studio-copy is-star is-full" data-open-url="{repo_url}" '
        f'data-copy="{repo_url}" data-opened-zh="已打开 GitHub · 感谢点 ⭐" data-opened-en="Opened GitHub · Thanks ⭐" '
        f'data-copied-zh="已复制仓库链接 ✓" data-copied-en="Copied Repo Link ✓">'
        f'⭐ {ui("去 GitHub 点颗 Star 收藏", "Star on GitHub to Bookmark")}</button>'
    ) if repo_url else ""
    first_cls = "studio-copy" if repo_url else "studio-copy is-primary"
    return f"""
<dialog id="studio-modal" aria-label="{studio_zh} · 获取同款 AI 年报" data-en-label="{studio_en} · Get AI Wrapped">
  <div class="studio-sheet">
    <header class="studio-head">
      <span>✦ {ui(studio_zh_raw + " 出品", "Crafted by " + studio_en_raw)}</span>
      <button type="button" class="studio-close" aria-label="关闭" data-en-label="Close">×</button>
    </header>
    <h3>{ui("免费生成你的年度 AI 报告", "Make your own AI Wrapped")}</h3>
    <p class="studio-desc">{ui("本地脚本采集与离线网页渲染，开源 Skill 支持 20+ 款 AI 工具；欢迎去 GitHub 点 Star 收藏不迷路。", "Local script & standalone offline HTML Skill supporting 20+ AI tools — star on GitHub to bookmark updates.")}</p>
    <div class="studio-qr-wrap">
      <div class="brand-qr large" role="img" aria-label="扫码获取同款 AI 年报 Skill" data-en-label="Scan for AI Wrapped Skill"></div>
      <p>{edition_html(f"扫码了解宇数工作室 · 一键获取同款提示词<br>或微信搜公众号「{account}」回复「{keyword}」", f'Scan for Yushu Studio &amp; one-tap prompt<br>or search WeChat "{account}"')}</p>
    </div>
    <div class="studio-actions">{star_btn}
      <button type="button" class="{first_cls}" data-copy="{account}" data-copied-zh="已复制公众号名 ✓" data-copied-en="Copied ✓">{ui(f"复制公众号「{account_raw}」", f'Copy "{account_raw}"')}</button>
      <button type="button" class="studio-copy" data-copy="{url}" data-copied-zh="已复制获取页链接 ✓" data-copied-en="Copied Link ✓">{ui("复制获取页链接", "Copy Prompt Page")}</button>
    </div>
  </div>
</dialog>"""


def pack_dial_svg() -> str:
    """Fine champagne-gold celestial astrolabe ring framing the 4090 booster pack."""
    return (
        '<svg class="pack-dial" viewBox="0 0 460 460" fill="none" aria-hidden="true">'
        '<defs><g id="packRose" stroke="currentColor">'
        '<path d="M2 230h18M42 230h24M31 212v36" stroke-width=".85"/>'
        '<path d="M31 204q2 24 15 26-13 2-15 26-2-24-15-26 13-2 15-26Z" fill="#f7e3a8"/>'
        '<path d="M31 183q.5 6 4 7-3.5 1-4 7-.5-6-4-7 3.5-1 4-7ZM31 263q.5 6 4 7-3.5 1-4 7-.5-6-4-7 3.5-1 4-7Z" fill="currentColor" stroke="none"/>'
        '</g></defs>'
        '<g stroke="currentColor" stroke-width=".75">'
        '<circle cx="230" cy="230" r="196" opacity=".48"/>'
        '<circle cx="230" cy="230" r="191" stroke-width="2.4" pathLength="360" stroke-dasharray=".22 1.78" opacity=".56"/>'
        '<circle cx="230" cy="230" r="181" opacity=".55"/>'
        '<circle cx="230" cy="230" r="176" stroke-width="10" pathLength="360" stroke-dasharray=".24 14.76" opacity=".68"/>'
        '</g>'
        '<use href="#packRose"/><use href="#packRose" transform="rotate(180 230 230)"/>'
        '</svg>'
    )


def pack_overlay(include_video: bool) -> str:
    """Interactive 100bcards-style astrolabe stage × 4090 Blender 1:1 foil pack reveal."""
    video = (f'<video class="pack-video" data-pack-video="{PACK_VIDEO}" muted '
             f'playsinline preload="none" aria-hidden="true"></video>') if include_video else ""
    return (
        '<div class="pack-overlay">'
        + pack_dial_svg()
        + '<div class="pack-orbit" aria-hidden="true"><i></i></div>'
        + '<div class="pack-orbit second" aria-hidden="true"><i></i></div>'
        + '<div class="pack-shadow" aria-hidden="true"></div>'
        + '<div class="pack-stage">'
        + '<div class="pack-sealed" aria-hidden="true"></div>'
        + video
        + '<div class="pack-flash" aria-hidden="true"></div>'
        + '<div class="pack-mouth" aria-hidden="true"><i></i></div>'
        + '<button type="button" class="pack-tear-trigger" '
        + 'aria-label="向右撕开或点击拆开年度珍藏卡" data-en-label="Swipe right or tap to unseal your collector card">'
        + '<span class="pack-seam" aria-hidden="true"><i class="pack-seam-fill"></i><i class="pack-seam-spark"></i></span>'
        + f'<span class="pack-cta">{ui("向右划开或轻触 · 拆开珍藏卡", "Swipe seal or tap · Unseal card")}</span>'
        + '</button>'
        + '</div>'
        + '</div>'
    )


BIG_THREE_FAMILIES = ("openai", "claude", "gemini")


def _primary_big_three_family(metrics: Dict[str, Any]) -> str:
    """Detect whether the user's primary annual AI belongs to the Big Three (openai/claude/gemini)."""
    app_map = {
        "codex": "openai",
        "chatgpt": "openai",
        "openai": "openai",
        "claude-code": "claude",
        "claude": "claude",
        "anthropic": "claude",
        "antigravity": "gemini",
        "gemini-cli": "gemini",
        "gemini": "gemini",
        "google": "gemini",
    }
    top_models = metrics.get("top_models") or []
    if top_models:
        bk = brand_key(str(top_models[0].get("model") or ""))
        if bk in BIG_THREE_FAMILIES:
            return bk
    fam_leader = str((metrics.get("families") or {}).get("leader") or "").strip().lower()
    if fam_leader in BIG_THREE_FAMILIES:
        return fam_leader
    top_apps = metrics.get("top_apps") or []
    if top_apps:
        aid = str(top_apps[0].get("id") or "").strip().lower()
        if aid in app_map:
            return app_map[aid]
    return ""


def _effective_card_weights(pool: Sequence[Dict[str, Any]], primary_family: str) -> List[float]:
    """Boost the matching Big-Three exclusive card while preserving exact odds for all other cards."""
    weights = [float(c.get("prob", 1.0)) for c in pool]
    if primary_family not in BIG_THREE_FAMILIES:
        return weights
    big3_idx = [i for i, c in enumerate(pool) if c.get("family") in BIG_THREE_FAMILIES]
    matched = [i for i in big3_idx if pool[i].get("family") == primary_family]
    if not matched or len(big3_idx) < 2:
        return weights
    big3_sum = sum(weights[i] for i in big3_idx)
    others = [i for i in big3_idx if i != matched[0]]
    other_w = min(2.0, big3_sum / (len(big3_idx) * 3.0))
    boosted_w = max(weights[matched[0]], big3_sum - other_w * len(others))
    for i in others:
        weights[i] = other_w
    weights[matched[0]] = boosted_w
    return weights


def draw_collector_card(metrics: Dict[str, Any], card_choice: str = "auto",
                        seed: Optional[str] = None, include_mascot: bool = True) -> Dict[str, Any]:
    """Draw one locked collector card edition (Scheme B: one draw per generated report)."""
    choice = (card_choice or "auto").strip().lower()
    if choice != "auto":
        for card in CARD_CATALOG:
            if card["id"].lower() == choice:
                return card
        matches = [c for c in CARD_CATALOG if choice in c["id"].lower() or choice in c["name_zh"].lower() or choice in c["name_en"].lower()]
        if matches:
            return matches[0]
        valid = ", ".join(c["id"] for c in CARD_CATALOG)
        raise ValueError(f"Unknown --card '{card_choice}'. Choose 'auto' or one of: {valid}")

    is_2026 = metrics.get("target_year_int") == 2026
    pool = [c for c in CARD_CATALOG if (is_2026 or c.get("timeless"))]
    if not include_mascot:
        pool = [c for c in pool if c["id"] != "10-blue-whale-girl"]
    if not pool:
        pool = CARD_CATALOG
    primary_family = _primary_big_three_family(metrics)
    weights = _effective_card_weights(pool, primary_family)
    total_w = sum(weights)
    rng = random.Random(seed) if seed is not None else random.SystemRandom()
    pick = rng.uniform(0.0, total_w)
    acc = 0.0
    for card, w in zip(pool, weights):
        acc += w
        if pick <= acc:
            return card
    return pool[-1]


def _fmt_card_prob(prob: float) -> str:
    return f"{int(prob)}%" if float(prob).is_integer() else f"{prob:.1f}%"


def _slot_font_var(ff: str) -> str:
    return {
        "display": "var(--display)",
        "tall": "var(--tall)",
        "poster": "var(--poster)",
        "editorial": "var(--editorial)",
        "aero": "var(--aero)",
        "serif": "var(--serif)",
        "song": "var(--serif)",
        "brush": "var(--brush)",
        "mono": "var(--mono)",
    }.get(ff, "var(--sans)")


def _slot_style(x: float, y: float, max_w: float, align: str = "left",
                fs: float = 18.0, fw: int = 500, ff: str = "sans",
                color: str = "#ffffff", rot: float = 0.0) -> str:
    lh = "0.90" if ff == "tall" else ("0.96" if ff in ("poster", "editorial") or fs >= 60 else "1.22")
    parts = [
        f"left:{x / 540 * 100:.4f}%",
        f"top:{y / 720 * 100:.4f}%",
        f"--mw:{max_w / 540 * 100:.4f}%",
        f"--fs:{fs:.2f}",
        f"line-height:{lh}",
        f"font-weight:{int(fw)}",
        f"font-family:{_slot_font_var(ff)}",
        f"color:{color}",
    ]
    if ff == "tall":
        parts.append("letter-spacing:0.02em")
    elif ff == "aero":
        parts.append("letter-spacing:0.03em")
    tx = "-50%" if align == "center" else ("-100%" if align == "right" else "0")
    if rot and abs(rot) > 0.2:
        parts.append(f"transform:translateX({tx}) rotate({rot:.1f}deg)")
    elif tx != "0":
        parts.append(f"transform:translateX({tx})")
    if align != "left":
        parts.append(f"text-align:{align}")
    return ";".join(parts)


def share_card(metrics: Dict[str, Any], ed: Dict[str, Any],
               brand: Optional[Dict[str, str]] = None,
               edition: Optional[Dict[str, Any]] = None,
               include_game: bool = True) -> str:
    """16-Edition Collectible Blind-Box Share Card (Scheme B: one drawn edition locked per report)."""
    card = edition or draw_collector_card(metrics)
    t = metrics["totals"]
    year_str = _strip_ctrl(metrics["year"])
    user_raw = _strip_ctrl(metrics["user_name"])
    user_handle = f"@{user_raw}"
    active_stamp = f"{t['active_days']}D" if t["active_days"] else "SIDE A"

    # Core 5 user metrics (airy poster diet — zero dense prose or AI-slop pill chips)
    if t["total_messages"]:
        _, _, tot_chars = char_split(t)
        if tot_chars >= 10_000:
            words_num_zh = f"{tot_chars / 10_000:.1f}"
            words_unit_zh = "万字"
        else:
            words_num_zh = f"{tot_chars:,}"
            words_unit_zh = "字"
        words_num_en = compact_english(tot_chars)
        words_unit_en = "chars"
    else:
        words_num_zh, words_unit_zh = "0", "字"
        words_num_en, words_unit_en = "0", "chars"

    if metrics.get("top_catchphrases"):
        c0 = metrics["top_catchphrases"][0]
        phrase_val = _strip_ctrl(c0["phrase"])
        phrase_cnt = f'×{int(c0["count"]):,}'
    else:
        phrase_val = "待揭晓" if not t["total_messages"] else "—"
        phrase_cnt = ""

    if metrics.get("top_keywords"):
        k0 = metrics["top_keywords"][0]
        word_val = _strip_ctrl(k0["word"])
        word_cnt = f'×{int(k0["count"]):,}'
    else:
        word_val = "待记录" if not t["total_messages"] else "—"
        word_cnt = ""

    if metrics.get("top_apps"):
        a0 = metrics["top_apps"][0]
        agent_id = _strip_ctrl(a0["id"])
        agent_val = _strip_ctrl(a0["label"])
    else:
        agent_id, agent_val = "", "—"

    if metrics.get("top_models"):
        m0 = metrics["top_models"][0]
        model_id = _strip_ctrl(m0["model"])
        model_val = _strip_ctrl(public_model_name(model_id) or model_id)
    else:
        model_id, model_val = "", "—"

    agent_brand_key = brand_key(agent_id) if agent_id else ""
    model_brand_key = brand_key(model_id) if model_id else ""

    # Claude ban status: ONLY surface when Claude was actually used AND banned (or manually overridden)
    ban_note_zh = ban_note_en = ""
    ban_ev = metrics.get("claude_bans")
    if ban_ev is not None and claude_was_used(metrics):
        ban_n = ban_ev["manual_override"] if ban_ev.get("manual_override") is not None else ban_ev["detected_incidents"]
        if ban_n >= 3:
            ban_note_zh, ban_note_en = f"Claude 封号 ×{ban_n} · 越封越勇", f"Claude Bans ×{ban_n} · Unstoppable"
        elif ban_n >= 1:
            ban_note_zh, ban_note_en = f"Claude 封号 ×{ban_n} · 幸存者", f"Claude Bans ×{ban_n} · Survivor"
        elif ban_ev.get("manual_override") == 0 or ban_ev.get("claude_messages", 0) > 0:
            ban_note_zh, ban_note_en = "Claude 0 封号 · 稳如老狗", "0 Claude Bans · Unscathed"

    credit_title_zh = f'{brand["studio_zh"]} 出品' if brand else ""
    credit_title_en = str(brand["studio_en"]).upper() if brand else ""
    credit_sub_zh = "同款扫码获得" if brand else ""
    credit_sub_en = "Scan for yours" if brand else ""

    # Resolve every declarative slot in the drawn edition for BOTH live DOM & 1080x1440 Canvas export
    text_map: Dict[str, tuple[str, str]] = {
        "user": (user_handle, user_handle),
        "year": (year_str, year_str),
        "user_year": (f"{user_handle} · {year_str}", f"{user_handle} · {year_str}"),
        "active_stamp": (active_stamp, active_stamp),
        "words_label": ("年度字数", "TOTAL WORDS"),
        "words_num": (words_num_zh, words_num_en),
        "words_unit": (words_unit_zh, words_unit_en),
        "phrase_label": ("年度口头禅", "CATCHPHRASE"),
        "phrase_val": (phrase_val, phrase_val if t["total_messages"] else "To come"),
        "phrase_cnt": (phrase_cnt, phrase_cnt),
        "word_label": ("最常说的词", "TOP WORD"),
        "agent_label": ("年度 Agent", "TOP AGENT"),
        "agent_val": (agent_val, agent_val),
        "model_label": ("年度模型", "TOP MODEL"),
        "model_val": (model_val, model_val),
        "credit_title": (credit_title_zh, credit_title_en),
        "credit_sub": (credit_sub_zh, credit_sub_en),
    }
    pair_map: Dict[str, tuple[str, str, str, str]] = {
        "user_year_pair": (user_handle, year_str, user_handle, year_str),
        "words": (words_num_zh, words_unit_zh, words_num_en, words_unit_en),
        "phrase": (phrase_val, phrase_cnt, phrase_val if t["total_messages"] else "To come", phrase_cnt),
        "word": (word_val, word_cnt, word_val if t["total_messages"] else "To come", word_cnt),
    }

    slot_nodes: List[str] = []
    export_slots: List[Dict[str, Any]] = []

    for sl in card["slots"]:
        kind = sl["kind"]
        key = sl.get("key", "")
        if kind == "qr":
            if not brand:
                continue
            q_style = (f'left:{sl["x"] / 540 * 100:.4f}%;top:{sl["y"] / 720 * 100:.4f}%;'
                       f'width:{sl["size"] / 540 * 100:.4f}%;height:{sl["size"] / 720 * 100:.4f}%')
            slot_nodes.append(
                f'<span class="cc-slot cc-qr-slot brand-qr" style="{q_style}" role="img" '
                f'aria-label="扫码获取同款 AI 年报" data-en-label="Scan for yours"></span>'
            )
            export_slots.append({"kind": "qr", "x": sl["x"], "y": sl["y"], "size": sl["size"]})
            continue

        if kind == "text":
            if key in ("credit_title", "credit_sub") and not brand:
                continue
            if key == "stamp":
                zh_txt = str(sl.get("staticZh", "")).replace("{year}", year_str)
                en_txt = str(sl.get("staticEn", "")).replace("{year}", year_str)
            else:
                zh_txt, en_txt = text_map.get(key, ("", ""))
            if not zh_txt and not en_txt:
                continue
            ff = sl["ff"]
            fb_cls = " sans-fallback" if needs_sans_fallback(zh_txt) else ""
            if ff == "display" and fb_cls:
                ff = "sans"
            st = _slot_style(sl["x"], sl["y"], sl["maxW"], sl.get("align", "left"),
                             sl["fs"], sl["fw"], ff, sl["color"], sl.get("rot", 0.0))
            inner = ui(zh_txt, en_txt) if zh_txt != en_txt else esc(zh_txt)
            slot_nodes.append(f'<span class="cc-slot cc-slot-text{fb_cls}" data-key="{esc(key)}" style="{st}">{inner}</span>')
            export_slots.append({
                "kind": "text", "key": key, "x": sl["x"], "y": sl["y"], "maxW": sl["maxW"],
                "align": sl.get("align", "left"), "fs": sl["fs"], "fw": sl["fw"], "ff": ff,
                "color": sl["color"], "rot": sl.get("rot", 0.0), "zh": zh_txt, "en": en_txt,
            })
            continue

        if kind == "pair":
            az, bz, ae, be = pair_map.get(key, ("", "", "", ""))
            if not az and not bz:
                continue
            sep = sl.get("sep", "")
            a_st, b_st = sl["a"], sl["b"]
            fb_a = " sans-fallback" if needs_sans_fallback(az) else ""
            ff_a = "sans" if (a_st["ff"] == "display" and fb_a) else a_st["ff"]
            ff_b = "sans" if (b_st["ff"] == "display" and needs_sans_fallback(bz)) else b_st["ff"]
            box_st = _slot_style(sl["x"], sl["y"], sl["maxW"], sl.get("align", "left"),
                                 a_st["fs"], a_st["fw"], ff_a, a_st["color"], a_st.get("rot", 0.0))
            gap_px = float(sl.get("gap", 8))
            a_lh = "0.90" if ff_a == "tall" else ("0.96" if ff_a in ("poster", "editorial") else "1.14")
            b_lh = "0.90" if ff_b == "tall" else ("0.96" if ff_b in ("poster", "editorial") else "1.14")
            a_css = f'--fs:{a_st["fs"]:.2f};line-height:{a_lh};font-weight:{int(a_st["fw"])};font-family:{_slot_font_var(ff_a)};color:{a_st["color"]}'
            b_css = f'--fs:{b_st["fs"]:.2f};line-height:{b_lh};font-weight:{int(b_st["fw"])};font-family:{_slot_font_var(ff_b)};color:{b_st["color"]}'
            a_html = ui(az, ae) if az != ae else esc(az)
            b_str_zh = f"{sep}{bz}" if (sep and bz) else bz
            b_str_en = f"{sep}{be}" if (sep and be) else be
            b_html = (f'<span class="cc-pair-b" style="{b_css}">{ui(b_str_zh, b_str_en) if b_str_zh != b_str_en else esc(b_str_zh)}</span>'
                      if (b_str_zh or b_str_en) else "")
            slot_nodes.append(
                f'<span class="cc-slot cc-slot-pair" data-key="{esc(key)}" style="{box_st};--gap:{gap_px:.2f}">'
                f'<span class="cc-pair-a{fb_a}" style="{a_css}">{a_html}</span>{b_html}</span>'
            )
            export_slots.append({
                "kind": "pair", "key": key, "x": sl["x"], "y": sl["y"], "maxW": sl["maxW"],
                "align": sl.get("align", "left"), "gap": sl.get("gap", 8),
                "a": {"fs": a_st["fs"], "fw": a_st["fw"], "ff": ff_a, "color": a_st["color"], "zh": az, "en": ae},
                "b": {"fs": b_st["fs"], "fw": b_st["fw"], "ff": ff_b, "color": b_st["color"], "zh": b_str_zh, "en": b_str_en},
            })
            continue

        if kind == "brand_row":
            if key == "agent_row":
                b_key, zh_txt, en_txt = agent_brand_key, agent_val, agent_val
            elif key == "model_row":
                b_key, zh_txt, en_txt = model_brand_key, model_val, model_val
            elif key == "agent_label_row":
                b_key, zh_txt, en_txt = agent_brand_key, "年度 Agent", "TOP AGENT"
            elif key == "model_label_row":
                b_key, zh_txt, en_txt = model_brand_key, "年度模型", "TOP MODEL"
            else:
                b_key, zh_txt, en_txt = "", "", ""
            if not zh_txt:
                continue
            ff = "sans" if (sl["ff"] == "display" and needs_sans_fallback(zh_txt)) else sl["ff"]
            box_st = _slot_style(sl["x"], sl["y"], sl["maxW"], sl.get("align", "left"),
                                 sl["fs"], sl["fw"], ff, sl["color"], 0.0)
            l_cqw = sl["logoSize"] / 540 * 100
            gap_cqw = sl.get("gap", 8) / 540 * 100
            l_color = sl.get("logoColor", sl["color"])
            l_html = (f'<span class="cc-bicon" style="width:{l_cqw:.3f}cqw;height:{l_cqw:.3f}cqw;color:{l_color}">'
                      f'{logo(b_key)}</span>') if b_key else ""
            inner = ui(zh_txt, en_txt) if zh_txt != en_txt else esc(zh_txt)
            slot_nodes.append(
                f'<span class="cc-slot cc-slot-brand" data-key="{esc(key)}" style="{box_st};gap:{gap_cqw:.3f}cqw">'
                f'{l_html}<span class="cc-btext">{inner}</span></span>'
            )
            export_slots.append({
                "kind": "brand_row", "key": key, "x": sl["x"], "y": sl["y"], "maxW": sl["maxW"],
                "align": sl.get("align", "left"), "logoSize": sl["logoSize"], "gap": sl.get("gap", 8),
                "brand": b_key, "logoColor": l_color,
                "fs": sl["fs"], "fw": sl["fw"], "ff": ff, "color": sl["color"], "zh": zh_txt, "en": en_txt,
            })

    card_idx = next((i for i, c in enumerate(CARD_CATALOG, 1) if c["id"] == card["id"]), 1)
    card_total = len(CARD_CATALOG)
    prob_txt = _fmt_card_prob(card["prob"])
    back_meta = f'NO. {card_idx:02d} / {card_total:02d} · {card["rarity"]} · {prob_txt}'
    back_title_zh = str(card["name_zh"])
    back_title_en = str(card["name_en"])
    back_sig_zh = f'{year_str} · {user_handle}' + (f' · {brand["studio_zh"]}' if brand else "")
    back_sig_en = f'{year_str} · {user_handle}' + (f' · {str(brand["studio_en"]).upper()}' if brand else "")

    export_payload = {
        "id": card["id"],
        "rarity": card["rarity"],
        "prob": prob_txt,
        "name_zh": card["name_zh"],
        "name_en": card["name_en"],
        "user": user_handle,
        "year": year_str,
        "dark": bool(card.get("dark")),
        "slots": export_slots,
        "back": {
            "meta": back_meta,
            "title_zh": back_title_zh,
            "title_en": back_title_en,
            "sig_zh": back_sig_zh,
            "sig_en": back_sig_en,
            "accent": card["accent"],
        },
    }
    safe_spec_json = json.dumps(export_payload, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    ban_meta_html = (
        f'<p class="cc-ban-note rise">{logo("claude")}<span>{ui(ban_note_zh, ban_note_en)}</span></p>'
        if ban_note_zh else ""
    )

    extras = []
    share_url_attr = ""
    if brand:
        extras.append(
            f'<button type="button" class="share-extra" data-open-studio>'
            f'✦ {ui(brand["studio_zh"] + " · 领同款", "By " + brand["studio_en"] + " · Get Skill")}</button>'
        )
        repo_url_raw = str(brand.get("repo_url") or "").strip()
        if repo_url_raw:
            repo_url_esc = esc(repo_url_raw)
            extras.append(
                f'<button type="button" class="share-extra is-star" data-open-url="{repo_url_esc}" '
                f'data-copy="{repo_url_esc}" data-opened-zh="已打开 GitHub ✓" data-opened-en="Opened GitHub ✓" '
                f'data-copied-zh="已复制仓库链接 ✓" data-copied-en="Copied Repo ✓">'
                f'⭐ {ui("点个 Star", "Star Repo")}</button>'
            )
        share_url_val = repo_url_raw or str(brand.get("url") or "").strip()
        if share_url_val:
            share_url_attr = f'data-share-url="{esc(share_url_val)}" '
    if include_game:
        extras.append(
            f'<button type="button" class="share-extra is-game" data-open-swat>'
            f'🎮 {ui("彩蛋 · 拍飞 403", "Bonus · Swat 403s")}</button>'
        )
    extras_html = f'<div class="share-extras rise">{"".join(extras)}</div>' if extras else ""

    return (
        '<div class="cc-stage">'
        f'<div class="collector-card card-plate-mode" role="button" tabindex="0" aria-pressed="false" '
        f'aria-label="点击翻看卡背" data-en-label="Click to flip to card back" '
        f'title="点击翻转卡片" data-en-title="Click to flip card" '
        f'data-card-id="{esc(card["id"])}" '
        f'data-rarity="{esc(card["rarity"])}" data-prob="{esc(prob_txt)}" '
        f'data-dark="{"true" if card.get("dark") else "false"}" '
        f'data-user="{esc(user_handle)}" data-edition-zh="{esc(card["name_zh"])}" '
        f'data-edition-en="{esc(card["name_en"])}" {share_url_attr}data-flipped="false" '
        f'style="--card-accent:{esc(card["accent"])}">'
        '<svg class="cc-ratio" viewBox="0 0 540 720" aria-hidden="true"></svg>'
        '<div class="cc-flipper">'
        '<div class="cc-face cc-front">'
        '<div class="cc-canvas">'
        '<div class="cc-plate" aria-hidden="true"></div>'
        + "".join(slot_nodes)
        + '</div>'
        + '</div>'
        + '<div class="cc-face cc-back" aria-hidden="true">'
        + '<div class="cc-canvas cc-back-canvas">'
        + '<div class="cc-back-plate" aria-hidden="true"></div>'
        + '<div class="cc-back-plaque">'
        + f'<span class="cc-back-meta">{esc(back_meta)}</span>'
        + f'<strong class="cc-back-title">{ui(back_title_zh, back_title_en)}</strong>'
        + f'<span class="cc-back-sig">{ui(back_sig_zh, back_sig_en) if back_sig_zh != back_sig_en else esc(back_sig_zh)}</span>'
        + '</div>'
        + '</div>'
        + '</div>'
        + '</div>'
        + '</div>'
        + '</div>'
        + ban_meta_html
        + '<div class="card-actions rise">'
        + f'<button type="button" class="card-action is-primary" data-card-download data-done-zh="已保存高清图 ✓" data-done-en="Saved PNG ✓">{icon("Download")} <span data-dl-label>{ui("下载卡片", "Download")}</span></button>'
        + f'<button type="button" class="card-action" data-card-share data-done-zh="已复制图片 ✓" data-done-en="Copied PNG ✓" data-saved-zh="已保存并复制文案 ✓" data-saved-en="Saved & copied ✓">{icon("Share")} {ui("分享", "Share")}</button>'
        + f'<button type="button" class="card-action" data-card-flip aria-pressed="false" title="翻看 3D 卡背" data-en-title="Flip to 3D card back">{icon("RefreshCcw")} <span data-flip-label>{ui("卡背", "Back")}</span></button>'
        + f'<button type="button" class="repack-btn" title="重播开包动画" data-en-title="Replay pack">{icon("RotateCcw")} {ui("重播", "Replay")}</button>'
        + '</div>'
        + extras_html
        + f'<script type="application/json" class="cc-export-spec">{safe_spec_json}</script>'
    )


def swat_modal(include_game: bool = True) -> str:
    """On-demand closing bonus arcade modal: ChatGPT-mesh flyswatter vs flying Claude icons."""
    if not include_game:
        return ""
    swatter_svg = (
        '<svg class="swat-paddle-svg" viewBox="0 0 120 176" fill="none" aria-hidden="true">'
        '<defs><linearGradient id="swatHandle" x1="60" y1="106" x2="60" y2="174" gradientUnits="userSpaceOnUse">'
        '<stop stop-color="#304878"/><stop offset="1" stop-color="#132245"/></linearGradient></defs>'
        '<rect x="52" y="102" width="16" height="68" rx="8" fill="url(#swatHandle)" stroke="#92c2ff" stroke-opacity=".55" stroke-width="2"/>'
        '<circle cx="60" cy="158" r="3.4" fill="#081228" stroke="#92c2ff" stroke-opacity=".45"/>'
        '<rect x="14" y="8" width="92" height="98" rx="36" fill="rgba(16,38,84,.82)" stroke="#8ef2d8" stroke-width="4.5"/>'
        '<rect x="20" y="14" width="80" height="86" rx="30" stroke="#ffffff" stroke-opacity=".22" stroke-width="1.2" stroke-dasharray="4 4"/>'
        '<use href="#brand-openai" x="26" y="23" width="68" height="68" style="color:#b8fff0"/>'
        '</svg>'
    )
    return (
        '<dialog id="swat-modal" data-playing="false" aria-label="彩蛋解压局 · 拍飞 403" data-en-label="Bonus Arcade · Swat 403s">'
        '<div class="swat-sheet">'
        '<header class="swat-head">'
        f'<div><p class="swat-kicker">{ui("彩蛋解压小游戏 · 20 秒限时", "BONUS ARCADE · 20S SPRINT")}</p>'
        f'<h2 class="sans-fallback">{ui("ChatGPT 苍蝇拍 · 拍飞 403", "Swat the Flying 403s")}</h2></div>'
        '<button type="button" class="swat-close" aria-label="关闭" data-en-label="Close">×</button>'
        '</header>'
        '<div class="swat-hud">'
        f'<span><small>{ui("命中", "HITS")}</small><b data-swat-score>0</b></span>'
        f'<span><small>{ui("连击", "COMBO")}</small><b data-swat-combo>×0</b></span>'
        f'<span><small>{ui("倒计时", "TIME")}</small><b data-swat-time>20.0s</b></span>'
        '<button type="button" class="swat-mute" data-swat-mute aria-pressed="false" '
        'title="开关音效" data-en-title="Toggle sound">🔊</button>'
        '</div>'
        '<div class="swat-arena" data-swat-arena>'
        '<div class="swat-court" aria-hidden="true"></div>'
        '<div class="swat-layer" data-swat-layer></div>'
        '<div class="swat-fx" data-swat-fx aria-hidden="true"></div>'
        f'<div class="swat-paddle" data-swat-paddle aria-hidden="true">{swatter_svg}</div>'
        '<div class="swat-cover" data-swat-cover>'
        f'<div class="swat-preview" aria-hidden="true">{logo("openai")}<span class="swat-vs">×</span>{logo("claude")}</div>'
        f'<p class="swat-tip" data-swat-msg>{ui("用 ChatGPT 网格苍蝇拍，拍飞乱窜的 Claude 图标！金色 Opus +3 分。", "Wield the ChatGPT-mesh flyswatter to swat darting Claude icons! Gold Opus = +3 pts.")}</p>'
        f'<p class="swat-result" data-swat-result hidden></p>'
        f'<button type="button" class="swat-start" data-swat-start>{ui("开始 20 秒解压局", "Start 20s Round")}</button>'
        '</div>'
        '</div>'
        '</div>'
        '</dialog>'
    )


def embedded_art(markup: str = "", brand_qr_path: Optional[pathlib.Path] = None) -> str:
    """Read from the installed skill, never from a generated report's directory."""
    paths = {
        ".sky::before": "art/hero_horizon.jpg",
        ".clock .paper::before": "art/midnight_sky.jpg",
        ".champion .emblem::before,.record": "art/vinyl_orb.jpg",
        ".landscape": "almanac.webp",
        ".side-a .print": "dawn.webp",
        ".dust,.numbers::before,.month::before,.reader-page::before,.clock::before,.words::before,.families::before,.spend::before,.orchestration::before,.before-active::before": "stars.webp",
    }
    if 'id="share-card"' in markup:
        paths[".share-card::before"] = "art/card_pack_bg.jpg"
        paths[".pack-sealed::before"] = "art/card_pack_sealed.webp"
        paths[".cc-back-plate"] = "cards/card_back.webp"
        m_card = re.search(r'data-card-id="([^"]+)"', markup)
        if m_card:
            cid = m_card.group(1)
            for item in CARD_CATALOG:
                if item["id"] == cid:
                    paths[".cc-plate"] = item["plate"]
                    break
    for key, name in NEWS_PHOTOS.items():
        if f'data-photo="{key}"' in markup:
            paths[f'.news-hero[data-photo="{key}"]::before'] = name
    rules = []
    for selector, name in paths.items():
        try:
            content = (ASSETS / name).read_bytes()
        except OSError:
            continue
        mime = "jpeg" if name.endswith(".jpg") else "webp"
        source = base64.b64encode(content).decode("ascii")
        rules.append(f'{selector}{{background-image:url("data:image/{mime};base64,{source}")}}')
    if 'class="brand-qr' in markup:
        qr_file = brand_qr_path if (brand_qr_path and brand_qr_path.is_file()) else (ASSETS / DEFAULT_BRAND["qr_asset"])
        try:
            qr_bytes = qr_file.read_bytes()
            ext = qr_file.suffix.lower()
            qr_mime = {".svg": "svg+xml", ".png": "png", ".webp": "webp", ".jpg": "jpeg", ".jpeg": "jpeg"}.get(ext, "png")
            qr_b64 = base64.b64encode(qr_bytes).decode("ascii")
            rules.append(f'.brand-qr{{background-image:url("data:image/{qr_mime};base64,{qr_b64}")}}')
        except OSError:
            pass
    return "\n".join(rules)


def embedded_cinema_loops(include_video: bool = True, markup: Optional[str] = None) -> str:
    """Embed one copy of each movie, shared by all of its playback surfaces."""
    if not include_video:
        return ""
    payload: Dict[str, str] = {}
    for key in CINEMA_LOOPS:
        if markup is not None and f'data-loop="{key}"' not in markup:
            continue
        path = ASSETS / "cinema3d" / f"{key}_loop.mp4"
        try:
            data = path.read_bytes()
        except OSError:
            continue
        payload[key] = base64.b64encode(data).decode("ascii")
    if markup is None or f'data-pack-video="{PACK_VIDEO}"' in markup:
        pack_path = ASSETS / "cinema3d" / f"{PACK_VIDEO}.mp4"
        try:
            payload[PACK_VIDEO] = base64.b64encode(pack_path.read_bytes()).decode("ascii")
        except OSError:
            pass
    if not payload:
        return ""
    return '<script id="cinema-3d" type="application/json">' + json.dumps(payload, separators=(",", ":")) + "</script>"


def embedded_font() -> str:
    """Embed curated SIL OFL 1.1 offline WOFF2 typography bundle (zero external requests)."""
    fonts = ASSETS / "fonts"
    bundle = (
        ("wrapped-display.woff2",   "Wrapped Display",   "400"),
        ("wrapped-tall.woff2",      "Wrapped Tall",      "100 900"),
        ("wrapped-poster.woff2",    "Wrapped Poster",    "100 900"),
        ("wrapped-editorial.woff2", "Wrapped Editorial", "100 900"),
        ("wrapped-aero.woff2",      "Wrapped Aero",      "100 900"),
        ("wrapped-mono.woff2",      "Wrapped Mono",      "100 900"),
        ("wrapped-song.woff2",      "Wrapped Song",      "100 900"),
        ("wrapped-brush.woff2",     "Wrapped Brush",     "100 900"),
    )
    rules: List[str] = []
    for filename, family, weight in bundle:
        fpath = fonts / filename
        if not fpath.is_file():
            continue
        try:
            source = base64.b64encode(fpath.read_bytes()).decode("ascii")
        except OSError:
            continue
        rules.append(
            f'@font-face{{font-family:"{family}";font-style:normal;font-weight:{weight};'
            f'font-display:swap;src:url("data:font/woff2;base64,{source}") format("woff2")}}'
        )
    if not rules:
        return ""
    try:
        fonts_notice = (fonts / "FONTS-NOTICE.txt").read_text(encoding="utf-8").replace("*/", "* /").strip()
    except OSError:
        fonts_notice = "AI Wrapped Curated Multi-Font Bundle (SIL OFL 1.1)"
    try:
        license_text = (fonts / "OFL.txt").read_text(encoding="utf-8").replace("*/", "* /")
    except OSError:
        license_text = "SIL Open Font License 1.1"
    return (
        f'/* {fonts_notice}\n\n{license_text}*/\n'
        + "\n".join(rules)
    )


def embedded_credits(markup: str) -> str:
    """Keep attribution in the file without creating external links or requests."""
    parts: List[str] = []
    fonts_notice_path = ASSETS / "fonts/FONTS-NOTICE.txt"
    try:
        if fonts_notice_path.is_file():
            parts.append(fonts_notice_path.read_text(encoding="utf-8").strip())
    except OSError:
        pass
    if 'data-photo="' in markup:
        try:
            parts.append((ASSETS / "news/NOTICE.txt").read_text(encoding="utf-8").strip())
        except OSError:
            pass
    if 'data-card-id="10-blue-whale-girl"' in markup:
        try:
            parts.append((ASSETS / "art/whale-NOTICE.txt").read_text(encoding="utf-8").strip())
        except OSError:
            pass
    if 'data-card-id="09-naiwa-wanderer"' in markup:
        parts.append(
            "09-naiwa-wanderer.webp: Nailong-Studio/NaiWa-Wallpaper (MIT License, Copyright (c) 2026 Morningstar202604), "
            "after Caspar David Friedrich (1818, Public Domain)."
        )
    if 'data-card-id="12-starship-f16"' in markup:
        parts.append(
            "12-starship-f16.webp: Official SpaceX Starship Mechazilla tower catch press photograph "
            "(https://www.spacex.com / content.spacex.com). Cropped, color-graded, and composited for "
            "the Starship F16 collector card. All SpaceX trademarks and photography belong to "
            "Space Exploration Technologies Corp. No endorsement is implied."
        )
    if not parts:
        return ""
    joined = "\n\n".join(parts)
    return f'<pre id="asset-credits" hidden>{html.escape(joined, quote=False)}</pre>'


def transition_for(key: str, include_mascot: bool = True) -> str:
    """v8 Restrained transition grammar: clean curtain push + zoom focus for climax slides."""
    if key in {"numbers", "orchestration", "share-card"}:
        return "warp-zoom"
    return "push-left"


def render_html(metrics: Dict[str, Any], editorial: Dict[str, Any], include_video: bool = True,
                include_mascot: bool = True, lang: str = "zh",
                brand_mode: str = "yushu", brand_qr: Optional[str] = None,
                card_choice: str = "auto", card_seed: Optional[str] = None,
                include_game: bool = True) -> str:
    year, username = esc(metrics["year"]), esc(metrics["user_name"])
    brand = dict(DEFAULT_BRAND) if brand_mode != "off" else None
    qr_path = pathlib.Path(brand_qr).expanduser() if brand_qr else None
    drawn_card = draw_collector_card(metrics, card_choice=card_choice, seed=card_seed, include_mascot=include_mascot)
    has_loops = include_video and any((ASSETS / "cinema3d" / f"{k}_loop.mp4").exists() for k in CINEMA_LOOPS)
    active_months = [m["month"] for m in metrics["months"] if m["active"]]
    first_active = min(active_months, default=None)
    pages = []
    features = {}

    def page(key: str, label: str, content: str, month: int = 0, reader: bool = False) -> None:
        pages.append((key, label, content, month, reader))

    page("opening", "第一次相遇", opening_card(metrics, editorial))
    page("numbers", "年度总览", numbers_card(metrics))
    page("apps", "搭档与模型", apps_card(metrics, editorial, has_loops))

    fam_html = families_card(metrics)
    if fam_html:
        page("families", "模型阵营变迁", fam_html)
    spend_html = spend_card(metrics)
    if spend_html:
        page("spend", "年度账单", spend_html)
    orch_html = orchestration_card(metrics)
    if orch_html:
        page("orchestration", "多 AI 并行协作", orch_html)

    page("clock", "深夜亮灯时刻", clock_card(metrics, editorial))
    page("heatmap", "全年星光声纹", heatmap_card(metrics))
    page("words", "年度口头禅", words_card(metrics, editorial))
    page("mixtape", "深聊收藏", mixtape_card(metrics))

    # v8 Compressed Monthly Arc: collapse empty 2026 months into ONE fast-forward slide,
    # and render each active month as 1 unified dual-track slide (inline news anchor + on-demand full dispatch).
    quiet_news_months = [
        m["month"] for m in metrics["months"]
        if not m["active"] and bool(month_news(metrics, m["month"], editorial["months"][m["key"]]))
    ]
    all_before_active = bool(first_active and quiet_news_months and all(m < first_active for m in quiet_news_months))
    if quiet_news_months:
        bf_label_zh = "在你开聊前" if all_before_active else ("年度 AI 速览" if first_active is None else "暂离月份速览")
        page("before-active", bf_label_zh, before_active_card(metrics, editorial, quiet_news_months, first_active))

    for m in metrics["months"]:
        if not m["active"]:
            continue
        month, key = m["month"], m["key"]
        entry = editorial["months"][key]
        issue = month_news(metrics, month, entry)
        page(f"month-{key}", f"{month} 月", month_card(m, entry, metrics), month, False)
        if issue:
            features[f"month-{key}"] = issue_card(month, metrics["year"], issue)

    page("share-card", "年度珍藏卡", share_card(metrics, editorial, brand=brand, edition=drawn_card, include_game=include_game))

    en_titles = {
        "opening": "First meeting", "numbers": "Numbers & words", "apps": "Tools & models",
        "families": "Model shift", "spend": "Annual bill",
        "orchestration": "Parallel AI", "clock": "After dark", "heatmap": "Activity pulse",
        "words": "Favorite phrase", "mixtape": "Longest chats",
        "before-active": "Before you started" if all_before_active else ("AI year in brief" if first_active is None else "While you were offline"),
        "share-card": "Collector card",
    }
    sections, editions = [], []
    for num, (key, label, content, month, reader) in enumerate(pages, 1):
        classes = "month" if month else key
        has_dispatch = key in features
        style = (
            f' data-pack="opened" style="--pack-accent:{esc(drawn_card["accent"])}"' if key == "share-card" else ""
        )
        if month:
            top, bottom, accent = MONTH_THEMES[month-1]
            style = f' style="--night:{top};--base:{bottom};--accent:{accent}" data-layout="{month_layout(month, reader=False)}"'
            if has_dispatch:
                style += ' data-has-dispatch="true"'
        art = paper_bg = paper_overlay = ""
        if key == "share-card":
            art = '<div class="ssr-rays" aria-hidden="true"></div>'
            paper_overlay = pack_overlay(has_loops)
        elif key == "clock" and has_loops:
            paper_bg = cinema_video("night_moon_sky")

        if key == "share-card":
            p_str = _fmt_card_prob(drawn_card["prob"])
            signature = ui(f'{drawn_card["rarity"]} {p_str} · {drawn_card["name_zh"]}',
                           f'{drawn_card["rarity"]} {p_str} · {drawn_card["name_en"]}')
        elif key == "before-active":
            signature = ui("2026 科技快进", "2026 Fast-Forward")
        else:
            signature = f'@{username}'

        if has_dispatch:
            back = ui("← 返回个人月卡", "← Back to my month")
            dispatch_sig = ui("科技月报", "AI Dispatch")
            editions.append(f"""
<template id="edition-{key}" data-layout="{month_layout(month, reader=True)}">
  <div class="content">{features[key]}</div>
  <footer><button type="button" class="issue-toggle">{back}</button>
    <b>{dispatch_sig}</b><span>{num:02d} / {len(pages):02d}</span></footer>
</template>""")

        en_label = MONTH_NAMES_EN[month-1].title() if month else en_titles.get(key, key)
        sections.append(f"""
    <section id="{esc(key)}" class="slide {classes}" data-transition="{transition_for(key, include_mascot)}" aria-label="{esc(label)}" data-en-label="{esc(en_label)}"{style}>
      {art}
      <div class="paper">
        {paper_bg}
        <article>
          <div class="content">{content}</div>
          <footer class="rise"><b>{signature}</b><span>{num:02d} / {len(pages):02d}</span></footer>
        </article>
        {paper_overlay}
      </div>
    </section>""")
    jumps = "".join(
        f'<button class="active-month" data-to="month-{esc(m["key"])}" aria-label="{int(m["month"])} 月" '
        f'data-en-label="{MONTH_NAMES_EN[int(m["month"])-1].title()}">{esc(m["key"])}</button>'
        for m in metrics["months"] if m["active"]
    )
    body, supplements = "".join(sections), "".join(editions)
    sub_html = counted_pair(editorial["hero_subtitle"], editorial["hero_subtitle_en"]) if editorial.get("hero_subtitle") else ""
    theater = intro(year, username, has_loops, first_active, brand=brand, subtitle_html=sub_html)
    modal = studio_modal(brand)
    game_dlg = swat_modal(include_game)
    all_markup = theater + body + supplements + modal + game_dlg
    cinema_json = embedded_cinema_loops(has_loops, all_markup)
    return f"""<!doctype html>
<html lang="zh-CN" data-language="zh">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#0a1024">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; font-src data:; media-src blob:; base-uri 'none'; form-action 'none'">
<title data-en="{year} AI Wrapped · @{username}">{year + " 年度" if year != "ALL-TIME" else "历年"} AI 报告 · @{username}</title>
<style>
{embedded_font()}
{(ASSETS/"report.css").read_text(encoding="utf-8")}
{embedded_art(all_markup, qr_path)}
</style>
</head>
<body data-default-lang="{'en' if lang == 'en' else 'zh'}">
{(ASSETS/"lucide.svg").read_text(encoding="utf-8")}
{brand_symbols(all_markup)}
{theater}
{modal}
{game_dlg}
<nav aria-label="阅读模式" data-en-label="Reading mode">
  <div class="toolbar">
    <div class="modes">
      <button id="story" aria-pressed="false">{icon("Play")}{ui("卡片故事", "Story")}</button>
      <button id="scroll" aria-pressed="true">{icon("Menu")}{ui("全景", "Overview")}</button>
    </div>
    {language_switch()}
    <button id="replay">{icon("RotateCcw")}{ui("重播", "Replay")}</button>
  </div>
  {f'<div class="jumps">{jumps}</div>' if jumps else ''}
  <div class="progress" aria-hidden="true"><i></i></div>
</nav>
<main data-year="{year}">
{body}
</main>
{supplements}
<canvas id="webgl-stage" aria-hidden="true"></canvas>
<div class="pager">
  <button id="previous" title="上一张" data-en-title="Previous" aria-label="上一张" data-en-label="Previous">{icon("ChevronLeft")}</button>
  <span class="location" role="status" aria-live="polite"></span>
  <span class="swipe-cue" aria-hidden="true">{ui("向上 / 向左滑动切换", "Swipe up or left to turn the page")}</span>
  <button id="next" title="下一张" data-en-title="Next" aria-label="下一张" data-en-label="Next">{icon("ChevronRight")}</button>
</div>
{cinema_json}
{embedded_credits(all_markup)}
<script>
{(ASSETS/"report.js").read_text(encoding="utf-8")}
</script>
</body>
</html>
"""


def _md_esc(val: Any) -> str:
    """Escape raw HTML tags, pipes, and backticks in user-derived Markdown text."""
    s = _strip_ctrl(val)
    s = s.replace("<", "&lt;").replace(">", "&gt;")
    s = s.replace("|", "\\|").replace("`", "\\`")
    return " ".join(s.splitlines()).strip()


def _fmt_md_pct(share: float) -> str:
    if share <= 0:
        return "0%"
    if share < 0.005:
        return "<1%"
    return f"{round(share * 100)}%"


def render_markdown(metrics: Dict[str, Any], editorial: Dict[str, Any], brand_mode: str = "yushu") -> str:
    t = metrics["totals"]
    peak_m = metrics["peak_month"]["month"]
    peak_m_cn = MONTH_NAMES_CN[peak_m - 1] if 1 <= peak_m <= 12 else "—"
    m_ed = editorial.get("months") or {}
    opening = metrics.get("opening_chat") or {}
    hidden = metrics.get("hidden_companion") or {}

    u_chars, a_chars, tot_chars = char_split(t)
    if u_chars and a_chars:
        if a_chars >= u_chars:
            r_val = a_chars / u_chars
            ratio_str = f" · {r_val:,.0f}× 回应" if r_val >= 100 else f" · {r_val:.1f}× 回应"
        else:
            inv = u_chars / a_chars
            ratio_str = f" · 你输出 {inv:,.0f}×" if inv >= 100 else f" · 你输出 {inv:.1f}×"
    else:
        ratio_str = ""
    streak = metrics["streak"]
    streak_cell = (f"**{streak['days']} 天**（{_md_esc(streak['start'])} → {_md_esc(streak['end'])}）"
                   if streak["days"] else "**0 天**")
    peak_cell = (f"**{peak_m_cn}**（{metrics['peak_month']['messages']:,} 条消息）"
                 if 1 <= peak_m <= 12 and metrics["peak_month"]["messages"] else "暂无记录")
    bday = metrics["busiest_day"]
    bday_cell = (f"**{_md_esc(bday['date'])}**（{bday['messages']:,} 条消息）"
                 if bday.get("date") else "暂无记录")
    lines = [
        f"# {metrics['year'] if metrics.get('target_year_int') else '历年'} AI 报告 · @{_md_esc(metrics['user_name'])}",
        "",
        f"> {_md_esc(editorial.get('hero_subtitle', ''))}",
        "",
        "## 年度总览",
        "",
        "| 指标 | 数据 |",
        "| :--- | :--- |",
        f"| 对话总数 | **{t['sessions']:,}** 段 |",
        f"| 消息总数 | **{t['total_messages']:,}** 条（提问 {t['user_messages']:,} 次） |",
        f"| 累计字数 | **{fmt_chars_cn(tot_chars)}**（你输出 {fmt_chars_cn(u_chars)} · AI 回复 {fmt_chars_cn(a_chars)}{ratio_str}） |",
        f"| 活跃天数 / 月份 | **{t['active_days']} 天** / **{t['active_months']} 个月** |",
        f"| 最长连续打卡 | {streak_cell} |",
        f"| 全年峰值月份 | {peak_cell} |",
        f"| 年度爆肝日 | {bday_cell} |",
    ]
    delegated_s = int(t.get("delegated_sessions") or 0)
    excluded_c = int(t.get("excluded_input_chars") or 0)
    if delegated_s or excluded_c:
        extra_parts = []
        if excluded_c:
            extra_parts.append(f"已剔除 {fmt_chars_cn(excluded_c)} 技能/代理注入")
        if delegated_s:
            extra_parts.append(f"另含 {delegated_s:,} 场后台 AI 委派协作")
        lines.append(f"| 口径净化 | {' · '.join(extra_parts)} |")
    lines.append("")
    if opening.get("date"):
        lines.append(f"- **年度开场第一问**：`{_md_esc(opening['date'])} {_md_esc(opening.get('time', ''))}` [{_md_esc(opening.get('app', ''))}] 「{_md_esc(excerpt(opening.get('snippet', ''), 120))}」")
    if hidden.get("name"):
        lines.append(f"- **隐藏常客**：`{_md_esc(hidden['name'])}`（从未单月第一，却跨越 {hidden['months']} 个月 / {hidden['days']} 天）")
    reunion = metrics.get("reunion")
    if reunion:
        lines.append(f"- **久别重逢**　{_md_esc(reunion['name'])} 间隔 {reunion['gap_days']} 天，于 {_md_esc(reunion['return_date'])} 回归。")
    lines.extend(["", "## AI 搭档榜", ""])
    for i, a in enumerate(metrics["top_apps"][:5], 1):
        lines.append(f"{i}. **{_md_esc(a['label'])}** — {a['messages']:,} 条消息 ({round(a['share']*100, 1)}%) · {a['sessions']} 段对话")
    if metrics["top_models"]:
        lines.extend(["", "**模型榜**　" + " · ".join(f"`{_md_esc(m['model'])}` ({round(m['share']*100)}%)" for m in metrics["top_models"][:5])])
    if metrics.get("claude_bans") is not None:
        lines.extend(["", ban_radar(metrics, markdown=True)])
    if metrics["top_keywords"]:
        lines.extend(["", "**年度常用词**　" + " · ".join(f"「{_md_esc(c['word'])}」×{c['count']}" for c in metrics["top_keywords"][:6])])
    if metrics["top_catchphrases"]:
        lines.extend(["", "**年度口头禅**: " + " · ".join(f"「{_md_esc(c['phrase'])}」×{c['count']}" for c in metrics["top_catchphrases"][:6])])

    bt = metrics.get("behavior_title") or {}
    sp = metrics.get("spend") or {}
    ln = metrics.get("model_launches") or []
    orch = metrics.get("orchestration") or {}
    if any((bt.get("zh"), sp.get("total_usd"), ln, orch)):
        lines.extend(["", "## Agent 编排与深度画像", ""])
        if bt.get("zh"):
            lines.append(f"- **年度行为职衔**：**{_md_esc(bt['zh'])}**（{_md_esc(bt.get('reason_zh', ''))}）")
        if sp.get("total_usd"):
            sp_txt = f"约 **${round(sp['total_usd']):,}**（公开 API 牌价折算，非实际订阅花费）"
            if sp.get("contrast"):
                c = sp["contrast"]
                sp_txt += f"；反差：提问最多 {_md_esc(c['prompt_label'])}，账单占比最高 {_md_esc(c['spend_label'])}（{round(c['spend_share']*100)}%）"
            lines.append(f"- **等效 API 算力账单**：{sp_txt}")
        if ln:
            lines.append(f"- **抢鲜试新最快**：`{_md_esc(ln[0]['model'])}` 发布后 **{ln[0]['wait_hours']:.1f} 小时**上手")
        if orch.get("super_workday"):
            sw = orch["super_workday"]
            lines.append(f"- **超 24 小时工作日**：`{_md_esc(sw['date'])}` 并行累计 **{sw['agent_hours']} 小时**（相当于 {sw['laps']} 天）")
        if orch.get("peak_concurrent"):
            pk = orch["peak_concurrent"]
            lines.append(f"- **并发峰值**：最多 **{pk['count']} 个 Agent** 同时运行（`{_md_esc(pk['date'])} {_md_esc(pk['time'])}`）")
        if orch.get("away_work"):
            aw = orch["away_work"]
            lines.append(f"- **离线挂机打工**：你离开 {aw['away_hours']} 小时，Agent 替你干了 **{aw['agent_hours']} 小时**")
        if orch.get("handoffs"):
            hf = orch["handoffs"][0]
            lines.append(f"- **跨模型打工 Top 1**：`{_md_esc(hf['to'])}` 替 `{_md_esc(hf['from'])}` 完成 **{hf['tasks']:,}** 项任务")

    lines.extend(["", "---", "", "## 12 个月逐月年终总结", ""])
    for m in metrics["months"]:
        mk = m["key"]
        ed = m_ed.get(mk) or {}
        issue = month_news(metrics, m["month"], ed)
        bulletin = []
        if issue.get("beats"):
            bulletin.extend(f'- **{_md_esc(beat["date"])}**　{_md_esc(beat["zh"]["title"])}。{_md_esc(beat["zh"]["lead"])}'
                            for beat in issue["beats"])
        elif issue:
            story = issue["zh"]
            bulletin.append(f'- **{mk} 月科技新闻**　{_md_esc(issue["date"])}　{_md_esc(story["brief"])}')
            if story.get("dispatch"):
                bulletin.append(f'  - {_md_esc(story["dispatch"])}')
        if isinstance(issue.get("flight"), dict) and issue["flight"].get("zh", {}).get("text"):
            fl_zh = issue["flight"]["zh"]
            bulletin.append(f'- **{_md_esc(fl_zh.get("badge", "星舰动态"))}**　{_md_esc(fl_zh["text"])}')
        if isinstance(issue.get("echo"), dict) and issue["echo"].get("zh", {}).get("text"):
            ec_zh = issue["echo"]["zh"]
            bulletin.append(f'- **{_md_esc(ec_zh.get("badge", "前情回响"))}**　{_md_esc(ec_zh["text"])}')
        if not m["active"]:
            lines.append(f"### {mk} 月 · 离线充电 · 留白之月")
            lines.extend(bulletin)
            lines.append("- 状态：未检测到本地聊天记录（可导入 ChatGPT / Claude / DeepSeek 导出包补全）")
            lines.append("")
            continue
        top_a = ", ".join(f"{_md_esc(a['label'])} {_fmt_md_pct(a['share'])}" for a in m["top_apps"][:3])
        topics = " / ".join(_md_esc(x) for x in (ed.get("topics") or [x["name"] for x in m["top_projects"][:3]] or ["日常探索"]))
        lines.append(f"### {mk} 月 · {_md_esc(ed.get('headline', ''))}")
        lines.append(f"- **战绩**：{m['sessions']} 段对话 · {m['total_messages']:,} 条消息 · {m['active_days']} 活跃天 · {fmt_chars_cn(char_split(m)[2])}")
        lines.append(f"- **主力 AI**：{top_a} | **关注焦点**：{topics}")
        lines.append(f"- **本月高光**：{_md_esc(ed.get('highlight', ''))}")
        lines.append(f"- **月度手记**：{_md_esc(ed.get('summary', ''))}")
        lines.extend(bulletin)
        lines.append("")

    footer_heading = f"## 致 {metrics['year']} 年的自己" if metrics.get("target_year_int") else "## 致历年的自己"
    lines.extend(["---", "", footer_heading, "", _md_esc(editorial.get("year_end_letter", "")), ""])
    if brand_mode != "off":
        lines.extend([
            "---",
            "",
            f"> 由开源项目 [AI Wrapped]({DEFAULT_BRAND['repo_url']})（{DEFAULT_BRAND['studio_zh']}）本地离线生成 · 觉得好用欢迎点颗 ⭐ Star 收藏不迷路。",
            "",
        ])
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    parser = argparse.ArgumentParser(description="Render AI Wrapped v8.7.0 standalone HTML & Markdown")
    parser.add_argument("--metrics", required=True, help="Path to raw-metrics.json")
    parser.add_argument("--editorial", default=None, help="Optional path to editorial.json crafted by the Agent")
    parser.add_argument("--out", default=None, help="Output directory (defaults to metrics parent dir)")
    parser.add_argument("--no-video", action="store_true", help="Omit all movies and retain high-resolution stills")
    parser.add_argument("--no-mascot", action="store_true", help="Exclude the fan-art Blue Whale Girl edition (10-blue-whale-girl) from automatic blind-box draws")
    parser.add_argument("--no-game", action="store_true", help="Omit the on-demand closing bonus arcade mini-game modal")
    parser.add_argument("--lang", choices=("zh", "en"), default="zh", help="Initial webpage language")
    parser.add_argument("--brand", choices=("yushu", "off"), default="yushu", help="Studio attribution preset (default: yushu; use off for white-label)")
    parser.add_argument("--brand-qr", default=None, help="Optional local QR image (PNG/JPG/WebP/SVG) overriding the default studio QR")
    parser.add_argument("--card", default="auto", help="Collector card edition: 'auto' (weighted blind-box draw) or specific card ID/keyword")
    parser.add_argument("--card-seed", default=None, help="Optional deterministic seed for blind-box card draw")
    args = parser.parse_args(argv)

    m_path = pathlib.Path(args.metrics).expanduser()
    if not m_path.is_file():
        print(json.dumps({"status": "error", "error": f"Metrics file not found: {m_path}"}, ensure_ascii=False))
        return 1
    try:
        metrics = json.loads(_read_text_auto(m_path))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "error", "error": f"Failed to read metrics JSON ({m_path}): {exc}"}, ensure_ascii=False))
        return 1

    if args.brand_qr:
        qr_check = pathlib.Path(args.brand_qr).expanduser()
        if not qr_check.is_file():
            print(json.dumps({"status": "error", "error": f"Custom --brand-qr file not found: {qr_check}"}, ensure_ascii=False))
            return 1

    default_ed = build_default_editorial(metrics)
    custom_ed = None
    if args.editorial:
        ep = pathlib.Path(args.editorial).expanduser()
        if not ep.is_file():
            print(json.dumps({"status": "error", "error": f"Editorial file not found: {ep}"}, ensure_ascii=False))
            return 1
        try:
            custom_ed = json.loads(_read_text_auto(ep))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            print(json.dumps({"status": "error", "error": f"Failed to parse editorial JSON ({ep}): {exc}"}, ensure_ascii=False))
            return 1
        if not isinstance(custom_ed, dict):
            print(json.dumps({"status": "error", "error": f"Editorial JSON must be an object, got {type(custom_ed).__name__}"}, ensure_ascii=False))
            return 1

    diag: Dict[str, Any] = {}
    editorial = merge_editorial(default_ed, custom_ed, diagnostics=diag)

    out_dir = pathlib.Path(args.out).expanduser() if args.out else m_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    html_path = out_dir / "index.html"
    md_path = out_dir / "wrapped-summary.md"

    try:
        drawn_card = draw_collector_card(metrics, card_choice=args.card, seed=args.card_seed, include_mascot=not args.no_mascot)
    except ValueError as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, ensure_ascii=False))
        return 1

    try:
        _atomic_write_text(html_path, render_html(metrics, editorial, include_video=not args.no_video,
                                                  include_mascot=not args.no_mascot, lang=args.lang,
                                                  brand_mode=args.brand, brand_qr=args.brand_qr,
                                                  card_choice=drawn_card["id"], include_game=not args.no_game))
        _atomic_write_text(md_path, render_markdown(metrics, editorial, brand_mode=args.brand))
    except OSError as exc:
        print(json.dumps({"status": "error", "error": f"Failed to write output files: {exc}"}, ensure_ascii=False))
        return 1

    explicit_card = bool((args.card or "auto").strip()) and (args.card or "auto").strip().lower() != "auto"
    payload: Dict[str, Any] = {
        "status": "ok",
        "version": "8.7.0",
        "html_path": str(html_path.resolve()),
        "markdown_path": str(md_path.resolve()),
        "year": metrics["year"],
        "video_loops": not args.no_video,
        "brand": args.brand,
        "bonus_game": not args.no_game,
    }
    if explicit_card:
        payload["drawn_card"] = {
            "id": drawn_card["id"],
            "name_zh": drawn_card["name_zh"],
            "rarity": drawn_card["rarity"],
            "prob": _fmt_card_prob(drawn_card["prob"]),
        }
    else:
        payload["blind_box"] = "sealed"
    if args.editorial:
        payload["editorial_applied_months"] = diag.get("applied_months", [])
        if diag.get("warnings"):
            payload["editorial_warnings"] = diag["warnings"]
    payload["agent_delivery_rule"] = (
        "Do NOT run export_cards.py unless the user explicitly requested PNG files. "
        "Open index.html in the default browser and keep your reply to 3-5 spoiler-free lines: "
        "share only the index.html link and non-spoiler scope (year, detected AI count, real warnings), "
        "plus a sharing/privacy reminder and an optional GitHub Star link (never auto-star). "
        "Do NOT spoil top AI/model, totals, peak month/day, API bill, parallel agents, "
        "behavior title, catchphrase, keywords, or blind-box card; do NOT embed card images; "
        "do NOT list editorial.json, raw-metrics.json, or internal files."
    )
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

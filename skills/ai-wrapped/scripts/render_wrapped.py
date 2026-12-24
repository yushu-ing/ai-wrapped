#!/usr/bin/env python3
"""Render AI Wrapped v5.0 as a standalone, offline story and Markdown archive."""

from __future__ import annotations

import argparse
import base64
import calendar
import collections
import datetime as dt
import html
import json
import math
import pathlib
import random
import re
from typing import Any, Dict, List, Optional, Sequence

from collect_chats import redact_text

ASSETS = pathlib.Path(__file__).resolve().parent.parent / "assets"

# Public editorial copy, separate from the chat metrics and author overrides.
ISSUES = json.loads((ASSETS / "chronicle-2026.json").read_text(encoding="utf-8"))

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
CINEMA_LOOPS = ("hero_horizon", "crystal_vinyl", "night_moon_sky", "prism_aurora", "starship_catch")
NEWS_PHOTOS = {f"{m:02d}": f"news/news_{m:02d}.jpg" for m in range(1, 7)}
POSTER_LAYOUTS = ("hero-stat", "orbital-ring", "cinematic-bleed",
                  "asymmetric-poster", "wave-sprint", "gala-climax")
READER_LAYOUTS = ("breaking-dispatch", "feature-hero", "dual-logo-clash",
                  "timeline-update", "clean-minimal-reader", "spotlight")


def month_layout(month: int, reader: bool = False) -> str:
    layouts = READER_LAYOUTS if reader else POSTER_LAYOUTS
    return layouts[(month - 1) % len(layouts)]


def esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def excerpt(val: str, limit: int = 72) -> str:
    """Prefer an intact spoken phrase to a dangling URL or credential assignment."""
    text = " ".join(redact_text(val).split())
    head = re.split(r"(?i)(?:https?://|(?:openai_)?api(?:[_-]?key)?\s*[:：=]|\[REDACTED_)", text, 1)[0]
    if head != text:
        head = re.split(r"[:：]\s*(?:1\.|1、)", head, 1)[0].rstrip(" ：:，,。")
        return (head[:limit].rstrip() + "…") if head else "（隐私内容已省略）"
    return head[:limit].rstrip() + "…" if len(head) > limit else head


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
        return f"{n / 10_000:.0f}万字"
    if n >= 10_000:
        return f"{n / 10_000:.1f}万字"
    return f"{n:,}字"


def build_default_editorial(metrics: Dict[str, Any]) -> Dict[str, Any]:
    t = metrics["totals"]
    top_app = metrics["top_apps"][0]["label"] if metrics["top_apps"] else "AI"
    peak_m = metrics["peak_month"]["month"]
    peak_m_cn = MONTH_NAMES_CN[peak_m - 1] if 1 <= peak_m <= 12 else "这一年"
    p = metrics["personality"]

    months_ed: Dict[str, Dict[str, Any]] = {}
    for m in metrics["months"]:
        mk = m["key"]
        idx = m["month"] - 1
        if not m["active"]:
            months_ed[mk] = {
                "headline": "离线充电 · 留白之月",
                "vibe": "OFFLINE",
                "topics": ["本月无本地记录"],
                "highlight": "本月未检测到本地 AI 聊天日志。如果你曾主要在 ChatGPT / Claude / DeepSeek 网页端对话，可通过 --import 导入导出包点亮这个月。",
                "summary": f"{MONTH_NAMES_CN[idx]}没有留下本地对话痕迹，也许是在离线生活，也许灵感都留在了网页端。",
            }
            continue

        top_a = m["top_apps"][0]["label"] if m["top_apps"] else "AI"
        projs = [x["name"] for x in m["top_projects"][:3]]
        kws = [x["word"] for x in m["top_keywords"][:4]]
        topics = projs if projs else (kws[:3] if kws else ["多主题探索"])

        if m["month"] == peak_m and t["active_months"] >= 2:
            headline = f"{topics[0]}，聊得最多的一个月"
            vibe = "GRAND FINALE"
        elif m["late_night_count"] >= max(8, int(m["user_messages"] * 0.25)):
            headline = f"夜里还和 {top_a} 说了很多话"
            vibe = "NIGHT OWL"
        elif len(m["top_apps"]) >= 2 and m["top_apps"][1]["share"] >= 0.2:
            headline = f"{m['top_apps'][0]['label']} × {m['top_apps'][1]['label']}"
            vibe = "MULTI-AI"
        else:
            headline = f"这个月，你常提到「{topics[0]}」"
            vibe = "IN THE ZONE"

        ls = m.get("longest_session") or {}
        if ls.get("turns", 0) >= 4 and ls.get("title"):
            highlight = f"{ls['date']} 在 {ls['app']} 连续深聊 {ls['turns']} 轮：《{ls['title'][:50]}》"
        elif m["peak_day"]["date"]:
            highlight = f"{m['peak_day']['date']} 是最忙的一天，你和 AI 互发了 {m['peak_day']['messages']} 条消息。"
        else:
            highlight = f"本月共开启 {m['sessions']} 段对话，留下 {fmt_chars_cn(m['total_chars'])} 的思维轨迹。"

        summary = (
            f"{MONTH_NAMES_CN[idx]}你活跃了 {m['active_days']} 天，主力搭档是 {top_a}。"
            f"核心精力集中在「{' / '.join(topics[:2])}」"
            + (f"，凌晨时段也留下了 {m['late_night_count']} 次深夜追问。" if m["late_night_count"] >= 3 else "。")
        )
        months_ed[mk] = {
            "headline": headline,
            "vibe": vibe,
            "topics": topics[:3],
            "highlight": highlight,
            "summary": summary,
        }

    late_quote = ""
    if metrics["clock"]["late_night_moments"]:
        lm = metrics["clock"]["late_night_moments"][0]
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
    return {
        "hero_subtitle": subtitle,
        "apps_commentary": f"和 {top_app} 聊过的那些问题，占了这份记录的 {metrics['top_apps'][0]['share']:.0%}。" if metrics["top_apps"] else "",
        "clock_commentary": late_quote,
        "catchphrase_commentary": "有些话，读到第二遍，就听得出你的语气。",
        "personality_verdict": p["tagline"],
        "year_end_letter": letter,
        "months": months_ed,
    }


def merge_editorial(default_ed: Dict[str, Any], custom_ed: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not custom_ed:
        return default_ed
    merged = dict(default_ed)
    for k, v in custom_ed.items():
        if k == "months" and isinstance(v, dict):
            m_out = dict(default_ed["months"])
            for mk, mv in v.items():
                norm_mk = f"{int(mk):02d}" if str(mk).isdigit() else str(mk)
                if norm_mk in m_out and isinstance(mv, dict):
                    base_m = dict(m_out[norm_mk])
                    base_m.update({kk: vv for kk, vv in mv.items() if vv is not None and vv != ""})
                    m_out[norm_mk] = base_m
            merged["months"] = m_out
        elif v is not None and v != "":
            merged[k] = v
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
    """Mark numbers in authored display copy without treating model names as statistics."""
    pieces = re.split(r"(?<![A-Za-z0-9.])(?<![A-Za-z]-)(\d+(?:,\d{3})*(?:\.\d+)?[万亿%]?)(?![A-Za-z0-9])", text)
    return "".join(count(part) if i % 2 else esc(part) for i, part in enumerate(pieces))


def bilingual(zh: str, en: str) -> str:
    return f'<span lang="zh-CN" data-edition="zh">{esc(zh)}</span><span lang="en" data-edition="en">{esc(en)}</span>'


def language_switch() -> str:
    return ('<div class="language" role="group" aria-label="语言 / Language">'
            '<button type="button" data-lang="zh" lang="zh-CN" aria-pressed="true" aria-label="中文">中</button>'
            '<span aria-hidden="true">/</span>'
            '<button type="button" data-lang="en" lang="en" aria-pressed="false" aria-label="English">EN</button></div>')


def month_news(metrics: Dict[str, Any], month: int, entry: Dict[str, Any]) -> Dict[str, Any]:
    """Issue text is editorial material, never inferred from the reader's activity."""
    item = entry.get("chronicle")
    if item is False:
        return {}
    issue = {}
    if metrics.get("target_year_int") == 2026:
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
    r"(GPT-(?:4o|Ada|\d+(?:\.\d+)?(?: (?:Astra|Terra|Sol)|-Codex)?)|(?:DeepSeek-)?V4-(?:Pro|Flash)|"
    r"Gemini [34](?:\.\d)?(?: (?:Argon|Neon|Flash|Pro))?|Claude (?:Opus |Sonnet |Haiku )?\d+(?:\.\d+)?|"
    r"Lean 4|Kimi K2\.6|Grok 4\.5|GPT Image 2|Antigravity 2\.0)"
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


def press_brief(issue: Dict[str, Any]) -> str:
    editions = []
    for language, tag in (("zh", "zh-CN"), ("en", "en")):
        article = issue[language]
        brief = press_copy(article["brief"], article)
        if article.get("dispatch"):
            brief += f'<span class="dispatch">{press_copy(article["dispatch"], article)}</span>'
        editions.append(f'<span data-edition="{language}" lang="{tag}">{brief}</span>')
    return "".join(editions)


def jump_active(month: Optional[int], extra: str = "") -> str:
    if not month:
        return ""
    label = f"直达 {month} 月发力期"
    content = bilingual(label, f"Jump to {MONTH_NAMES_EN[month-1].title()}") if extra == "jump-issue" else label
    return (f'<button type="button" class="jump-active {extra}" data-to="month-{month:02d}">'
            f'{content}<span aria-hidden="true"> →</span></button>')


def issue_card(month: int, year: str, issue: Dict[str, Any]) -> str:
    """A single-column, offline article. The address is decorative plain text."""
    slug = "/" + esc(issue["slug"]) if issue.get("slug") else ""
    header = (f'<header class="reader-bar"><i class="traffic" aria-hidden="true"></i>'
              f'<span class="reader-address">ai-dispatch.local/{esc(year)}/{month:02d}{slug}</span>'
              f'{language_switch()}</header>')
    brands = [logo(brand) for brand in dict.fromkeys(issue["brands"]) if brand]
    logos = "".join(brands)
    if "paragraphs" not in issue["zh"]:
        return (header + f'<div class="custom-issue">{logos}{press_date(issue)}'
                f'<h2>{press_brief(issue)}</h2></div>')
    art = ""
    layout = month_layout(month, reader=True)
    if layout == "feature-hero" and brands:
        art = f'<span class="reader-hero" aria-hidden="true">{brands[0]}</span>'
        logos = "".join(brands[1:])
    elif layout == "dual-logo-clash" and len(brands) >= 2:
        art = f'<span class="reader-duo" aria-hidden="true">{brands[0]} × {brands[1]}</span>'
        logos = "".join(brands[2:])
    category = bilingual(issue["zh"]["desk"], issue["en"]["desk"])
    if logos:
        logos = f'<span class="press-brands">{logos}</span>'
    meta = (f'<div class="reader-meta">{logos}'
            f'{category}{press_date(issue)}</div>')
    # Both translations share one inline image rule. Only the original 2026
    # features have artwork, never a reader's own headline or a different year.
    photo = ""
    key = f"{month:02d}"
    if str(year) == "2026" and key in NEWS_PHOTOS and (ASSETS / NEWS_PHOTOS[key]).is_file():
        photo = f'<div class="news-hero" data-photo="{key}" aria-hidden="true"></div>'
    if layout in ("breaking-dispatch", "timeline-update", "spotlight"):
        art += photo
        photo = ""
    bodies = []
    for language, tag in (("zh", "zh-CN"), ("en", "en")):
        article = issue[language]
        paragraphs = "".join(f'<p>{press_copy(text, article)}</p>' for text in article["paragraphs"])
        bodies.append(f'<div class="reader-copy" data-edition="{language}" lang="{tag}">'
                      f'<div class="reader-title"><h2>{esc(article["title"])}</h2>'
                      f'<h3>{press_names(article["deck"])}</h3>{art}</div>{photo}{paragraphs}</div>')
    return header + f'<div class="reader-body">{meta}{"".join(bodies)}</div>'


def news_strip(month: int, issue: Dict[str, Any]) -> str:
    if not issue:
        return ""
    brand = issue["brands"][0]
    full = "paragraphs" in issue["zh"]
    descriptor = "ai-dispatch.local" if full else bilingual(f"{month:02d} 月快讯", f"{MONTH_NAMES_SHORT[month-1]} BRIEF")
    title = f'{logo(brand) if brand else ""}<b>{descriptor}</b>'
    if full:
        title = (f'<button type="button" class="issue-toggle" aria-label="阅读 {month} 月全文 / Read full article">'
                 f'{title}<span aria-hidden="true">↗</span></button>')
    return (f'<aside class="news-strip rise"><div class="strip-mast">{title}'
            f'{press_date(issue)}{language_switch()}</div><p>{press_brief(issue)}</p></aside>')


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


def render_heatmap_svg(metrics: Dict[str, Any]) -> str:
    year = calendar_year(metrics)
    daily = calendar_counts(metrics)
    mx = max(daily.values(), default=1) or 1
    start, end = dt.date(year, 1, 1), dt.date(year, 12, 31)
    length = (end - start).days + 1
    # Anchor each month name at its own midpoint. A leap year can span 54 columns.
    weeks = math.ceil((length + start.weekday()) / 7)
    cells, labels = [], []
    for day in range(length):
        date = start + dt.timedelta(days=day)
        week, row = divmod(day + start.weekday(), 7)
        x = 16 * week + 2
        if date.day == 15:
            labels.append(f'<text x="{x+6}" y="19">{MONTH_NAMES_SHORT[date.month-1]}</text>')
        value = daily.get(date.strftime("%m-%d"), 0)
        tone = math.sqrt(value / mx)
        fill = ("#ffffff1c" if not value else "#366f83" if tone < .19 else "#4bafbb"
                if tone < .44 else "#83e5d8" if tone < .72 else "#ffe195")
        when = date.isoformat() if metrics.get("target_year_int") else date.strftime("%m-%d")
        cells.append(f'<rect x="{x}" y="{30+row*16}" width="13" height="13" rx="3" fill="{fill}" '
                     f'style="--wave:{week*16+row*29}ms">'
                     f'<title>{when} · {value:,} 条消息</title></rect>')
    return (f'<svg class="heatmap-svg" viewBox="0 0 {weeks*16+1} 145" role="img" '
            f'aria-label="{length} 天星光热力图">{"".join(labels)}{"".join(cells)}</svg>')


def render_busiest_calendar_html(bday: Dict[str, Any]) -> str:
    if not bday["date"]:
        return ""
    d = dt.date.fromisoformat(bday["date"])
    cells = [f'<span class="weekday">{w}</span>' for w in "一二三四五六日"]
    for week in calendar.Calendar().monthdayscalendar(d.year, d.month):
        for day in week:
            css = ' class="focus" aria-current="date"' if day == d.day else ""
            cells.append(f'<span{css}>{day or ""}</span>')
    return (f'<div class="calendar"><b>{d.year} 年 {d.month} 月</b>'
            f'<div class="cal-grid">{"".join(cells)}</div></div>')


def light_tracks(metrics: Dict[str, Any]) -> str:
    daily = calendar_counts(metrics)
    # Ten bands per month. The last band includes every remaining day after the 27th.
    bins = [[sum(daily.get(f"{m:02d}-{d:02d}", 0) for d in range(day, day+3 if day < 28 else 32))
             for day in range(1, 29, 3)] for m in range(1, 13)]
    mx = max(max(row) for row in bins) or 1
    peak = metrics["peak_month"]["messages"] or 1
    rows = "".join(f"<span>{d:02d}</span>" for d in range(1, 29, 3))
    tracks = [f'<div aria-hidden="true" class="dates"><b>日</b><div>{rows}</div></div>']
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
                f'<i class="light" style="--row:{j*10+5}%;--band:{j};--rgb:{hue};--r:{4+power*28:.1f}px;'
                f'--intensity:{.36+intensity*.64:.2f}" title="{i+1} 月 {day}–{last} 日 · {value:,} 条"></i>')
        css = "peak" if total == peak else "live" if total else ""
        destination = f"month-{key}"
        tracks.append(
            f'<button data-to="{destination}" class="string {css}" style="--i:{i}" '
            f'aria-label="{i+1} 月 · {total:,} 条消息" title="{i+1} 月 · {total:,} 条消息">'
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
        towers.append(
            f'<span class="tower" style="--i:{i};left:{x/420:.5%}">'
            f'<svg viewBox="{x} {y} 24 {h}"><title>{i+1} 月 · {val:,} {unit}</title>'
            f'<rect x="{x}" y="{y}" width="24" height="{h}" fill="#100d27"/>'
            f'<path d="{"".join(windows[0])}" fill="#241e42"/>'
            f'<path d="{"".join(windows[1])}" stroke="{color}" stroke-width="2" stroke-opacity=".2" fill="{color}"/>'
            f'{glints}</svg></span>')
        blocks.append(
            f'<text class="tower-number" x="{x+12}" y="{y-6}">{fmt_num(val) if val else "·"}</text>'
            f'<text x="{x+12}" y="178">{i+1:02d}</text>')
    return ('<div class="city rise"><div class="buildings">'
            '<svg viewBox="0 0 420 184" class="skyline" role="img" aria-label="逐月夜间亮灯楼群">'
            + "".join(blocks) + "</svg>" + "".join(towers) + "</div></div>")


def smooth_line(pts: Sequence[tuple]) -> str:
    # Horizontal tangents interpolate the observations without overshooting a peak.
    curve = f"M{pts[0][0]:.2f} {pts[0][1]:.2f}"
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        mid = (x0+x1)/2
        curve += f"C{mid:.2f} {y0:.2f} {mid:.2f} {y1:.2f} {x1:.2f} {y1:.2f}"
    return curve


def rhythm(hourly: Sequence[int], peak: int) -> str:
    mx = max(hourly) or 1
    pts = [(10+17.4*i, 43-37*val/mx) for i, val in enumerate(hourly)]
    curve = smooth_line(pts)
    px, py = pts[peak]
    ticks = "".join(f'<text x="{pts[i][0]:g}" y="58">{i:02d}</text>' for i in (0, 4, 8, 12, 16, 20, 23))
    dots = "".join(f'<circle class="hour" style="--i:{i}" cx="{x:g}" cy="{y:.2f}" r="{3.5 if i==peak else 1.5}" '
                   f'fill="{"#ffe7a8" if i==peak else "#cbc5f9"}"><title>{i:02d}:00 · {hourly[i]:,} 条</title></circle>'
                   for i, (x, y) in enumerate(pts))
    return (f'<svg class="rhythm" viewBox="0 0 420 62" role="img" aria-label="24 小时消息曲线">'
            '<defs><linearGradient id="ink" x2="0" y2="1"><stop stop-color="#d5b6ff" stop-opacity=".42"/>'
            '<stop offset="1" stop-color="#a394f7" stop-opacity="0"/></linearGradient></defs>'
            f'<path class="wash" d="{curve}V46H10Z" fill="url(#ink)"/>'
            f'<path class="trace" d="{curve}" pathLength="1" fill="none" stroke="#d4c2ff" stroke-width="1.55"/>'
            f'<path class="comet" d="{curve}" pathLength="1" fill="none" stroke="#fffbe0" '
            f'stroke-width="4" stroke-linecap="round" stroke-dasharray=".002 1"/>'
            f'{dots}<circle class="beacon" cx="{px:g}" cy="{py:.2f}" r="5.1" fill="none" stroke="#ffe290"/>{ticks}</svg>')


def daily_sparkline(metrics: Dict[str, Any], month: int, wide: bool = False) -> str:
    daily = calendar_counts(metrics)
    n = calendar.monthrange(calendar_year(metrics), month)[1]
    values = [daily.get(f"{month:02}-{day:02}", 0) for day in range(1, n+1)]
    peak = max(values)
    if not peak:
        return ""
    baseline, height = (96, 68) if wide else (27, 23)
    pts = [(3+410*i/(n-1), baseline-height*val/peak) for i, val in enumerate(values)]
    line = smooth_line(pts)
    day = values.index(peak)
    x, y = pts[day]
    marks = "".join(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="1.5">'
                    f'<title>{month} 月 {i+1} 日 · {values[i]:,} 条</title></circle>'
                    for i, (x, y) in enumerate(pts))
    crest = ""
    if wide:
        # Keep labels for the first and last days clear of the crop as well.
        tx = max(65, min(351, x))
        crest = (f'<circle class="beacon" cx="{x:.2f}" cy="{y:.2f}" r="5.6" fill="none" stroke="#ffe8a0"/>'
                 f'<text class="summit" x="{tx:.2f}" y="17" text-anchor="middle">{day+1} 日 · {fmt_num(peak)} 条</text>')
    return (f'<svg class="sparkline" viewBox="0 0 416 {baseline+4}" role="img" '
            f'aria-label="{month} 月每日消息量，{day+1} 日最多，共 {peak:,} 条">'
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
    (r"meta|llama", "meta"), (r"mistral|mixtral|codestral", "mistral"),
    (r"github|copilot", "github"),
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
        if key == "pi":
            body = '<text x="12" y="20" text-anchor="middle" font-family="Georgia,serif" font-size="28">π</text>'
        elif key in ("antigravity", "kimi-app"):
            data = base64.b64encode((ASSETS / "logos" / f"{key}.png").read_bytes()).decode("ascii")
            body = f'<image width="24" height="24" href="data:image/png;base64,{data}"/>'
        else:
            # These source icons all use a 24 × 24 viewBox. Retain their paths,
            # gradient references and fill rules. Let mono marks inherit ink.
            source = (ASSETS / "logos" / f"{key}.svg").read_text(encoding="utf-8")
            body = re.sub(r"<title>.*?</title>", "", source.split(">", 1)[1].rsplit("</svg>", 1)[0])
            if 'fill-rule="evenodd"' in source.partition(">")[0]:
                body = f'<g fill-rule="evenodd">{body}</g>'
        symbols.append(f'<symbol id="brand-{key}" fill="currentColor" viewBox="0 0 24 24">{body}</symbol>')
    license_text = (ASSETS / "logos/LICENSE").read_text(encoding="utf-8")
    return ('<svg width="0" height="0" style="position:absolute" aria-hidden="true">'
            + f'<!-- Lobe Icons\n{license_text}-->' + "".join(symbols) + "</svg>")


def vinyl(include_video: bool, app: Dict[str, Any]) -> str:
    vid = cinema_video("crystal_vinyl") if include_video else ""
    return f'<span class="emblem" aria-hidden="true">{vid}{logo(app["id"])}</span>'


def app_moment(app: Dict[str, Any], metrics: Dict[str, Any]) -> str:
    if not metrics.get("target_year_int"):
        return f'{app["sessions"]:,} 段对话'
    months = metrics["months"]
    seen = app.get("active_months") or [
        m["month"] for m in months if any(a["id"] == app["id"] for a in m["top_apps"])]
    if not seen:
        return f'{app["sessions"]:,} 段对话'
    if len(seen) > 2 and max(seen)-min(seen)+1 == len(seen):
        return f"连续活跃 {len(seen)} 个月"
    return f"首次相遇于 {min(seen)} 月"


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
    edition = "历年" if archive else "年度"
    return (f'<{tag} class="lockup{modifier}"><span class="year-line"><strong>{year}</strong>'
            f'<small>AI<br>WRAPPED</small></span>{edition} AI 报告</{tag}>')


def sky(include_video: bool = True) -> str:
    vid = cinema_video("hero_horizon") if include_video else ""
    return f'<div class="sky" aria-hidden="true">{vid}<div class="aurora"></div><div class="dust"></div></div>'


def intro(year: str, username: str, include_video: bool = True, first_active: Optional[int] = None) -> str:
    action = "开启历年记忆" if year == "ALL-TIME" else f"开启你的 {year} 记忆"
    disc = cinema_video("crystal_vinyl") if include_video else ""
    return f"""
<dialog id="intro-theater" aria-label="年度 AI 报告开场" autofocus>
  {sky(include_video)}
  <button id="skip" title="跳过开场">跳过 {icon("ChevronsRight")}</button>
  <div class="recording">
    <div class="record" aria-hidden="true">{disc}</div>
    <p>正在录制这一年的回声 <strong id="percent"><span>0%</span></strong></p>
    <div class="tape"><i></i></div>
  </div>
  <div class="curtain" inert>
    {title_lockup(year, "div")}
    <p class="byline">@{username}</p>
    <div class="choices">
      <button id="start">{icon("Play")} {action}</button>
      {jump_active(first_active, "jump-intro")}
      <button id="panorama">{icon("Menu")} 直接看 1–12 月</button>
    </div>
  </div>
</dialog>"""


def cover(metrics: Dict[str, Any], ed: Dict[str, Any], first_active: Optional[int] = None) -> str:
    year, username = esc(metrics["year"]), esc(metrics["user_name"])
    totals = metrics["totals"]
    return f"""
    <div class="cover-title rise">
      {title_lockup(year)}
      <div class="byline">@{username}</div>
      <p>{counted_text(ed["hero_subtitle"])}</p>
      {jump_active(first_active, "jump-cover") if first_active and first_active > 1 else ""}
    </div>
    <div class="cover-stats rise">
      <span><b>{count(totals["active_days"])}</b>天相伴</span>
      <span><b>{count(totals["sessions"])}</b>段对话</span>
      <span><b>{count(totals["ai_apps_used"])}</b>款 AI</span>
    </div>"""


def opening_card(metrics: Dict[str, Any]) -> str:
    first = metrics.get("opening_chat") or {}
    obsession = metrics.get("first_obsession") or {}
    front = '<strong>等待第一句提问</strong>'
    back = '<strong>期待下一次重逢</strong>'
    if first:
        front = (f'<time>{esc(first["date"])}　{esc(first["time"])}</time>'
                 f'<strong class="quotation">“{esc(excerpt(first["snippet"], 120))}”</strong>'
                 f'<span class="origin">{esc(first["app"])}'
                 + (f'　·　{esc(first["model"])}' if first.get("model") else "") + '</span>')
    if obsession:
        back = (f'<time>{esc(obsession["first_date"])}　{esc(obsession["first_time"])}</time>'
                f'<strong>{esc(excerpt(obsession["name"]))}</strong>'
                f'<span class="origin">{esc(obsession["app"])}　·　{count(obsession["days"])} 天'
                f'　·　{count(obsession["messages"])} 条消息</span>')
    edition = (esc(metrics["year"]) + " ") if metrics.get("target_year_int") else "记录里"
    heading = ("今年" if metrics.get("target_year_int") else "") + "第一个反复回头的偏爱"
    if obsession.get("days", 0) <= 1:
        heading = "记得那段最长的对话吗" if obsession else "下一次，会再聊起什么"
    return f"""
    <div class="flip-scene rise">
      <button type="button" class="flip-card" aria-pressed="false" aria-label="翻到另一面" title="翻到另一面">
        <span class="face side-a">
          <span class="side-tag">SIDE A</span>
          <span class="face-title">{edition}的第一句提问</span>
          {landscape(first.get("month", 1), "print")}{front}
        </span>
        <span class="face side-b" aria-hidden="true">
          <span class="side-tag">SIDE B</span>
          <span class="face-title">{heading}</span>
          {landscape(2, "print")}{back}
        </span>
      </button>
    </div>
    <button class="flip-toggle rise" title="翻到另一面">{icon("RefreshCcw")} <span>看看第一个偏爱</span></button>"""


def orbit(share: float, label: str, mark: str = "") -> str:
    """Single-turn arc. Its static dash offset is the actual final proportion."""
    value = min(1, max(0, share))
    caption = esc(f"{label} {value:.1%}")
    return (f'<span class="orbit" role="img" aria-label="{caption}" title="{caption}">'
            '<svg viewBox="0 0 100 100" aria-hidden="true" fill="none">'
            '<circle cx="50" cy="50" r="46" stroke="#ffffff23" stroke-width="3"/>'
            f'<circle class="arc" cx="50" cy="50" r="46" transform="rotate(-90 50 50)" pathLength="1" '
            f'stroke="currentColor" stroke-width="4" stroke-dasharray="1 1" stroke-dashoffset="{1-value:.5f}"/>'
            f'</svg>{mark}</span>')


def share_line(share: float) -> str:
    return (f'<span class="share-line" aria-hidden="true"><i style="width:{min(1,max(0,share)):.4%}">'
            '</i></span>')


def ban_radar(metrics: Dict[str, Any], markdown: bool = False) -> str:
    """Never publish an evidence excerpt or imply that a local check queries account status."""
    evidence = metrics.get("claude_bans")
    if evidence is None:
        return ""
    manual = evidence.get("manual_override")
    total = manual if manual is not None else evidence["detected_incidents"]
    dates = [event["date"] for event in evidence["incidents"] if re.fullmatch(r"\d{4}-\d\d-\d\d", event["date"])]
    if manual is not None:
        suffix = "手动指定总数" + (f" · 本地线索 {len(dates)} 次" if dates else "")
        text = "手动记录 Claude 封号 {} 次"
    elif total:
        suffix = "高危幸存者　" + " · ".join(d[5:].replace("-", "/") if metrics.get("target_year_int") else d
                                         for d in dates[:4]) + (" …" if len(dates) > 4 else "")
        text = "疑似被 Claude 封号 {} 次"
    else:
        text, suffix = "本地检测到 {} 次 Claude 封号", "仅据本机聊天与错误记录"
    if markdown:
        info = ("本地记录日期　" + "、".join(dates)) if dates and manual is None else suffix
        return f"**Claude 封号雷达**　{text.format(total)}（{info}）"
    return (f'<aside class="ban-radar rise" aria-label="Claude 封号雷达">{logo("claude")}'
            f'<div><strong>{text.format(count(total))}</strong><p>{esc(suffix)}</p></div></aside>')


def numbers_card(metrics: Dict[str, Any]) -> str:
    t = metrics["totals"]
    stats = [("活跃天数", "active_days", "天"), ("对话段数", "sessions", "段"),
             ("累计消息", "total_messages", "条"), ("对话总字数", "total_chars", "字")]
    peak = metrics["peak_month"]["month"]
    legend = f"圆弧显示 {peak} 月在各项中的占比" if peak else ""
    rows = []
    for label, key, unit in stats:
        fraction = metrics["months"][peak-1][key] / t[key] if peak and t[key] else 0
        mark = orbit(fraction, f"{peak} 月{label}占比") if peak else ""
        rows.append(f'<div class="stat rise">{mark}<span>{label}</span>'
                    f'<b>{count(t[key])}<small>{unit}</small></b></div>')
    text = (f'你写下了 <b>{count(t["user_chars"])}</b> 个字。每个活跃日，平均有 '
            f'<b>{count(round(t["total_messages"]/max(1,t["active_days"])))}</b> 条消息往返于屏幕两端。')
    return (headline("你和 AI 说过的话", legend) + f'<div class="figures">{"".join(rows)}</div>'
            + note("字里行间", text if t["active_days"] else "还没有可统计的对话。"))


def apps_card(metrics: Dict[str, Any], ed: Dict[str, Any], include_video: bool = True) -> str:
    apps = metrics["top_apps"][:5]
    result = headline("聊得最多的搭档")
    radar = "" if metrics["top_models"] else ban_radar(metrics)
    if not apps:
        return result + quiet_scene(7, "等待第一位搭档。") + radar
    best = apps[0]
    result += f"""
    <div class="champion rise">
      {orbit(best["share"], "消息占比", vinyl(include_video, best))}
      <div class="champion-copy">
        <div class="badge-line">No. 1　{app_moment(best, metrics)}</div>
        <strong>{esc(best["label"])}</strong>
        <div class="pair"><div><b>{count(best["messages"])}</b>条消息</div>
        <div><b>{count(best["sessions"])}</b>段对话</div></div>
      </div>
    </div>"""
    rows = []
    for rank, app in enumerate(apps[1:], 2):
        rows.append(
            f'<li class="rise"><b>{rank:02d}</b>{logo(app["id"])}'
            f'<strong>{esc(app["label"])}{share_line(app["share"])}</strong>'
            f'<span>{count(app["messages"])} <small>条</small></span></li>')
    if rows:
        result += f'<ol class="rankings">{"".join(rows)}</ol>'
    if ed.get("apps_commentary"):
        result += f'<p class="app-note rise">{counted_text(ed["apps_commentary"])}</p>'
    return result + radar


def echo_card(metrics: Dict[str, Any]) -> str:
    peak = metrics["peak_month"]
    title = (f'<em>{count(peak["month"])} 月</em>，对话最密集' if peak["month"] else "等待第一束光")
    caption = "每列一个月，光越亮，消息越多。"
    result = headline(title, caption) + light_tracks(metrics)
    if peak["month"]:
        average = round(peak["messages"]/max(1, metrics["months"][peak["month"]-1]["active_days"]))
        result += (f'<div class="peak-month rise">一共 <b>{count(peak["messages"])}</b> 条，'
                   f'每个活跃日平均 <b>{count(average)}</b> 条。</div>')
    h = metrics.get("hidden_companion")
    if h:
        result += note("隐藏常客", f'<b>{esc(h["name"])}</b> 没拿过月冠，却悄悄陪你走过了 {count(h["months"])} 个月。')
    return result


def seasons_card(metrics: Dict[str, Any], ed: Dict[str, Any]) -> str:
    panels = []
    for i, season in enumerate(metrics.get("seasons") or []):
        span = ((3,4,5), (6,7,8), (9,10,11), (12,1,2))[i]
        focus = max(span, key=lambda mo: metrics["months"][mo-1]["total_messages"])
        topics = ed["months"][f"{focus:02d}"].get("topics", [])
        label = (topics[0] if topics else season["top_project"] or season["top_app"]) if season["active"] else "暂无本地记录"
        totals = (f'{esc(season["top_app"])}　·　{count(season["messages"])} 条' if season["active"] else "")
        panels.append(f'<div class="season rise">{landscape((3,6,10,1)[i])}'
                      f'<span class="season-name">{esc(season["label_cn"][0])} <small>{esc(season["label_en"])}</small></span>'
                      f'<div><b>{esc(label)}</b><p>{totals}</p></div></div>')
    return (headline("四季光影")
            + '<div class="seasons">' + ("".join(panels) or '<p>本地暂无四季记录。</p>') + '</div>')


def clock_card(metrics: Dict[str, Any], ed: Dict[str, Any]) -> str:
    clock = metrics["clock"]
    nights = sum(m["late_night_count"] for m in metrics["months"])
    enriched = all("night_messages" in m for m in metrics["months"])
    total = sum(m.get("night_messages", 0) for m in metrics["months"]) if enriched else nights
    heading = f'夜深了，还有<br><em>{count(total)}</em> 条消息' if enriched else f'凌晨的 <em>{count(nights)}</em> 次提问'
    detail = "22:00–05:30 的对话" if enriched else "00:00–05:30 的提问"
    result = (headline(heading if total else "今夜，灯火安静", detail)
              + night_city(metrics))
    if metrics["totals"]["total_messages"]:
        result += (f'<div class="curve rise"><p>24 小时消息节奏 <b>高峰 {count(str(clock["peak_hour"]).zfill(2))}:00</b></p>'
                   + rhythm(clock["hourly"], clock["peak_hour"]) + '</div>')
    quote_time = ''
    for item in sorted(clock["late_night_moments"], key=lambda q: len(q.get("snippet", "")) > 38):
        if "00:00" <= item["time"] <= "05:30" and item.get("snippet"):
            quote_time = item["time"]
            result += (f'<div class="night-quotes rise"><b>凌晨提问 {count(nights)} 次</b>'
                       f'<blockquote><time>{esc(item["date"][5:])}　{esc(quote_time)}　·　{esc(item["app"])}</time>'
                       f'“{esc(excerpt(item["snippet"], 42))}”</blockquote></div>')
            break
    if total and ed.get("clock_commentary"):
        note_text = ed["clock_commentary"]
        # Keep the first sentence if the rest simply repeats the selected quote.
        if quote_time and quote_time in note_text:
            note_text = note_text.split("。", 1)[0] + "。"
        result += f'<p class="clock-note rise">{esc(note_text)}</p>'
    return result


def heatmap_card(metrics: Dict[str, Any]) -> str:
    d, streak = metrics["busiest_day"], metrics["streak"]
    days = 366 if calendar.isleap(calendar_year(metrics)) else 365
    result = headline("年度爆肝日历")
    if d["date"]:
        date = dt.date.fromisoformat(d["date"])
        result += (f'<div class="peak-day rise"><div><b>{date.month} 月 {date.day} 日</b>'
                   f'<strong>{count(d["messages"])}</strong> 条消息'
                   f'<p>{count(d["sessions"])} 段对话<br>最常用 {esc(d["top_app"])}</p></div>'
                   f'{render_busiest_calendar_html(d)}</div>')
    else:
        result += quiet_scene(1, "还没有点亮的日子。可以导入网页端的聊天记录补全日历。")
    map_label = f"{days} 天星光热力图" if metrics.get("target_year_int") else "历年同日合计"
    result += (f'<div class="calendar-year rise"><div><b>{map_label}</b>'
               f'<span>少 <i></i> 多</span></div>{render_heatmap_svg(metrics)}</div>')
    if streak["days"]:
        result += (f'<div class="streak rise"><div>最长连续活跃 <b>{count(streak["days"])}</b> 天</div>'
                   f'<span>{esc(streak["start"])} 至 {esc(streak["end"])}</span></div>')
    r = metrics.get("reunion")
    if r:
        result += note("久别重逢", f'隔了 <b>{count(r["gap_days"])} 天</b>，你在 <time>{esc(r["return_date"])}</time> 又打开了「{esc(r["name"])}」。')
    return result


def words_card(metrics: Dict[str, Any], ed: Dict[str, Any]) -> str:
    phrases = metrics["top_catchphrases"]
    keywords = metrics["top_keywords"]
    if not (phrases or keywords):
        return headline("你的年度口头禅") + quiet_scene(8, "还没有足够多的重复词句。")
    first = (phrases or keywords)[0]
    title = first.get("phrase") or first.get("word")
    lines = []
    for field, items, label in (("phrase", phrases[1:4], "口头禅"), ("word", keywords[:3] if phrases else keywords[1:4], "常用词")):
        if items:
            row = "".join(f'<span>{esc(item[field])} <b>{count(item["count"])}</b></span>' for item in items)
            lines.append(f'<div class="phrases" role="group" aria-label="{label}">{row}</div>')
    return (headline("这一句，很像你。") +
            f'<div class="saying rise"><strong>“{esc(title)}”</strong><p>在提问里出现了 <b>{count(first["count"])}</b> 次</p></div>'
            f'<div class="word-list rise">{"".join(lines)}</div>'
            f'<blockquote class="word-note rise">{esc(ed["catchphrase_commentary"])}</blockquote>')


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
                        f'<title>{esc(name)} · {value:,} 条</title></circle>')
        cursor += share
    mark = logo(entries[0][2]) if entries[0][2] else ""
    return ('<div class="month-ring rise"><svg viewBox="0 0 100 100" role="img" '
            'aria-label="本月各应用消息占比" fill="none" stroke-width="6">'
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
        title = f'{esc(name)} · {value:,} 条'
        bar = ""
        if separate:
            bar = f'<i class="bar" title="{title}"><i style="width:{share:.5%}"></i></i>'
        else:
            bars.append(f'<i style="{style};flex:{value}" title="{title}"></i>')
        legend.append(f'<span style="{style}">{logo(app_id) if app_id else ""}{esc(name)}{bar}<b>{count(label)}</b></span>')
    ribbon = "" if separate else '<div class="bar">' + "".join(bars) + '</div>'
    return f'<div class="mix rise">{ribbon}<div class="key">{"".join(legend)}</div></div>'


def month_card(m: Dict[str, Any], ed: Dict[str, Any], metrics: Dict[str, Any]) -> str:
    month = m["month"]
    issue = month_news(metrics, month, ed)
    if not m["active"]:
        if issue:
            return issue_card(month, metrics["year"], issue)
        return headline(f"{month} 月 · {MONTH_NAMES_EN[month-1]}") + quiet_scene(month, "本月未检测到本地记录 · 可导入网页端补全")
    if not metrics.get("target_year_int"):
        delta = "历年同月合计"
    elif m["mom_delta_pct"] is None:
        delta = "首次点亮"
    else:
        prev = metrics["months"][month-2]
        against = "环比" if prev["active"] else "较上个活跃月"
        delta = f'{against} {m["mom_delta_pct"]:+,}%'
    if month == metrics["peak_month"]["month"]:
        delta += "　·　全年峰值" if metrics.get("target_year_int") else "　·　峰值"
    stats = (("活跃天数", str(m["active_days"])), ("对话段数", fmt_num(m["sessions"])),
             ("消息总数", fmt_num(m["total_messages"])), ("对话字数", fmt_chars_cn(m["total_chars"])[:-1]))
    layout = month_layout(month)
    values = "".join(f'<div><b>{count(value)}</b><span>{key}</span></div>' for key, value in stats)
    kpis = f'<div class="kpis rise">{values}</div>'
    topics = "".join(f'<li>{esc(topic)}</li>' for topic in ed["topics"][:3])
    title = "".join(f'<span>{counted_text(line)}</span>' for line in ed["headline"].split(" · ", 1))
    wire = news_strip(month, issue)
    header = f"""<header class="month-title rise">
      <div><b>{month:02d}</b> {MONTH_NAMES_EN[month-1]} <small>{counted_text(delta)}</small></div>
      <h2>{title}</h2>
    </header>"""
    quote = f'<p class="highlight rise">{press_names(ed["highlight"])}</p>'
    journal = f'<p class="journal rise{" with-news" if wire else ""}">{press_names(ed["summary"])}</p>'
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
    return header + body + journal + wire


def starship_card() -> str:
    return (f'<header class="launch-title rise"><p>SPACEX　/　STARSHIP</p><h2>接住星舰</h2></header>'
            f'<p class="landing rise">从 {count(33)} 台发动机点火，<br>到塔架接住返回的助推器。</p>')


def mixtape_card(metrics: Dict[str, Any]) -> str:
    def session_row(i: int, s: Dict[str, Any]) -> str:
        return (f'<li class="rise"><span>{i:02d}</span><div>'
                f'<b>{esc(excerpt(s["title"], 44))}</b>'
                f'<p>{esc(s["date"])} · {esc(s["app"])}</p>'
                f'</div><strong>{count(s["turns"])} <small>轮</small></strong></li>')

    rows = "".join(session_row(i, s) for i, s in enumerate(metrics.get("mixtape_top10", [])[:5], 1))
    return headline("聊到忘了时间") + (
        f'<ol class="tracks">{rows}</ol>' if rows else quiet_scene(9, "这张清单暂时留白。"))


def personality_card(metrics: Dict[str, Any], ed: Dict[str, Any]) -> str:
    p = metrics["personality"]
    if not metrics["totals"]["user_messages"]:
        return headline("你的 AI 灵魂人格") + quiet_scene(3, "先写下几个问题，等下一次揭晓。")
    labels, rings, points, orbs = [], [], [], []
    colors = ("#6cdcff", "#ff86a1", "#ffda77", "#a5ffe0")
    # Each vertex is proportional to the same 0–100 score used in the digest.
    axes = ((0,-1), (1,0), (0,1), (-1,0))
    for j, axis in enumerate(p["axes"]):
        pct = max(0, min(100, axis["pct"]))
        dx, dy = axes[j]
        x, y = dx*pct, dy*pct
        points.append(f'{x},{y}')
        orbs.append(f'<circle class="orb" style="--i:{j}" cx="{x}" cy="{y}" r="5.6" '
                    f'fill="{colors[j]}" stroke="#fff" stroke-width="1.2"><title>'
                    f'{esc(axis["label"])} · {pct} / 100</title></circle>')
        labels.append(f'<div class="trait rise" style="--ink:{colors[j]}"><span>{esc(axis["label"])}</span>'
                      f'<small>{counted_text(axis["metric"])}</small></div>')
        rings.append(
            f'<div class="disc" style="--ink:{colors[j]};--i:{j}">'
            f'<svg viewBox="0 0 100 100" aria-hidden="true">'
            f'<defs><path id="rim{j}" d="M12,50 A38,38 0 1,1 88,50"/></defs>'
            f'<text><textPath href="#rim{j}" startOffset="50%">{esc(axis["label"])}</textPath></text></svg>'
            f'<span>{esc(axis["code"])}</span></div>')
    grid = "".join(f'<path d="M0 -{n}L{n} 0 0 {n} -{n} 0Z"/>' for n in (25,50,75,100))
    radar = ('<svg class="radar" viewBox="-114 -114 228 228" role="img" aria-label="四维人格雷达">'
             '<defs><linearGradient id="spectrum" x2="1" y2="1">'
             '<stop stop-color="#79f8df" stop-opacity=".54"/><stop offset="1" stop-color="#30a3fa" stop-opacity=".07"/>'
             '</linearGradient></defs>'
             f'<g stroke="#acffe74a" stroke-width="1.15" fill="none">{grid}<path d="M-100 0H100M0 -100V100"/></g>'
             '<g class="constellation">'
             f'<polygon points="{" ".join(points)}" fill="url(#spectrum)" stroke="#8efde9" '
             f'stroke-width="2.2" stroke-linejoin="round"/>{"".join(orbs)}</g></svg>')
    return (f'<div class="person rise"><strong>{esc(p["code"])}</strong>'
            f'<h2>{esc(p["title_cn"])}</h2><div>{esc(p["title_en"])}</div></div>'
            f'<p class="verdict rise">{esc(ed["personality_verdict"])}</p>'
            f'<div class="spider rise">{radar}<div class="traits">{"".join(labels)}</div></div>'
            f'<div class="discs rise">{"".join(rings)}</div>')


def models_card(metrics: Dict[str, Any]) -> str:
    models = metrics["top_models"][:5]
    best = models[0]
    rows = "".join(
        f'<li class="rise"><b>{rank:02d}</b>{logo(m["model"])}'
        f'<strong>{esc(m["model"])}{share_line(m["share"])}</strong>'
        f'<span>{count(m["count"])} <small>条</small></span></li>'
        for rank, m in enumerate(models[1:], 2))
    share = count(f'{best["share"]:.1%}')
    return (headline("年度 AI 模型榜") +
            f'<div class="model-hero rise">{orbit(best["share"], "模型记录占比", logo(best["model"]))}'
            f'<strong>{esc(best["model"])}</strong>'
            f'<p><b>{count(best["count"])}</b> 条，在模型记录中占 {share}</p></div>'
            f'<ol class="rankings">{rows}</ol>' + ban_radar(metrics))


def crowns_card(metrics: Dict[str, Any]) -> str:
    winners = []
    for label, values, field, value_field, unit in (
        ("年度 Agent", metrics["top_apps"], "label", "messages", "条"),
        ("年度 AI 模型", metrics["top_models"], "model", "count", "条"),
        ("年度口头禅", metrics["top_catchphrases"], "phrase", "count", "次"),
        ("年度常用词", metrics["top_keywords"], "word", "count", "次"),
    ):
        if not values:
            continue
        top = values[0]
        title = esc(top[field])
        mark = logo(top.get("id") or top[field]) if unit == "条" else '<span class="quote-mark" aria-hidden="true">“</span>'
        fraction = top.get("share", top[value_field] / max(1, sum(v[value_field] for v in values)))
        caption = {"label": "消息占比", "model": "模型记录占比"}.get(field, f"{label}榜内次数占比")
        size = ' class="long-name"' if len(top[field]) > 15 else ""
        winners.append(f'<div class="winner rise">{orbit(fraction, caption, mark)}'
                       f'<div><p>{label}</p><strong{size}>{title}</strong>{share_line(fraction)}</div>'
                       f'<b>{count(top[value_field])}<small>{unit}</small></b></div>')
    return ('<header class="rise"><svg class="crown" viewBox="0 0 88 52" aria-hidden="true">'
            '<path fill="currentColor" d="M7 12L28 26 44 4 60 26 81 12 73 40H15ZM16 44H72V48H16Z"/>'
            '<g fill="currentColor"><circle cx="5" cy="10" r="3"/><circle cx="83" cy="10" r="3"/>'
            '<circle cx="44" cy="4" r="3"/></g></svg><h2>年度之最</h2></header>'
            + "".join(winners))


def ada_stinger() -> str:
    return (f'<div class="afterglow">{logo("openai")}'
            '<p class="dateline rise">2026.12.21　·　GPT-Ada 邀请预览</p>'
            '<h2 class="rise">ChatGPT Ada<br><span>刚刚发布</span></h2>'
            '<p class="punchline rise">（这甚至可能只是 ChatGPT 2027 年最弱的模型。）</p></div>'
            '<p class="outro rise">2027，才刚刚开始。</p>')


def finale_card(metrics: Dict[str, Any], ed: Dict[str, Any]) -> str:
    t, p = metrics["totals"], metrics["personality"]
    topics = ed.get("top_topics") or [p["name"] for p in metrics["top_projects"][:3]] or [
        k["word"] for k in metrics["top_keywords"][:3]]
    favs = "　·　".join(esc(a["label"]) for a in metrics["top_apps"][:3])
    subjects = "".join(f"<span>{esc(topic)}</span>" for topic in topics[:5])
    theme_options = "".join(
        f'<button data-theme="{key}" aria-pressed="{"true" if i == 0 else "false"}">'
        f'<i></i>{label}</button>' for i, (key, label) in enumerate(
            (("blue", "星海蓝"), ("green", "森林绿"), ("red", "晚霞红"))))
    traits = f'{esc(p["code"])}　·　{esc(p["title_cn"])}' if t["user_messages"] else ""
    salute = f'写给 {esc(metrics["year"])} 年的你' if metrics.get("target_year_int") else "写给这些年的你"
    return f"""
    <div class="salute rise"><h2>{salute}</h2>
      <p>@{esc(metrics["user_name"])}</p></div>
    <blockquote class="letter rise">{esc(ed["year_end_letter"])}</blockquote>
    <div class="last-stats rise">
      <span><b>{count(t["active_days"])}</b>活跃天数</span>
      <span><b>{count(fmt_num(t["sessions"]))}</b>对话段数</span>
      <span><b>{count(fmt_num(t["total_messages"]))}</b>消息总数</span>
    </div>
    <div class="personal-index rise">
      <p><small>AI 搭档</small><b>{favs or "待相遇"}</b></p>
      <p><small>常聊主题</small><b class="poster-topics">{subjects or "待记录"}</b></p>
      <p><small>灵魂人格</small><b>{traits or "待揭晓"}</b></p>
    </div>
    <div role="group" aria-label="海报配色" class="themes rise">{theme_options}</div>"""


def embedded_art(markup: str = "") -> str:
    """Read from the installed skill, never from a generated report's directory."""
    # Large inherited custom properties are expensive to re-resolve on every child
    # when changing modes. Emit one non-inherited image rule per asset instead.
    paths = {
        ".sky::before": "art/hero_horizon.jpg",
        ".clock .paper::before": "art/midnight_sky.jpg",
        ".champion .emblem::before,.record": "art/vinyl_orb.jpg",
        ".finale::before": "art/finale_aurora.jpg",
        ".launch-film::before": "art/starship_catch.jpg",
        ".landscape": "almanac.webp",
        ".side-a .print": "dawn.webp",
        ".dust,.numbers::before,.month::before,.reader-page::before,.month-echo::before,.clock::before,.words::before,.persona::before": "stars.webp",
    }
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
    return "\n".join(rules)


def embedded_cinema_loops(include_video: bool = True) -> str:
    """Embed one copy of each movie, shared by all of its playback surfaces."""
    if not include_video:
        return ""
    payload: Dict[str, str] = {}
    for key in CINEMA_LOOPS:
        path = ASSETS / "cinema3d" / f"{key}_loop.mp4"
        try:
            data = path.read_bytes()
        except OSError:
            continue
        payload[key] = base64.b64encode(data).decode("ascii")
    if not payload:
        return ""
    return '<script id="cinema-3d" type="application/json">' + json.dumps(payload, separators=(",", ":")) + "</script>"


def embedded_font() -> str:
    """The bundled OFL subset has its own family name. Keep local fallbacks in CSS."""
    fonts = ASSETS / "fonts"
    try:
        source = base64.b64encode((fonts / "wrapped-display.woff2").read_bytes()).decode("ascii")
        license_text = (fonts / "OFL.txt").read_text(encoding="utf-8")
    except OSError:
        return ""
    return (f'/* Wrapped Display, subset of Smiley Sans Oblique 2.0.1.\n{license_text}*/\n'
            '@font-face{font-family:"Wrapped Display";font-style:normal;font-weight:400;'
            f'font-display:swap;src:url("data:font/woff2;base64,{source}") format("woff2")}}')


def transition_for(key: str, reader: bool) -> str:
    """Choreography follows the incoming artwork, even for a direct chapter jump."""
    if reader or key in {"opening", "seasons", "month-09"}:
        return "page-flip"
    if key in {"month-echo", "clock", "words", "month-08", "month-11", "mixtape", "persona"}:
        return "pixel-dissolve"
    if key in {"numbers", "starship", "ada-stinger", "crowns"}:
        return "warp-zoom"
    if key in {"apps", "finale", "month-12"}:
        return "iris"
    return "push"


def render_html(metrics: Dict[str, Any], editorial: Dict[str, Any], include_video: bool = True) -> str:
    year, username = esc(metrics["year"]), esc(metrics["user_name"])
    has_loops = include_video and any((ASSETS / "cinema3d" / f"{k}_loop.mp4").exists() for k in CINEMA_LOOPS)
    active_months = [m["month"] for m in metrics["months"] if m["active"]]
    first_active = min(active_months, default=None)
    pages = []

    def page(key: str, label: str, content: str, month: int = 0, quiet: bool = False) -> None:
        pages.append((key, label, content, month, quiet))

    page("cover", "珍藏版", cover(metrics, editorial, first_active))
    page("opening", "第一次相遇", opening_card(metrics))
    page("numbers", "年度总览", numbers_card(metrics))
    page("apps", "搭档榜", apps_card(metrics, editorial, has_loops))
    page("month-echo", "月份里的回响", echo_card(metrics))
    page("seasons", "春夏秋冬", seasons_card(metrics, editorial))
    page("clock", "深夜亮灯时刻", clock_card(metrics, editorial))
    page("heatmap", "星光日历", heatmap_card(metrics))
    page("words", "年度口头禅", words_card(metrics, editorial))
    for m in metrics["months"]:
        month, key = m["month"], m["key"]
        entry = editorial["months"][key]
        is_issue = not m["active"] and bool(month_news(metrics, month, entry))
        label = f'{month} 月科技新闻' if is_issue else f'{month} 月'
        page(f"month-{key}", label, month_card(m, entry, metrics), month, is_issue)
    # The cinema interlude shows archival launch and booster footage. It carries
    # no date or claim that the loop shows a specific flight or two-stage catch.
    page("starship", "接住星舰", starship_card())
    page("mixtape", "深聊收藏", mixtape_card(metrics))
    page("persona", "AI 灵魂人格", personality_card(metrics, editorial))
    if metrics["top_models"]:
        page("models", "年度 AI 模型榜", models_card(metrics))
    if any(metrics[k] for k in ("top_apps", "top_models", "top_keywords", "top_catchphrases")):
        page("crowns", "年度之最", crowns_card(metrics))
    page("finale", "年度分享海报", finale_card(metrics, editorial))
    if metrics.get("target_year_int") == 2026:
        page("ada-stinger", "尾声", ada_stinger())

    sections, editions = [], []
    for num, (key, label, content, month, quiet) in enumerate(pages, 1):
        classes = key if not month else ("reader-page quiet" if quiet else "month")
        style = ""
        if month:
            top, bottom, accent = MONTH_THEMES[month-1]
            style = f' style="--night:{top};--base:{bottom};--accent:{accent}"'
            if quiet or month in active_months:
                style += f' data-layout="{month_layout(month, reader=quiet)}"'
        art = paper_bg = ""
        if key == "cover":
            art = sky(has_loops)
        elif key == "starship":
            film = cinema_video("starship_catch") if has_loops else ""
            art = f'<div class="launch-film" aria-hidden="true">{film}</div>'
        elif key == "finale" and has_loops:
            art = cinema_video("prism_aurora")
        elif key == "clock" and has_loops:
            paper_bg = cinema_video("night_moon_sky")
        signature = f'@{username}' if key not in ("cover", "finale") else "AI WRAPPED"
        shortcut = ""
        if quiet:
            signature = bilingual("本月暂无本机记录", "No local chats this month")
            shortcut = jump_active(next((i for i in active_months if i > month), None), "jump-issue")
        elif month:
            # An active month opens its full edition in place. Keep it inert
            # until requested, outside the slide list and the page count.
            issue = month_news(metrics, month, editorial["months"][f"{month:02d}"])
            if "paragraphs" in issue.get("zh", {}):
                back = bilingual("← 返回本月", "← Back to my month")
                editions.append(f"""
<template id="edition-{key}" data-layout="{month_layout(month, reader=True)}">
  <div class="content">{issue_card(month, metrics["year"], issue)}</div>
  <footer><button type="button" class="issue-toggle">{back}</button>
    <b>AI WRAPPED</b><span>{num:02d} / {len(pages):02d}</span></footer>
</template>""")
        elif key == "starship":
            signature = "FILM　/　SPACEX"
        sections.append(f"""
    <section id="{key}" class="slide {classes}" data-transition="{transition_for(key, quiet)}" aria-label="{label}"{style}>
      {art}
      <div class="paper">
        {paper_bg}
        <article>
          <div class="content">{content}</div>
          <footer class="rise"><b>{signature}</b>{shortcut}<span>{num:02d} / {len(pages):02d}</span></footer>
        </article>
      </div>
    </section>""")
    jumps = "".join(f'<button class="{"active-month" if m["active"] else "quiet-month"}" data-to="month-{m["key"]}" aria-label="{m["month"]} 月">{m["key"]}</button>'
                    for m in metrics["months"])
    body, supplements = "".join(sections), "".join(editions)
    cinema_json = embedded_cinema_loops(has_loops)
    return f"""<!doctype html>
<html lang="zh-CN" data-language="zh">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#0a1024">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; font-src data:; media-src blob:; base-uri 'none'; form-action 'none'">
<title>{year} 年度 AI 报告 · @{username}</title>
<style>
{embedded_font()}
{(ASSETS/"report.css").read_text(encoding="utf-8")}
{embedded_art(body + supplements)}
</style>
</head>
<body>
{(ASSETS/"lucide.svg").read_text(encoding="utf-8")}
{brand_symbols(body + supplements)}
{intro(year, username, has_loops, first_active)}
<nav aria-label="阅读模式">
  <div class="toolbar">
    <div class="modes">
      <button id="story" aria-pressed="false">{icon("Play")}卡片故事</button>
      <button id="scroll" aria-pressed="true">{icon("Menu")}逐月全景</button>
    </div>
    <button id="replay">{icon("RotateCcw")}重看开场</button>
  </div>
  <div class="jumps">{jumps}</div>
  <div class="progress" aria-hidden="true"><i></i></div>
</nav>
<main>
{body}
</main>
{supplements}
<canvas id="webgl-stage" aria-hidden="true"></canvas>
<canvas id="transition-stage" aria-hidden="true"></canvas>
<div class="pager">
  <button id="previous" title="上一张" aria-label="上一张">{icon("ChevronLeft")}</button>
  <span class="location" role="status" aria-live="polite"></span>
  <span class="swipe-cue" aria-hidden="true">向上 / 向左滑动切换</span>
  <button id="next" title="下一张" aria-label="下一张">{icon("ChevronRight")}</button>
</div>
{cinema_json}
<script>
{(ASSETS/"report.js").read_text(encoding="utf-8")}
</script>
</body>
</html>
"""


def render_markdown(metrics: Dict[str, Any], editorial: Dict[str, Any]) -> str:
    t = metrics["totals"]
    p = metrics["personality"]
    peak_m = metrics["peak_month"]["month"]
    peak_m_cn = MONTH_NAMES_CN[peak_m - 1] if 1 <= peak_m <= 12 else "—"
    m_ed = editorial.get("months") or {}
    opening = metrics.get("opening_chat") or {}
    hidden = metrics.get("hidden_companion") or {}

    lines = [
        f"# {metrics['year']} AI WRAPPED · @{metrics['user_name']} 年度总结",
        "",
        f"> {editorial.get('hero_subtitle', '')}",
        "",
        "## 年度总览",
        "",
        "| 指标 | 数据 |",
        "| :--- | :--- |",
        f"| 对话总数 | **{t['sessions']:,}** 段 |",
        f"| 消息总数 | **{t['total_messages']:,}** 条（提问 {t['user_messages']:,} 次） |",
        f"| 累计字数 | **{fmt_chars_cn(t['total_chars'])}**（本人敲下 {fmt_chars_cn(t['user_chars'])}） |",
        f"| 活跃天数 / 月份 | **{t['active_days']} 天** / **{t['active_months']} 个月** |",
        f"| 最长连续打卡 | **{metrics['streak']['days']} 天**（{metrics['streak']['start']} → {metrics['streak']['end']}） |",
        f"| 全年峰值月份 | **{peak_m_cn}**（{metrics['peak_month']['messages']:,} 条消息） |",
        f"| 年度爆肝日 | **{metrics['busiest_day']['date']}**（{metrics['busiest_day']['messages']:,} 条消息） |",
        (f"| 年度 AI 人格 | **`{p['code']}` · {p['title_cn']}** ({p['title_en']}) |"
         if t["user_messages"] else "| 年度 AI 人格 | 暂无提问记录 |"),
        "",
    ]
    if opening.get("date"):
        lines.append(f"- **Side A · 年度开场第一问**：`{opening['date']} {opening.get('time', '')}` [{opening.get('app', '')}] 「{excerpt(opening.get('snippet', ''), 120)}」")
    if hidden.get("name"):
        lines.append(f"- **Side B · 隐藏常客**：`{hidden['name']}`（从未单月第一，却跨越 {hidden['months']} 个月 / {hidden['days']} 天）")
    lines.extend(["", "## Top AI 搭档阵营", ""])
    for i, a in enumerate(metrics["top_apps"][:5], 1):
        lines.append(f"{i}. **{a['label']}** — {a['messages']:,} 条消息 ({round(a['share']*100, 1)}%) · {a['sessions']} 段对话")
    if metrics["top_models"]:
        lines.extend(["", "**Top 模型**: " + " · ".join(f"`{m['model']}` ({round(m['share']*100)}%)" for m in metrics["top_models"][:5])])
    if metrics.get("claude_bans") is not None:
        lines.extend(["", ban_radar(metrics, markdown=True)])
    if metrics["top_keywords"]:
        lines.extend(["", "**年度常用词**　" + " · ".join(f"「{c['word']}」×{c['count']}" for c in metrics["top_keywords"][:6])])
    if metrics["top_catchphrases"]:
        lines.extend(["", "**年度口头禅**: " + " · ".join(f"「{c['phrase']}」×{c['count']}" for c in metrics["top_catchphrases"][:6])])

    lines.extend(["", "---", "", "## 12 个月逐月年终总结", ""])
    for m in metrics["months"]:
        mk = m["key"]
        idx = m["month"] - 1
        ed = m_ed.get(mk) or {}
        issue = month_news(metrics, m["month"], ed)
        bulletin = []
        if issue:
            story = issue["zh"]
            bulletin.append(f'- **{mk} 月科技新闻**　{issue["date"]}　{story["brief"]}')
            if story.get("dispatch"):
                bulletin.append(f'  - {story["dispatch"]}')
        if not m["active"]:
            lines.append(f"### {mk}月 · {MONTH_NAMES_EN[idx]} — {ed.get('headline', '离线充电')}")
            lines.extend(bulletin)
            lines.append("- 状态：未检测到本地聊天记录（可导入 ChatGPT / Claude / DeepSeek 导出包补全）")
            lines.append("")
            continue
        top_a = ", ".join(f"{a['label']} {round(a['share']*100)}%" for a in m["top_apps"][:3])
        topics = " / ".join(ed.get("topics") or [x["name"] for x in m["top_projects"][:3]] or ["日常探索"])
        lines.append(f"### {mk}月 · {MONTH_NAMES_EN[idx]} — {ed.get('headline', '')} `{ed.get('vibe', '')}`")
        lines.append(f"- **战绩**：{m['sessions']} 段对话 · {m['total_messages']:,} 条消息 · {m['active_days']} 活跃天 · {fmt_chars_cn(m['total_chars'])}")
        lines.append(f"- **主力 AI**：{top_a} | **关注焦点**：{topics}")
        lines.append(f"- **本月高光**：{ed.get('highlight', '')}")
        lines.append(f"- **月度手记**：{ed.get('summary', '')}")
        lines.extend(bulletin)
        lines.append("")

    lines.extend(["---", "", f"## 致 {metrics['year']} 年的自己", "", editorial.get("year_end_letter", ""), ""])
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Render AI Wrapped v5.0 standalone HTML & Markdown")
    parser.add_argument("--metrics", required=True, help="Path to raw-metrics.json")
    parser.add_argument("--editorial", default=None, help="Optional path to editorial.json crafted by the Agent")
    parser.add_argument("--out", default=None, help="Output directory (defaults to metrics parent dir)")
    parser.add_argument("--no-video", action="store_true", help="Omit all movies and retain high-resolution stills")
    args = parser.parse_args(argv)

    m_path = pathlib.Path(args.metrics).expanduser()
    metrics = json.loads(m_path.read_text(encoding="utf-8"))
    default_ed = build_default_editorial(metrics)
    custom_ed = None
    if args.editorial:
        ep = pathlib.Path(args.editorial).expanduser()
        if ep.exists():
            custom_ed = json.loads(ep.read_text(encoding="utf-8"))
    editorial = merge_editorial(default_ed, custom_ed)

    out_dir = pathlib.Path(args.out).expanduser() if args.out else m_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    html_path = out_dir / "index.html"
    md_path = out_dir / "wrapped-summary.md"

    html_path.write_text(render_html(metrics, editorial, include_video=not args.no_video), encoding="utf-8")
    md_path.write_text(render_markdown(metrics, editorial), encoding="utf-8")

    print(json.dumps({"status": "ok", "version": "5.0.0", "html_path": str(html_path.resolve()), "markdown_path": str(md_path.resolve()), "year": metrics["year"], "video_loops": not args.no_video}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

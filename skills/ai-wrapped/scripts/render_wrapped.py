#!/usr/bin/env python3
"""
AI Wrapped v2.0 — Spotify Wrapped × Tactile Cassette A/B-Side Renderer.

Zero third-party dependencies (Python 3.9+).
Fuses Spotify Wrapped bold color-blocked 12-month editorial posters with tactile
music-report craft:
  - Opening dual-reel cassette recording preloader (0% -> 100%) + physics gravity
    drop & bounce collectible pile (skippable & replayable; auto-hidden in PNG export).
  - Interactive 3D Side-A / Side-B cassette flip (Opening Prompt <-> First Obsession).
  - Torn-paper SVG transitions revealing hidden B-Side insights (rising AI shift,
    hidden loyalist companion, reunion project).
  - 01–12 Month Echo bar chart + Four Seasons translucent tapes + Calendar grid
    busiest day + Spinning iridescent vinyl clock + Stacked 10-track Mixtape spines.
  - 12 full-bleed Spotify Wrapped color-blocked monthly chapters (01–12).
  - Final glowing translucent Cassette Persona & Share Poster (with shell color switcher).
"""

from __future__ import annotations

import argparse
import calendar
import datetime as dt
import html
import json
import pathlib
from typing import Any, Dict, List, Optional, Sequence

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
    {"bg": "#1ED760", "fg": "#0B0B0B", "muted": "rgba(11,11,11,0.72)", "card": "rgba(11,11,11,0.10)", "accent": "#0B0B0B", "pill_bg": "#0B0B0B", "pill_fg": "#1ED760", "motif": "waves"},
    {"bg": "#FF2E93", "fg": "#0B0B0B", "muted": "rgba(11,11,11,0.76)", "card": "rgba(11,11,11,0.11)", "accent": "#FFE600", "pill_bg": "#0B0B0B", "pill_fg": "#FF2E93", "motif": "stripes"},
    {"bg": "#FF5722", "fg": "#0B0B0B", "muted": "rgba(11,11,11,0.76)", "card": "rgba(11,11,11,0.11)", "accent": "#FFE600", "pill_bg": "#0B0B0B", "pill_fg": "#FF5722", "motif": "dots"},
    {"bg": "#00E5FF", "fg": "#0B0B0B", "muted": "rgba(11,11,11,0.72)", "card": "rgba(11,11,11,0.10)", "accent": "#0B0B0B", "pill_bg": "#0B0B0B", "pill_fg": "#00E5FF", "motif": "rings"},
    {"bg": "#D4FF00", "fg": "#0B0B0B", "muted": "rgba(11,11,11,0.72)", "card": "rgba(11,11,11,0.10)", "accent": "#0B0B0B", "pill_bg": "#0B0B0B", "pill_fg": "#D4FF00", "motif": "checker"},
    {"bg": "#7B2CBF", "fg": "#FFFFFF", "muted": "rgba(255,255,255,0.80)", "card": "rgba(255,255,255,0.12)", "accent": "#D4FF00", "pill_bg": "#D4FF00", "pill_fg": "#0B0B0B", "motif": "waves"},
    {"bg": "#FFD600", "fg": "#0B0B0B", "muted": "rgba(11,11,11,0.74)", "card": "rgba(11,11,11,0.10)", "accent": "#FF2E93", "pill_bg": "#0B0B0B", "pill_fg": "#FFD600", "motif": "rays"},
    {"bg": "#FF3B30", "fg": "#FFFFFF", "muted": "rgba(255,255,255,0.82)", "card": "rgba(0,0,0,0.18)", "accent": "#FFD600", "pill_bg": "#0B0B0B", "pill_fg": "#FFD600", "motif": "stripes"},
    {"bg": "#00F5A0", "fg": "#0B0B0B", "muted": "rgba(11,11,11,0.72)", "card": "rgba(11,11,11,0.10)", "accent": "#0B0B0B", "pill_bg": "#0B0B0B", "pill_fg": "#00F5A0", "motif": "rings"},
    {"bg": "#FF7A00", "fg": "#0B0B0B", "muted": "rgba(11,11,11,0.75)", "card": "rgba(11,11,11,0.11)", "accent": "#0B0B0B", "pill_bg": "#0B0B0B", "pill_fg": "#FF7A00", "motif": "dots"},
    {"bg": "#4F46E5", "fg": "#FFFFFF", "muted": "rgba(255,255,255,0.80)", "card": "rgba(255,255,255,0.12)", "accent": "#00F5A0", "pill_bg": "#00F5A0", "pill_fg": "#0B0B0B", "motif": "checker"},
    {"bg": "#121212", "fg": "#FFFFFF", "muted": "rgba(255,255,255,0.74)", "card": "rgba(255,255,255,0.08)", "accent": "#1ED760", "pill_bg": "#1ED760", "pill_fg": "#0B0B0B", "motif": "rays"},
]

APP_BAR_COLORS = ["#1ED760", "#00E5FF", "#FF2E93", "#FFD600", "#FF5722", "#9D4EDD", "#D4FF00"]

SEASON_STYLES = {
    "spring": {"grad": "linear-gradient(135deg, rgba(132,204,22,0.34), rgba(16,185,129,0.14))", "border": "#A3E635", "accent": "#D4FF00", "shell": "#22C55E"},
    "summer": {"grad": "linear-gradient(135deg, rgba(255,46,147,0.34), rgba(168,85,247,0.16))", "border": "#FF2E93", "accent": "#FF5DA8", "shell": "#EC4899"},
    "autumn": {"grad": "linear-gradient(135deg, rgba(255,122,0,0.36), rgba(234,179,8,0.15))", "border": "#FF8C00", "accent": "#FFB800", "shell": "#F97316"},
    "winter": {"grad": "linear-gradient(135deg, rgba(0,229,255,0.34), rgba(59,130,246,0.16))", "border": "#00E5FF", "accent": "#38BDF8", "shell": "#06B6D4"},
}

TORN_EDGE_SVG = (
    '<svg class="torn-edge" viewBox="0 0 1200 26" preserveAspectRatio="none" aria-hidden="true">'
    '<path d="M0,26 L0,14 L24,18 L48,9 L76,16 L108,7 L138,15 L170,11 L202,19 L236,8 '
    'L272,16 L305,10 L342,18 L378,7 L414,15 L452,11 L490,19 L526,8 L562,15 L600,9 '
    'L636,18 L674,10 L710,16 L748,7 L786,17 L824,9 L862,16 L898,11 L938,18 L974,8 '
    'L1012,15 L1050,10 L1088,18 L1124,8 L1162,16 L1200,11 L1200,26 Z" fill="currentColor"/>'
    '</svg>'
)


def esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=True)


def fmt_num(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M"
    if n >= 100_000:
        return f"{n / 10_000:.1f}万"
    return f"{n:,}"


def fmt_chars_cn(n: int) -> str:
    if n >= 10_000:
        return f"{n / 10_000:.1f}万字"
    return f"{n:,}字"


def svg_motif(kind: str, stroke: str) -> str:
    if kind == "waves":
        return f'''<svg class="bg-motif" viewBox="0 0 600 400" preserveAspectRatio="none" aria-hidden="true">
          <path d="M-40,120 C120,20 260,220 420,100 C510,30 570,150 640,90" fill="none" stroke="{stroke}" stroke-width="26" opacity="0.14"/>
          <path d="M-40,190 C120,90 260,290 420,170 C510,100 570,220 640,160" fill="none" stroke="{stroke}" stroke-width="26" opacity="0.11"/>
          <path d="M-40,260 C120,160 260,360 420,240 C510,170 570,290 640,230" fill="none" stroke="{stroke}" stroke-width="26" opacity="0.08"/>
        </svg>'''
    if kind == "stripes":
        return f'''<svg class="bg-motif" viewBox="0 0 600 400" preserveAspectRatio="none" aria-hidden="true">
          <g stroke="{stroke}" stroke-width="22" opacity="0.12">
            <line x1="340" y1="-40" x2="640" y2="260"/><line x1="400" y1="-40" x2="700" y2="260"/>
            <line x1="460" y1="-40" x2="760" y2="260"/><line x1="280" y1="-40" x2="580" y2="260"/>
          </g>
        </svg>'''
    if kind == "rings":
        return f'''<svg class="bg-motif" viewBox="0 0 600 400" preserveAspectRatio="xMaxYMin slice" aria-hidden="true">
          <circle cx="540" cy="60" r="90" fill="none" stroke="{stroke}" stroke-width="18" opacity="0.13"/>
          <circle cx="540" cy="60" r="150" fill="none" stroke="{stroke}" stroke-width="18" opacity="0.10"/>
          <circle cx="540" cy="60" r="210" fill="none" stroke="{stroke}" stroke-width="18" opacity="0.07"/>
        </svg>'''
    if kind == "dots":
        dots = [f'<circle cx="{420 + c*26}" cy="{24 + r*26}" r="{5.5 - r*0.6:.1f}"/>' for r in range(5) for c in range(6)]
        return f'''<svg class="bg-motif" viewBox="0 0 600 400" preserveAspectRatio="xMaxYMin meet" aria-hidden="true">
          <g fill="{stroke}" opacity="0.09">{"".join(dots)}</g>
        </svg>'''
    if kind == "checker":
        rects = [f'<rect x="{390 + c*36}" y="{r*36}" width="36" height="36"/>' for r in range(4) for c in range(6) if (r + c) % 2 == 0]
        return f'''<svg class="bg-motif" viewBox="0 0 600 400" preserveAspectRatio="xMaxYMin slice" aria-hidden="true">
          <g fill="{stroke}" opacity="0.10">{"".join(rects)}</g>
        </svg>'''
    return f'''<svg class="bg-motif" viewBox="0 0 600 400" preserveAspectRatio="xMaxYMin slice" aria-hidden="true">
      <g stroke="{stroke}" stroke-width="14" opacity="0.11">
        <line x1="560" y1="20" x2="360" y2="120"/><line x1="560" y1="20" x2="410" y2="210"/>
        <line x1="560" y1="20" x2="490" y2="260"/><line x1="560" y1="20" x2="330" y2="40"/>
      </g>
    </svg>'''


def cassette_svg(
    side: str,
    title: str,
    subtitle: str,
    shell_color: str = "#00D8FF",
    label_bg: str = "#F4F7F9",
    label_fg: str = "#0B0B0B",
    accent: str = "#1ED760",
    spin: bool = True,
) -> str:
    """High-craft translucent retro cassette SVG (zero external images)."""
    spin_cls = " reel-spin" if spin else ""
    safe_title = esc(title[:16] + ("…" if len(title) > 16 else ""))
    title_size = 16 if len(title) > 11 else 19
    safe_sub = esc(subtitle[:30])
    return f'''<svg class="cassette-svg" viewBox="0 0 460 290" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{safe_title}">
      <defs>
        <linearGradient id="sh-{esc(side)}-{abs(hash(shell_color))%9999}" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="{shell_color}" stop-opacity="0.72"/>
          <stop offset="55%" stop-color="{shell_color}" stop-opacity="0.44"/>
          <stop offset="100%" stop-color="#0B1117" stop-opacity="0.78"/>
        </linearGradient>
      </defs>
      <!-- Outer translucent acrylic shell -->
      <rect x="6" y="6" width="448" height="278" rx="22" fill="url(#sh-{esc(side)}-{abs(hash(shell_color))%9999})" stroke="rgba(255,255,255,0.48)" stroke-width="2.5"/>
      <rect x="16" y="16" width="428" height="258" rx="15" fill="none" stroke="rgba(255,255,255,0.18)" stroke-width="1.2"/>
      <!-- Corner screws -->
      <g fill="rgba(255,255,255,0.55)">
        <circle cx="26" cy="26" r="5"/><circle cx="434" cy="26" r="5"/>
        <circle cx="26" cy="264" r="5"/><circle cx="434" cy="264" r="5"/>
      </g>
      <!-- Inner paper label -->
      <rect x="34" y="34" width="392" height="176" rx="10" fill="{label_bg}"/>
      <rect x="34" y="34" width="392" height="10" rx="4" fill="{accent}"/>
      <!-- Side stamp -->
      <text x="52" y="88" fill="{label_fg}" font-size="24" font-weight="900" font-family="Arial Black, sans-serif">{esc(side)}</text>
      <rect x="48" y="96" width="38" height="14" rx="3" fill="none" stroke="{label_fg}" stroke-width="1.3" opacity="0.65"/>
      <text x="67" y="106" text-anchor="middle" fill="{label_fg}" font-size="8.5" font-weight="800" font-family="monospace">SIDE</text>
      <!-- Spec right stamp (bottom-right of white label, never collides with title) -->
      <text x="412" y="196" text-anchor="end" fill="{label_fg}" font-size="8.5" font-weight="800" font-family="monospace" opacity="0.52">AI-PRO · 2026</text>
      <!-- Title & subtitle on tape label -->
      <text x="230" y="76" text-anchor="middle" fill="{label_fg}" font-size="{title_size}" font-weight="900" font-family="PingFang SC, Inter, sans-serif">{safe_title}</text>
      <text x="52" y="196" text-anchor="start" fill="{label_fg}" font-size="11" font-weight="700" opacity="0.72" font-family="PingFang SC, monospace">{safe_sub}</text>
      <!-- Center tape window -->
      <rect x="108" y="106" width="244" height="66" rx="33" fill="{shell_color}" fill-opacity="0.88" stroke="rgba(0,0,0,0.28)" stroke-width="2"/>
      <rect x="188" y="118" width="84" height="42" rx="6" fill="#0B0F14" stroke="rgba(255,255,255,0.22)" stroke-width="1.2"/>
      <!-- Left spinning reel -->
      <g class="reel-g{spin_cls}" style="transform-origin:146px 139px">
        <circle cx="146" cy="139" r="24" fill="#0B0F14" stroke="rgba(255,255,255,0.35)" stroke-width="2"/>
        <circle cx="146" cy="139" r="10" fill="{label_bg}" opacity="0.9"/>
        <g stroke="{label_bg}" stroke-width="3.2">
          <line x1="146" y1="119" x2="146" y2="127"/><line x1="146" y1="151" x2="146" y2="159"/>
          <line x1="126" y1="139" x2="134" y2="139"/><line x1="158" y1="139" x2="166" y2="139"/>
        </g>
      </g>
      <!-- Right spinning reel -->
      <g class="reel-g{spin_cls}" style="transform-origin:314px 139px">
        <circle cx="314" cy="139" r="24" fill="#0B0F14" stroke="rgba(255,255,255,0.35)" stroke-width="2"/>
        <circle cx="314" cy="139" r="10" fill="{label_bg}" opacity="0.9"/>
        <g stroke="{label_bg}" stroke-width="3.2">
          <line x1="314" y1="119" x2="314" y2="127"/><line x1="314" y1="151" x2="314" y2="159"/>
          <line x1="294" y1="139" x2="302" y2="139"/><line x1="326" y1="139" x2="334" y2="139"/>
        </g>
      </g>
      <!-- Bottom trapezoid bridge -->
      <path d="M96,284 L118,228 L342,228 L364,284 Z" fill="rgba(0,0,0,0.36)" stroke="rgba(255,255,255,0.22)" stroke-width="1.5"/>
      <circle cx="152" cy="258" r="8" fill="#0B0F14" stroke="rgba(255,255,255,0.3)" stroke-width="1.5"/>
      <circle cx="308" cy="258" r="8" fill="#0B0F14" stroke="rgba(255,255,255,0.3)" stroke-width="1.5"/>
      <rect x="206" y="251" width="48" height="14" rx="4" fill="#0B0F14"/>
    </svg>'''


# ---------------------------------------------------------------------------
# Fallback Editorial Auto-Generator
# ---------------------------------------------------------------------------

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
            headline = f"全年火力峰值 · {topics[0]}大爆发"
            vibe = "GRAND FINALE"
        elif m["late_night_count"] >= max(8, int(m["user_messages"] * 0.25)):
            headline = f"深夜心流 · 与 {top_a} 并肩攻坚"
            vibe = "NIGHT OWL"
        elif len(m["top_apps"]) >= 2 and m["top_apps"][1]["share"] >= 0.2:
            headline = f"多模协同 · {m['top_apps'][0]['label']} × {m['top_apps'][1]['label']}"
            vibe = "MULTI-AI"
        else:
            headline = f"围绕「{topics[0]}」持续推进"
            vibe = "IN THE ZONE"

        ls = m.get("longest_session") or {}
        if ls.get("turns", 0) >= 4 and ls.get("title"):
            highlight = f"{ls['date']} 在 {ls['app']} 连续深聊 {ls['turns']} 轮：《{ls['title'][:50]}》"
        elif m["peak_day"]["date"]:
            highlight = f"{m['peak_day']['date']} 单日火力最高，和 AI 来回碰撞了 {m['peak_day']['messages']} 条消息。"
        else:
            highlight = f"本月共开启 {m['sessions']} 段对话，留下 {fmt_chars_cn(m['total_chars'])} 的思维轨迹。"

        summary = (
            f"{MONTH_NAMES_CN[idx]}你活跃了 {m['active_days']} 天，主力搭档是 {top_a}。"
            f"核心精力集中在「{' / '.join(topics[:2])}」"
            + (f"，凌晨时段也留下了 {m['late_night_count']} 次深夜追问。" if m["late_night_count"] >= 3 else "，节奏稳健而清晰。")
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
        late_quote = f"你的作息相当克制，高峰集中在每天 {metrics['clock']['peak_hour']:02d}:00，白天高效解决问题，夜里留给睡眠。"

    return {
        "hero_subtitle": f"{metrics['year']}，你和 {t['ai_apps_used']} 款 AI 一共聊了 {fmt_num(t['total_messages'])} 条消息",
        "apps_commentary": f"{top_app} 是你这一年最信赖的头号搭档，扛下了最密集的灵感与实战。",
        "clock_commentary": late_quote,
        "catchphrase_commentary": "这些反复出现的口头禅，就是你调教 AI 的专属密码。",
        "personality_verdict": p["tagline"],
        "year_end_letter": (
            f"{metrics['year']} 年，你在 {t['active_days']} 个日子里打开 AI，敲下 {fmt_chars_cn(t['user_chars'])} 真实想法，"
            f"在 {peak_m_cn} 迎来全年最密集的爆发。工具和模型一直在换代，但真正把这些碎片串成作品的，一直是屏幕前不断追问、不断推翻重来的你自己。"
        ),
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


# ---------------------------------------------------------------------------
# SVG Charts & Calendar Grid
# ---------------------------------------------------------------------------

def render_heatmap_svg(metrics: Dict[str, Any]) -> str:
    year_int = metrics.get("target_year_int") or dt.date.today().year
    daily = metrics.get("daily_heatmap") or {}
    max_val = max(daily.values()) if daily else 1

    start = dt.date(year_int, 1, 1)
    end = dt.date(year_int, 12, 31)
    grid_start = start - dt.timedelta(days=start.weekday())
    total_days = (end - grid_start).days + 1
    weeks = (total_days + 6) // 7

    cell, gap, pad_top = 11, 3, 22
    step = cell + gap
    w = weeks * step + 12
    h = pad_top + 7 * step + 6
    rects, month_labels = [], []
    seen_months = set()

    for wk in range(weeks):
        for wd in range(7):
            cur = grid_start + dt.timedelta(days=wk * 7 + wd)
            if cur.year != year_int:
                continue
            if cur.month not in seen_months and cur.day <= 7:
                seen_months.add(cur.month)
                month_labels.append(
                    f'<text x="{wk * step}" y="13" fill="rgba(255,255,255,0.55)" font-size="10" font-weight="700">{MONTH_NAMES_SHORT[cur.month-1]}</text>'
                )
            ds = cur.isoformat()
            cnt = int(daily.get(ds, 0))
            if cnt == 0:
                fill = "#242424"
            else:
                ratio = cnt / max_val
                fill = "#0E5A2A" if ratio < 0.25 else ("#159944" if ratio < 0.50 else ("#1ED760" if ratio < 0.78 else "#D4FF00"))
            rects.append(
                f'<rect x="{wk * step}" y="{pad_top + wd * step}" width="{cell}" height="{cell}" rx="2.5" fill="{fill}"><title>{ds}: {cnt} 条消息</title></rect>'
            )
    return f'<svg class="heatmap-svg" viewBox="0 0 {w} {h}" role="img" aria-label="365天活跃热力图">{"".join(month_labels)}{"".join(rects)}</svg>'


def render_busiest_calendar_html(bday: Dict[str, Any]) -> str:
    """Render a real month calendar snippet highlighting the busiest day (Kugou Calendar Grid style!)."""
    d_str = bday.get("date") or ""
    if not d_str or len(d_str) < 10:
        return ""
    try:
        d = dt.date.fromisoformat(d_str[:10])
    except ValueError:
        return ""
    cal = calendar.Calendar(firstweekday=0)
    weeks = cal.monthdayscalendar(d.year, d.month)
    # Find row containing d.day and render 3 surrounding rows (prev, target, next) for sleek focal framing
    target_row = next((i for i, wk in enumerate(weeks) if d.day in wk), 0)
    start_r = max(0, target_row - 1)
    end_r = min(len(weeks), start_r + 3)
    cells = []
    for wk in weeks[start_r:end_r]:
        for day_num in wk:
            if day_num == 0:
                cells.append('<div class="cal-cell empty"></div>')
            elif day_num == d.day:
                cells.append(
                    f'<div class="cal-cell focus">'
                    f'<span class="cal-mon">{d.month}月</span>'
                    f'<strong>{day_num:02d}</strong>'
                    f'<em>🔥 PEAK</em></div>'
                )
            else:
                cells.append(f'<div class="cal-cell"><span>{day_num:02d}</span></div>')
    return f'<div class="cal-grid">{"".join(cells)}</div>'


def render_hourly_bars_html(hourly: Sequence[int], peak_hour: int) -> str:
    mx = max(max(hourly) if hourly else 1, 1)
    bars = []
    for h in range(24):
        v = hourly[h] if h < len(hourly) else 0
        pct = max(4, round((v / mx) * 100)) if v > 0 else 2
        cls = "eq-bar peak" if h == peak_hour else ("eq-bar night" if (h < 5 or h >= 22) else "eq-bar")
        lbl = f"{h:02d}" if h % 3 == 0 else ""
        bars.append(
            f'<div class="eq-col" title="{h:02d}:00 · {v} 条消息">'
            f'<div class="eq-track"><div class="{cls}" style="height:{pct}%"></div></div>'
            f'<span class="eq-lbl">{lbl}</span></div>'
        )
    return f'<div class="eq-chart">{"".join(bars)}</div>'


# ---------------------------------------------------------------------------
# HTML Document Assembly (v2.0 Spotify Wrapped × Kugou Tactile Cassette)
# ---------------------------------------------------------------------------

def render_html(metrics: Dict[str, Any], editorial: Dict[str, Any]) -> str:
    t = metrics["totals"]
    year = metrics["year"]
    uname = metrics["user_name"]
    top_apps = metrics["top_apps"]
    top_models = metrics["top_models"]
    top_projects = metrics["top_projects"]
    top_keywords = metrics["top_keywords"]
    top_catchphrases = metrics["top_catchphrases"]
    clock = metrics["clock"]
    streak = metrics["streak"]
    bday = metrics["busiest_day"]
    lsess = metrics["longest_session"]
    pers = metrics["personality"]
    peak_m = metrics["peak_month"]
    peak_m_cn = MONTH_NAMES_CN[peak_m["month"] - 1] if 1 <= peak_m["month"] <= 12 else "—"
    months = metrics["months"]
    m_ed_map = editorial.get("months") or {}

    opening = metrics.get("opening_chat") or {}
    obsession = metrics.get("first_obsession") or {}
    hidden = metrics.get("hidden_companion") or {}
    rising = metrics.get("rising_shift") or {}
    seasons = metrics.get("seasons") or []
    reunion = metrics.get("reunion") or {}
    mixtape = metrics.get("mixtape_top10") or []

    top_app_1 = top_apps[0]["label"] if top_apps else "AI"
    top_app_2 = top_apps[1]["label"] if len(top_apps) > 1 else "Multi-AI"
    top_topics_clean = (
        editorial.get("top_topics")
        or [p["name"] for p in top_projects[:5]]
        or [k["word"] for k in top_keywords[:5]]
        or ["AI 探索"]
    )

    # Top 3 Hanging Torn Notes (Kugou Top3 Post-its!)
    hang_items = []
    if len(top_apps) >= 3:
        hang_items = [
            (top_apps[2]["label"], f"{round(top_apps[2]['share']*100)}%", "TOP3", "#D4FF00", -7),
            (top_apps[0]["label"], f"{round(top_apps[0]['share']*100)}%", "TOP1", "#00E5FF", -4),
            (top_apps[1]["label"], f"{round(top_apps[1]['share']*100)}%", "TOP2", "#FFD600", 6),
        ]
    else:
        for i, tp in enumerate(top_topics_clean[:3]):
            cols = ["#00E5FF", "#FFD600", "#D4FF00"]
            hang_items.append((tp, f"#{i+1}", f"TOP{i+1}", cols[i % 3], (-5, 5, -7)[i % 3]))

    hanging_notes_html = "".join(
        f'''<div class="hang-note" style="--note-bg:{col};--note-rot:{rot}deg;--delay:{i*0.35}s">
          <span class="note-rank">{rank}</span>
          <strong>{esc(name[:14])}</strong>
          <em>{esc(val)}</em>
        </div>'''
        for i, (name, val, rank, col, rot) in enumerate(hang_items)
    )

    # Top 5 Apps Equalizer Rows
    app_rows_html = []
    for idx, app in enumerate(top_apps[:5]):
        pct = round(app["share"] * 100, 1)
        bar_w = max(8, round(app["share"] * 100))
        color = APP_BAR_COLORS[idx % len(APP_BAR_COLORS)]
        app_rows_html.append(
            f'''<div class="rank-row">
              <div class="rank-num" style="color:{color}">0{idx + 1}</div>
              <div class="rank-body">
                <div class="rank-top"><span class="rank-name">{esc(app["label"])}</span><span class="rank-val">{fmt_num(app["messages"])} 条 · {pct}%</span></div>
                <div class="rank-bar-bg"><div class="rank-bar-fill" style="width:{bar_w}%;background:{color}"></div></div>
              </div>
            </div>'''
        )

    model_pills_html = "".join(
        f'<span class="model-pill"><strong>#{i+1}</strong> {esc(m["model"])} <em>{round(m["share"]*100)}%</em></span>'
        for i, m in enumerate(top_models[:6])
    )

    # 3D Floating Circular Badges (for Numbers Slide — Kugou Page 2 homage!)
    badge_seeds = [a["label"] for a in top_apps[:4]] + [t[:8] for t in top_topics_clean[:4]]
    if not badge_seeds:
        badge_seeds = ["AI", "2026", "CODE", "IDEAS"]
    float_badges_html = "".join(
        f'<div class="coin-badge" style="--c:{APP_BAR_COLORS[i % len(APP_BAR_COLORS)]};--d:{i * 0.45:.2f}s"><span>{esc(lbl[:8])}</span></div>'
        for i, lbl in enumerate(badge_seeds[:8])
    )

    # 01–12 Month Echo Horizontal Bars (Kugou Page 9 homage — clicking jumps straight to that month's Spotify chapter!)
    max_m_msgs = max((m["total_messages"] for m in months), default=1) or 1
    month_nav_links = []
    month_echo_rows = []
    for m in months:
        mk = m["key"]
        active_cls = "active-m" if m["active"] else "empty-m"
        peak_cls = " is-peak" if m["month"] == peak_m["month"] and m["active"] else ""
        month_nav_links.append(f'<a href="#month-{mk}" class="m-nav-pill {active_cls}{peak_cls}" data-jump-slide="month-{mk}">{mk}</a>')

        if m["active"]:
            w_pct = max(16, round((m["total_messages"] / max_m_msgs) * 100))
            champ = m["top_apps"][0]["label"] if m["top_apps"] else "AI"
            med = m_ed_map.get(mk) or {}
            short_topic = (med.get("topics") or [champ])[0][:14]
            bar_col = MONTH_THEMES[m["month"] - 1]["bg"]
            if m["month"] == 12:
                bar_col = "#1ED760"
            month_echo_rows.append(
                f'''<a href="#month-{mk}" class="echo-row active-echo" data-jump-slide="month-{mk}">
                  <div class="echo-bar" style="width:{w_pct}%;--eb:{bar_col}">
                    <span class="echo-mk">{mk}月</span>
                    <span class="echo-cnt">{fmt_num(m["total_messages"])}</span>
                    <span class="echo-dot" title="{esc(champ)}">{esc(champ[:2].upper())}</span>
                  </div>
                  <span class="echo-lbl">{esc(short_topic)}</span>
                </a>'''
            )
        else:
            month_echo_rows.append(
                f'''<a href="#month-{mk}" class="echo-row empty-echo" data-jump-slide="month-{mk}">
                  <div class="echo-bar empty-bar" style="width:14%">
                    <span class="echo-mk">{mk}月</span>
                  </div>
                  <span class="echo-lbl muted-lbl">离线留白 · 待导入</span>
                </a>'''
            )

    # Four Seasons Translucent Tape Cards (Kugou Page 7 homage!)
    seasons_html = []
    for s in seasons:
        st = SEASON_STYLES.get(s["id"], SEASON_STYLES["winter"])
        if s["active"]:
            seasons_html.append(
                f'''<div class="season-card" style="background:{st['grad']};border-color:{st['border']}">
                  <div class="season-info">
                    <div class="season-kicker" style="color:{st['accent']}">{esc(s["label_en"])}</div>
                    <h3>{esc(s["label_cn"])}</h3>
                    <div class="season-meta">主力 · <strong>{esc(s["top_app"] or "AI")}</strong></div>
                    <div class="season-proj">焦点 · {esc(s["top_project"] or "多主题探索")}</div>
                    <div class="season-stat">{fmt_num(s["messages"])} 条消息 · {s["sessions"]} 段对话</div>
                  </div>
                  <div class="season-tape-mini">
                    {cassette_svg(s["label_en"][:1], s["top_app"] or s["label_cn"], f"{fmt_num(s['messages'])} MSGS", shell_color=st["shell"], accent=st["accent"], spin=False)}
                  </div>
                </div>'''
            )
        else:
            seasons_html.append(
                f'''<div class="season-card season-off">
                  <div class="season-info">
                    <div class="season-kicker">{esc(s["label_en"])}</div>
                    <h3>{esc(s["label_cn"])}</h3>
                    <div class="season-proj">本季无本地记录 · 可导入网页端补全</div>
                  </div>
                  <div class="season-off-pill">OFFLINE</div>
                </div>'''
            )

    # Stacked Mixtape Spines (Kugou Page 23 homage!)
    mixtape_html = []
    for i, item in enumerate(mixtape[:8]):
        col = APP_BAR_COLORS[i % len(APP_BAR_COLORS)]
        offset = (i % 3 - 1) * 14
        mixtape_html.append(
            f'''<div class="spine-row" style="--sp-col:{col};transform:translateX({offset}px)">
              <span class="spine-num">{item["rank"]:02d}</span>
              <div class="spine-main">
                <strong>{esc(item["title"])}</strong>
                <span>{esc(item["date"])} · {esc(item["app"])}{(" · " + esc(item["project"])) if item["project"] else ""}</span>
              </div>
              <span class="spine-tag">{esc(item["tag"])}</span>
              <span class="spine-cnt">{item["turns"]}轮</span>
            </div>'''
        )

    # Late night & Catchphrases
    late_cards_html = [
        f'''<div class="late-item">
          <div class="late-time">{esc(lm["time"])}</div>
          <div class="late-info">
            <div class="late-meta">{esc(lm["date"])} · {esc(lm["app"])}{(" · " + esc(lm["project"])) if lm["project"] else ""}</div>
            <div class="late-snippet">「{esc(lm["snippet"][:74])}」</div>
          </div>
        </div>'''
        for lm in clock["late_night_moments"][:3]
    ] or ['<div class="late-item"><div class="late-time">Zzz</div><div class="late-info"><div class="late-snippet">凌晨 00:00–05:30 几乎都在安稳睡觉，作息击败 95% 熬夜玩家！</div></div></div>']

    cp_html = [
        f'<div class="sticker-chip {"lg" if i < 2 else "md"}">「{esc(c["phrase"])}」<span>×{c["count"]}</span></div>'
        for i, c in enumerate(top_catchphrases[:6])
    ] or ['<div class="sticker-chip md">「直击重点 · 惜字如金」</div>']

    kw_html = "".join(
        f'<span class="kw-tag">{esc(k["word"])}<small>{k["count"]}</small></span>'
        for k in top_keywords[:14]
    )

    # 12 Spotify Wrapped Color-Blocked Monthly Chapters
    month_sections_html: List[str] = []
    for m in months:
        mk = m["key"]
        idx = m["month"] - 1
        th = MONTH_THEMES[idx]
        med = m_ed_map.get(mk) or {}
        headline = med.get("headline") or f"{MONTH_NAMES_CN[idx]}记忆"
        vibe = med.get("vibe") or ("IN THE ZONE" if m["active"] else "OFFLINE")
        topics = med.get("topics") or [p["name"] for p in m["top_projects"][:3]] or ["日常探索"]
        highlight = med.get("highlight") or ""
        summary = med.get("summary") or ""
        is_peak = m["active"] and m["month"] == peak_m["month"]

        if not m["active"]:
            month_sections_html.append(
                f'''<section class="slide month-slide month-empty" id="month-{mk}" data-slide-id="month-{mk}" data-slide-label="{mk}月">
                  <div class="slide-inner">
                    <div class="month-head-row">
                      <div class="month-stamp-wrap">
                        <span class="month-big-num muted-num">{mk}</span>
                        <div>
                          <div class="month-en">{MONTH_NAMES_EN[idx]} · {year}</div>
                          <div class="month-cn">{MONTH_NAMES_CN[idx]} · 留白 / 未收录</div>
                        </div>
                      </div>
                      <span class="vibe-badge offline-badge">OFFLINE · 待点亮</span>
                    </div>
                    <h2 class="month-headline">{esc(headline)}</h2>
                    <p class="month-summary">{esc(summary)}</p>
                    <div class="offline-box">
                      <div class="offline-icon">⏸</div>
                      <div><strong>本月未检测到本地 AI 聊天记录</strong><p>{esc(highlight)}</p></div>
                    </div>
                  </div>
                </section>'''
            )
            continue

        stack_segs, app_legend = [], []
        for ai, a in enumerate(m["top_apps"][:4]):
            pct = max(4, round(a["share"] * 100))
            col = APP_BAR_COLORS[ai % len(APP_BAR_COLORS)]
            if col.lower() == th["bg"].lower():
                col = th["fg"]
            stack_segs.append(f'<div class="stack-seg" style="width:{pct}%;background:{col}" title="{esc(a["label"])} {pct}%"></div>')
            app_legend.append(f'<span class="legend-chip"><i style="background:{col}"></i>{esc(a["label"])} {round(a["share"]*100)}%</span>')

        mom = m.get("mom_delta_pct")
        if is_peak:
            delta_badge = '<span class="delta-badge peak-tag">★ PEAK MONTH 年度峰值</span>'
        elif mom is not None:
            delta_badge = f'<span class="delta-badge">{"▲" if mom >= 0 else "▼"} 环比 {"+" if mom > 0 else ""}{mom}%</span>'
        else:
            delta_badge = '<span class="delta-badge">● 年度首活</span>'

        topic_pills = "".join(f'<span class="topic-pill">{esc(tp)}</span>' for tp in topics[:4])
        top_model_str = m["top_models"][0]["model"] if m["top_models"] else (m["top_apps"][0]["label"] if m["top_apps"] else "AI")

        month_sections_html.append(
            f'''<section class="slide month-slide" id="month-{mk}" data-slide-id="month-{mk}" data-slide-label="{mk}月"
              style="--m-bg:{th['bg']};--m-fg:{th['fg']};--m-muted:{th['muted']};--m-card:{th['card']};--m-pill-bg:{th['pill_bg']};--m-pill-fg:{th['pill_fg']};--m-accent:{th['accent']};">
              {svg_motif(th['motif'], th['fg'])}
              <div class="slide-inner">
                <div class="month-head-row">
                  <div class="month-stamp-wrap">
                    <span class="month-big-num">{mk}</span>
                    <div>
                      <div class="month-en">{MONTH_NAMES_EN[idx]} · {year}</div>
                      <div class="month-cn">{MONTH_NAMES_CN[idx]}月度章节</div>
                    </div>
                  </div>
                  <div class="month-badges">{delta_badge}<span class="vibe-badge">{esc(vibe)}</span></div>
                </div>
                <h2 class="month-headline">{esc(headline)}</h2>
                <p class="month-summary">{esc(summary)}</p>
                <div class="month-kpi-grid">
                  <div class="mkpi"><span>对话段数</span><strong>{fmt_num(m["sessions"])}</strong></div>
                  <div class="mkpi"><span>消息总数</span><strong>{fmt_num(m["total_messages"])}</strong></div>
                  <div class="mkpi"><span>活跃天数</span><strong>{m["active_days"]}<small>天</small></strong></div>
                  <div class="mkpi"><span>文字体量</span><strong>{fmt_chars_cn(m["total_chars"])}</strong></div>
                </div>
                <div class="month-split-box">
                  <div class="split-head"><span>本月 AI 阵营分布</span><span>主力模型 · <strong>{esc(top_model_str)}</strong></span></div>
                  <div class="stack-bar">{"".join(stack_segs)}</div>
                  <div class="legend-row">{"".join(app_legend)}</div>
                </div>
                <div class="month-bottom-grid">
                  <div class="month-topics-box"><div class="box-kicker">TOP 关注焦点</div><div class="topic-pills">{topic_pills}</div></div>
                  <div class="month-highlight-box"><div class="box-kicker">✦ 本月高光时刻</div><p>{esc(highlight)}</p></div>
                </div>
              </div>
            </section>'''
        )

    # Personality 4 Axes
    axes_html = "".join(
        f'''<div class="axis-row">
          <div class="axis-code">{esc(ax["code"])}</div>
          <div class="axis-body">
            <div class="axis-top"><strong>{esc(ax["label"])}</strong><span>{esc(ax["metric"])}</span></div>
            <div class="axis-bar"><div class="axis-fill" style="width:{max(12, ax['pct'])}%"></div></div>
          </div>
        </div>'''
        for ax in pers["axes"]
    )

    # Final Poster Summary Lists
    poster_apps = "".join(
        f'<li><span>0{i+1}</span><strong>{esc(a["label"])}</strong><em>{round(a["share"]*100)}%</em></li>'
        for i, a in enumerate(top_apps[:5])
    ) or '<li><span>01</span><strong>AI Partner</strong><em>100%</em></li>'
    poster_topics = "".join(
        f'<li><span>0{i+1}</span><strong>{esc(tp)}</strong></li>'
        for i, tp in enumerate(top_topics_clean[:5])
    )

    # Side A / Side B Opening Cassette Data
    op_date_line = f"{opening.get('date', year)} {opening.get('time', '')} · 你的第一句提问从这里开始" if opening.get("date") else f"{year}，你的 AI 档案从这里启幕"
    op_title = opening.get("title") or opening.get("project") or (opening.get("snippet", "")[:22] if opening.get("snippet") else "年度开场第一问")
    op_app = opening.get("app") or top_app_1
    op_snippet = opening.get("snippet") or "与 AI 的第一次深度碰撞"

    obs_name = obsession.get("name") or top_topics_clean[0]
    obs_meta = (
        f"{obsession.get('first_date', '')} 初次相遇 · 在 {obsession.get('days', 1)} 个日子里来回碰撞 {obsession.get('messages', 0)} 次"
        if obsession.get("first_date")
        else f"今年最让你反复回头的方向：{obs_name}"
    )

    # Rising shift B-Side text
    rising_title = rising.get("name") or top_app_1
    rising_copy = (
        f"从 {rising['early_span']} 的 {rising['early_pct']}% 飙升至 {rising['late_span']} 的 {rising['late_pct']}%，越到后面越离不开它"
        if rising.get("name")
        else f"{top_app_1} 全年稳坐头把交椅，扛下 {round((top_apps[0]['share'] if top_apps else 1)*100)}% 对话火力"
    )

    # Hidden companion B-Side text
    hid_name = hidden.get("name") or top_app_2
    hid_copy = (
        f"TA 虽然从未成为任何单月的冠军，却悄悄陪你走过了 {hidden['months']} 个月、{hidden['days']} 个活跃日（{hidden['messages']} 条消息）"
        if hidden.get("name")
        else "你对主力阵营极其专一，每一次切换都目标明确"
    )

    # Reunion B-Side text
    reun_name = reunion.get("name") or (top_projects[0]["name"] if top_projects else top_topics_clean[0])
    reun_copy = (
        f"隔了整整 {reunion['gap_days']} 天，你在 {reunion['return_date']} 又主动捡起了「{reun_name}」，好的想法永远不会真正过期。"
        if reunion.get("gap_days")
        else f"你和「{reun_name}」保持着极高粘性，灵感从未断档。"
    )

    heatmap_svg = render_heatmap_svg(metrics)
    hourly_bars = render_hourly_bars_html(clock["hourly"], clock["peak_hour"])
    cal_html = render_busiest_calendar_html(bday)
    subagent_note = f' · 调遣过 <strong>{t["subagent_sessions"]}</strong> 次 AI 子代理' if t.get("subagent_sessions", 0) > 0 else ""

    return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{esc(year)} AI WRAPPED · {esc(uname)}</title>
<style>
  :root {{
    --obsidian: #08090C;
    --surface: #14161B;
    --deep-blue: #0B2545;
    --green: #1ED760;
    --cyan: #00E5FF;
    --magenta: #FF2E93;
    --orange: #FF5722;
    --lime: #D4FF00;
    --yellow: #FFD600;
    --violet: #9D4EDD;
    --font-display: "Arial Black", "Impact", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", system-ui, sans-serif;
    --font-sans: "Inter", "PingFang SC", "Hiragino Sans GB", "Noto Sans SC", "Microsoft YaHei", system-ui, sans-serif;
    --font-mono: "SF Mono", "JetBrains Mono", ui-monospace, Menlo, Consolas, monospace;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html {{ scroll-behavior: smooth; background: var(--obsidian); color: #fff; font-family: var(--font-sans); }}
  body {{ background: var(--obsidian); color: #fff; overflow-x: hidden; -webkit-font-smoothing: antialiased; }}

  /* ==================== INTRO THEATER (Kugou 2026 Recording -> Physics Drop!) ==================== */
  .intro-theater {{
    position: fixed; inset: 0; z-index: 500;
    background: radial-gradient(circle at 50% 0%, rgba(0,229,255,0.22), transparent 44%),
                radial-gradient(circle at 50% 100%, rgba(30,215,96,0.18), transparent 45%), #050608;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    overflow: hidden; transition: opacity 0.55s ease, visibility 0.55s ease;
  }}
  .intro-theater.hidden {{ opacity: 0; visibility: hidden; pointer-events: none; }}
  .intro-skip {{
    position: absolute; top: 18px; right: 20px; z-index: 10;
    background: rgba(255,255,255,0.12); color: rgba(255,255,255,0.85); border: 1px solid rgba(255,255,255,0.2);
    border-radius: 999px; padding: 7px 15px; font-size: 12px; font-weight: 800; cursor: pointer;
  }}
  .intro-skip:hover {{ background: #fff; color: #08090C; }}
  .intro-loader {{
    display: flex; flex-direction: column; align-items: center; gap: 20px;
    transition: opacity 0.4s ease, transform 0.4s ease;
  }}
  .intro-loader.done {{ opacity: 0; transform: scale(0.85); pointer-events: none; position: absolute; }}
  .dual-reels {{ display: flex; gap: 28px; align-items: center; }}
  .spin-reel {{
    width: 68px; height: 68px; border-radius: 50%; border: 4px solid rgba(255,255,255,0.16);
    background: radial-gradient(circle, #1ED760 0 11px, #111 11px 18px, #242830 18px 100%);
    position: relative; animation: spinFast 0.9s linear infinite;
    box-shadow: 0 0 28px rgba(0,229,255,0.25);
  }}
  .spin-reel::before, .spin-reel::after {{
    content: ""; position: absolute; left: 50%; top: 50%; width: 46px; height: 4px;
    background: rgba(255,255,255,0.55); transform: translate(-50%, -50%);
  }}
  .spin-reel::after {{ transform: translate(-50%, -50%) rotate(90deg); }}
  @keyframes spinFast {{ to {{ transform: rotate(360deg); }} }}
  .intro-rec-text {{
    font-size: 18px; font-weight: 900; letter-spacing: 0.06em; color: #fff;
    display: flex; align-items: baseline; gap: 8px;
  }}
  .intro-pct {{
    font-family: var(--font-mono); font-size: 26px; color: var(--cyan); min-width: 64px; text-align: left;
  }}
  /* Phase 2: Physics Drop Stage */
  .intro-stage {{
    position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center;
    justify-content: space-between; padding: 54px 20px 44px; opacity: 0; pointer-events: none;
    transition: opacity 0.45s ease;
  }}
  .intro-stage.show {{ opacity: 1; pointer-events: auto; }}
  .intro-head {{ text-align: center; z-index: 4; }}
  .intro-head .big-yr {{ font-family: var(--font-display); font-size: clamp(60px, 12vw, 96px); line-height: 0.9; color: #fff; letter-spacing: -0.04em; }}
  .intro-head .big-sub {{ font-family: var(--font-display); font-size: clamp(26px, 5vw, 44px); margin-top: 4px; }}
  .intro-head .ab-tag {{ margin-top: 10px; font-size: 14px; font-weight: 800; color: var(--cyan); letter-spacing: 0.14em; }}
  .drop-arena {{
    position: relative; width: min(92vw, 540px); height: min(44vh, 360px);
    display: flex; align-items: center; justify-content: center;
  }}
  .drop-item {{
    position: absolute; opacity: 0;
    transform: translateY(-480px) rotate(var(--r0, -25deg)) scale(0.92);
  }}
  .intro-stage.show .drop-item {{
    animation: physDrop 0.95s cubic-bezier(0.22, 1.32, 0.36, 1) forwards;
    animation-delay: var(--dd, 0s);
  }}
  @keyframes physDrop {{
    0% {{ opacity: 0; transform: translate(var(--x, 0px), -480px) rotate(var(--r0, -24deg)) scale(0.92); }}
    55% {{ opacity: 1; transform: translate(var(--x, 0px), calc(var(--y, 0px) + 18px)) rotate(calc(var(--r1, 0deg) + 4deg)) scale(1.02); }}
    78% {{ opacity: 1; transform: translate(var(--x, 0px), calc(var(--y, 0px) - 9px)) rotate(calc(var(--r1, 0deg) - 2deg)) scale(0.99); }}
    100% {{ opacity: 1; transform: translate(var(--x, 0px), var(--y, 0px)) rotate(var(--r1, 0deg)) scale(1); }}
  }}
  .drop-cassette-a {{ width: min(74vw, 320px); z-index: 4; filter: drop-shadow(0 18px 34px rgba(0,229,255,0.38)); }}
  .drop-cassette-b {{ width: min(64vw, 270px); z-index: 2; filter: drop-shadow(0 16px 28px rgba(0,0,0,0.65)); }}
  .drop-pin {{
    width: 112px; height: 112px; border-radius: 50%; display: flex; flex-direction: column;
    align-items: center; justify-content: center; text-align: center; font-weight: 900; padding: 10px;
    box-shadow: inset -6px -8px 14px rgba(0,0,0,0.28), inset 5px 6px 12px rgba(255,255,255,0.45), 0 14px 28px rgba(0,0,0,0.45);
  }}
  .pin-cyan {{ background: radial-gradient(circle at 30% 28%, #67F3FF, #00B8D4); color: #071318; font-size: 13px; z-index: 3; }}
  .pin-lime {{ background: radial-gradient(circle at 30% 28%, #EEFF66, #C8FF00); color: #0B0B0B; font-size: 12px; z-index: 1; }}
  .pin-pink {{ background: radial-gradient(circle at 30% 28%, #FF77BC, #FF2E93); color: #0B0B0B; font-size: 12px; width: 92px; height: 92px; z-index: 5; }}
  .intro-ctas {{
    display: flex; gap: 14px; flex-wrap: wrap; justify-content: center; z-index: 6;
    opacity: 0; transform: translateY(24px); transition: all 0.55s ease 0.75s;
  }}
  .intro-stage.show .intro-ctas {{ opacity: 1; transform: translateY(0); }}
  .intro-btn-cyan {{
    background: var(--cyan); color: #071318; border: 0; border-radius: 999px;
    padding: 15px 34px; font-size: 16px; font-weight: 900; cursor: pointer;
    box-shadow: 0 10px 30px rgba(0,229,255,0.35);
  }}
  .intro-btn-white {{
    background: #fff; color: #08090C; border: 0; border-radius: 999px;
    padding: 15px 30px; font-size: 16px; font-weight: 900; cursor: pointer;
  }}

  /* ==================== TOP NAV BAR ==================== */
  .topbar {{
    position: sticky; top: 0; z-index: 90;
    background: rgba(8,9,12,0.88); backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px);
    border-bottom: 1px solid rgba(255,255,255,0.10);
    padding: 9px 16px; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px;
  }}
  .brand-pill {{ display: inline-flex; align-items: center; gap: 8px; font-weight: 900; font-size: 13px; color: #fff; text-decoration: none; }}
  .brand-dot {{ width: 9px; height: 9px; border-radius: 50%; background: var(--green); box-shadow: 0 0 12px var(--green); }}
  .month-nav {{ display: flex; align-items: center; gap: 4px; overflow-x: auto; max-width: 100%; scrollbar-width: none; }}
  .month-nav::-webkit-scrollbar {{ display: none; }}
  .m-nav-pill {{
    text-decoration: none; font-size: 11px; font-weight: 800; font-family: var(--font-mono);
    padding: 5px 8px; border-radius: 999px; transition: transform 0.15s, background 0.15s;
  }}
  .m-nav-pill.active-m {{ background: rgba(255,255,255,0.11); color: #fff; }}
  .m-nav-pill.active-m:hover {{ background: var(--green); color: #0B0B0B; }}
  .m-nav-pill.is-peak {{ background: var(--yellow); color: #0B0B0B; }}
  .m-nav-pill.empty-m {{ color: rgba(255,255,255,0.28); border: 1px dashed rgba(255,255,255,0.16); }}
  .nav-actions {{ display: flex; align-items: center; gap: 6px; }}
  .mode-switch {{ display: inline-flex; background: #1D2028; border-radius: 999px; padding: 3px; gap: 3px; }}
  .mode-btn {{
    border: 0; background: transparent; color: rgba(255,255,255,0.72); font-size: 12px; font-weight: 800;
    padding: 5px 12px; border-radius: 999px; cursor: pointer;
  }}
  .mode-btn.active {{ background: var(--green); color: #0B0B0B; }}
  .replay-btn {{
    border: 1px solid rgba(255,255,255,0.2); background: transparent; color: rgba(255,255,255,0.8);
    border-radius: 999px; padding: 5px 11px; font-size: 11px; font-weight: 800; cursor: pointer;
  }}
  .replay-btn:hover {{ border-color: var(--cyan); color: var(--cyan); }}

  /* ==================== DECK & SHARED SLIDE STYLES ==================== */
  .deck {{ max-width: 980px; margin: 0 auto; padding: 24px 16px 88px; display: flex; flex-direction: column; gap: 28px; }}
  .slide {{
    position: relative; overflow: hidden; border-radius: 28px;
    padding: 42px 38px; min-height: 540px; display: flex; flex-direction: column; justify-content: center;
    box-shadow: 0 24px 60px rgba(0,0,0,0.48);
  }}
  .slide-inner {{ position: relative; z-index: 2; width: 100%; }}
  .bg-motif {{ position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; z-index: 1; }}
  .kicker {{
    display: inline-flex; align-items: center; gap: 8px; font-size: 11.5px; font-weight: 900;
    letter-spacing: 0.14em; text-transform: uppercase; padding: 6px 14px; border-radius: 999px; margin-bottom: 16px;
  }}
  .section-h2 {{ font-family: var(--font-display); font-size: clamp(30px, 5vw, 48px); line-height: 1.06; letter-spacing: -0.03em; margin-bottom: 10px; }}
  .section-lead {{ font-size: 15.5px; color: rgba(255,255,255,0.75); margin-bottom: 22px; line-height: 1.55; }}
  .box-kicker {{ font-size: 11px; font-weight: 900; letter-spacing: 0.12em; text-transform: uppercase; opacity: 0.72; margin-bottom: 10px; }}

  /* Vinyl grooves texture */
  .vinyl-bg {{
    background:
      repeating-radial-gradient(circle at 50% 52%, rgba(255,255,255,0.032) 0 1px, transparent 1px 22px),
      radial-gradient(circle at 50% 0%, rgba(0,229,255,0.16), transparent 52%),
      #090A0D;
    border: 1px solid rgba(255,255,255,0.10);
  }}
  /* Torn-paper B-Side drawer inside a slide */
  .bside-wrap {{ margin: 24px -38px -42px; position: relative; }}
  .torn-edge {{ display: block; width: 100%; height: 22px; color: #0B2545; margin-bottom: -1px; }}
  .bside-panel {{
    background: linear-gradient(180deg, #0B2545 0%, #071930 100%);
    padding: 24px 38px 32px; color: #fff;
  }}
  .bside-badge {{
    display: inline-block; font-size: 11px; font-weight: 900; letter-spacing: 0.12em;
    background: rgba(0,229,255,0.18); color: var(--cyan); padding: 4px 11px; border-radius: 999px; margin-bottom: 10px;
  }}

  /* Cassette SVG + 3D Spin */
  .cassette-svg {{ width: 100%; height: auto; display: block; }}
  .reel-spin {{ animation: spinReel 7s linear infinite; }}
  @keyframes spinReel {{ to {{ transform: rotate(360deg); }} }}

  /* SLIDE 1: COVER */
  .slide-cover {{
    background: radial-gradient(circle at 80% 20%, rgba(0,229,255,0.20), transparent 46%),
                radial-gradient(circle at 12% 88%, rgba(30,215,96,0.16), transparent 46%), #0B0D11;
    border: 2px solid rgba(30,215,96,0.34); min-height: 580px;
  }}
  .cover-grid {{ display: grid; grid-template-columns: 1.08fr 0.92fr; gap: 26px; align-items: center; }}
  .cover-year {{ font-size: clamp(72px, 13vw, 132px); color: var(--green); line-height: 0.88; font-family: var(--font-display); letter-spacing: -0.05em; }}
  .cover-wrapped {{ font-size: clamp(36px, 6.5vw, 66px); color: #fff; line-height: 0.96; font-family: var(--font-display); letter-spacing: -0.03em; margin-top: 4px; }}
  .cover-sticker {{ display: inline-block; margin-top: 14px; background: var(--magenta); color: #0B0B0B; font-weight: 900; font-size: 14px; padding: 7px 16px; border-radius: 999px; transform: rotate(-1.5deg); }}
  .cover-sub {{ margin-top: 18px; font-size: 16.5px; line-height: 1.6; color: rgba(255,255,255,0.85); font-weight: 600; }}
  .cover-meta {{ margin-top: 20px; display: flex; flex-wrap: wrap; gap: 8px; }}
  .meta-chip {{ background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.14); padding: 7px 13px; border-radius: 999px; font-size: 12.5px; font-weight: 700; }}
  .cover-cta-row {{ margin-top: 24px; display: flex; flex-wrap: wrap; gap: 10px; }}
  .cta-primary {{ background: var(--cyan); color: #061319; border: 0; border-radius: 999px; padding: 12px 24px; font-size: 14px; font-weight: 900; cursor: pointer; text-decoration: none; }}
  .cta-ghost {{ background: transparent; color: #fff; border: 2px solid rgba(255,255,255,0.26); border-radius: 999px; padding: 10px 20px; font-size: 13.5px; font-weight: 800; cursor: pointer; text-decoration: none; }}
  .cover-tapes {{ position: relative; min-height: 290px; display: flex; align-items: center; justify-content: center; }}
  .cover-tape-a {{ width: 94%; transform: rotate(-6deg); filter: drop-shadow(0 18px 34px rgba(0,229,255,0.32)); position: relative; z-index: 2; }}
  .cover-tape-b {{ width: 76%; position: absolute; right: -8px; bottom: -22px; transform: rotate(7deg); opacity: 0.88; z-index: 1; }}

  /* SLIDE 2: 3D SIDE A / SIDE B FLIP CASSETTE */
  .slide-opening {{ text-align: center; }}
  .opening-head {{ font-family: var(--font-display); font-size: clamp(32px, 5.5vw, 52px); line-height: 1.05; }}
  .opening-head span {{ color: var(--yellow); }}
  .opening-date {{ margin-top: 8px; font-size: 15px; color: rgba(255,255,255,0.75); font-weight: 700; }}
  .flip-scene {{ perspective: 1200px; max-width: 470px; margin: 26px auto 18px; cursor: pointer; }}
  .flip-card {{ position: relative; width: 100%; transform-style: preserve-3d; transition: transform 0.78s cubic-bezier(0.22, 1, 0.36, 1); }}
  .flip-card.flipped {{ transform: rotateY(180deg); }}
  .flip-face {{ backface-visibility: hidden; -webkit-backface-visibility: hidden; }}
  .flip-back {{ position: absolute; inset: 0; transform: rotateY(180deg); }}
  .opening-quote {{ font-size: 19px; font-weight: 900; max-width: 640px; margin: 0 auto; line-height: 1.45; }}
  .opening-sub {{ margin-top: 8px; font-size: 13.5px; color: rgba(255,255,255,0.68); font-weight: 700; }}
  .flip-btn {{
    margin-top: 18px; background: rgba(255,214,0,0.16); border: 1.5px solid var(--yellow); color: var(--yellow);
    border-radius: 999px; padding: 9px 22px; font-size: 13px; font-weight: 900; cursor: pointer;
  }}
  .flip-btn:hover {{ background: var(--yellow); color: #0B0B0B; }}

  /* SLIDE 3: LEDGER BIG NUMBERS + 3D COINS + TORN B-SIDE */
  .slide-numbers {{ background: #0A0B0E; border: 1px solid rgba(255,255,255,0.10); }}
  .coin-wall {{ display: flex; flex-wrap: wrap; gap: 12px; justify-content: center; margin-bottom: 24px; }}
  .coin-badge {{
    width: 68px; height: 68px; border-radius: 50%; background: var(--c); color: #08090C;
    display: flex; align-items: center; justify-content: center; text-align: center;
    font-size: 11px; font-weight: 900; padding: 6px;
    box-shadow: 0 6px 0 rgba(255,255,255,0.16), 0 12px 24px rgba(0,0,0,0.5);
    animation: coinFloat 3.6s ease-in-out infinite; animation-delay: var(--d);
  }}
  @keyframes coinFloat {{
    0%, 100% {{ transform: translateY(0) rotateY(0deg); }}
    50% {{ transform: translateY(-7px) rotateY(22deg); }}
  }}
  .ledger-grid {{
    display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px;
    padding: 18px 0;
    background-image: repeating-linear-gradient(to bottom, rgba(255,214,0,0.14) 0 1px, transparent 1px 22px);
    border-top: 1px solid rgba(255,214,0,0.28); border-bottom: 1px solid rgba(255,214,0,0.28);
  }}
  .ledger-item span {{ display: block; font-size: 12px; font-weight: 800; color: rgba(255,255,255,0.72); }}
  .ledger-item strong {{ display: block; font-family: var(--font-display); font-size: clamp(30px, 4.6vw, 46px); color: var(--yellow); line-height: 1.1; margin-top: 4px; }}
  .ledger-item strong small {{ font-size: 16px; color: #fff; margin-left: 3px; }}
  .pct-trio {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin-top: 10px; }}
  .pct-big {{ font-family: var(--font-display); font-size: clamp(32px, 5vw, 48px); color: #fff; line-height: 1; }}
  .pct-lbl {{ font-size: 13px; color: rgba(255,255,255,0.72); font-weight: 700; margin-top: 6px; }}

  /* SLIDE 4: HANGING TORN NOTES + TOP5 SQUAD + RISING B-SIDE */
  .slide-apps {{ background: #0C0E13; border: 1px solid rgba(255,255,255,0.10); }}
  .hang-stage {{
    position: relative; display: flex; justify-content: center; gap: 18px; flex-wrap: wrap;
    padding: 20px 0 26px; margin-bottom: 12px;
    border-top: 2px solid rgba(212,255,0,0.35);
  }}
  .hang-note {{
    background: var(--note-bg); color: #0B0B0B; min-width: 150px; padding: 18px 20px;
    transform: rotate(var(--note-rot)); position: relative;
    clip-path: polygon(0 4%, 14% 0, 29% 5%, 45% 0, 62% 4%, 79% 0, 94% 5%, 100% 1%, 99% 96%, 85% 100%, 69% 96%, 52% 100%, 34% 96%, 18% 100%, 2% 96%);
    box-shadow: 0 14px 30px rgba(0,0,0,0.45);
    animation: sway 4.5s ease-in-out infinite; animation-delay: var(--delay);
  }}
  @keyframes sway {{
    0%, 100% {{ transform: rotate(var(--note-rot)); }}
    50% {{ transform: rotate(calc(var(--note-rot) + 2.5deg)); }}
  }}
  .note-rank {{ display: block; font-family: var(--font-display); font-size: 26px; opacity: 0.28; line-height: 1; }}
  .hang-note strong {{ display: block; font-size: 19px; font-weight: 900; margin-top: 4px; }}
  .hang-note em {{ display: block; font-style: normal; font-family: var(--font-mono); font-size: 15px; font-weight: 900; margin-top: 4px; }}
  .rank-list {{ display: flex; flex-direction: column; gap: 12px; }}
  .rank-row {{ display: flex; align-items: center; gap: 14px; }}
  .rank-num {{ font-family: var(--font-display); font-size: 28px; width: 46px; flex-shrink: 0; }}
  .rank-body {{ flex: 1; }}
  .rank-top {{ display: flex; justify-content: space-between; margin-bottom: 5px; font-size: 15px; font-weight: 800; }}
  .rank-val {{ font-family: var(--font-mono); font-size: 12.5px; color: rgba(255,255,255,0.76); }}
  .rank-bar-bg {{ height: 10px; background: rgba(255,255,255,0.09); border-radius: 999px; overflow: hidden; }}
  .rank-bar-fill {{ height: 100%; border-radius: 999px; }}
  .model-strip {{ margin-top: 18px; display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
  .model-pill {{ background: rgba(255,255,255,0.08); padding: 6px 12px; border-radius: 999px; font-size: 12px; font-weight: 700; }}
  .model-pill strong {{ color: var(--cyan); margin-right: 4px; }}
  .taped-card {{
    display: inline-block; background: #EFECE3; color: #0B0B0B; padding: 14px 26px; border-radius: 4px;
    font-family: var(--font-display); font-size: 24px; transform: rotate(-1.5deg); position: relative;
    box-shadow: 0 10px 24px rgba(0,0,0,0.35); margin: 6px 0 10px;
  }}
  .taped-card::before, .taped-card::after {{
    content: ""; position: absolute; width: 42px; height: 13px; background: rgba(226,204,158,0.85);
    top: -6px;
  }}
  .taped-card::before {{ left: 12px; transform: rotate(-14deg); }}
  .taped-card::after {{ right: 12px; transform: rotate(12deg); }}

  /* SLIDE 5: 01–12 MONTH ECHO BARS + HIDDEN COMPANION B-SIDE */
  .slide-echo {{ background: #090A0D; border: 1px solid rgba(255,255,255,0.10); }}
  .echo-list {{ display: flex; flex-direction: column; gap: 7px; margin-top: 12px; }}
  .echo-row {{ display: flex; align-items: center; gap: 12px; text-decoration: none; color: #fff; }}
  .echo-bar {{
    height: 30px; min-width: 96px; border-radius: 5px; padding: 0 8px 0 10px;
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
    background: linear-gradient(90deg, rgba(255,255,255,0.08), var(--eb, #1ED760));
    border: 1px solid rgba(255,255,255,0.22); transition: transform 0.16s;
  }}
  .echo-row:hover .echo-bar {{ transform: translateX(4px); }}
  .empty-bar {{ background: rgba(255,255,255,0.05); border: 1px dashed rgba(255,255,255,0.18); }}
  .echo-mk {{ font-family: var(--font-mono); font-size: 11.5px; font-weight: 900; color: #fff; text-shadow: 0 1px 4px rgba(0,0,0,0.7); }}
  .echo-cnt {{ font-family: var(--font-mono); font-size: 11px; font-weight: 800; color: #0B0B0B; background: rgba(255,255,255,0.82); padding: 1px 6px; border-radius: 999px; }}
  .echo-dot {{
    width: 24px; height: 24px; border-radius: 50%; background: #0B0B0B; color: #fff;
    font-size: 9px; font-weight: 900; display: inline-flex; align-items: center; justify-content: center;
    border: 2px solid #fff; flex-shrink: 0;
  }}
  .echo-lbl {{ font-size: 13px; font-weight: 800; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .muted-lbl {{ color: rgba(255,255,255,0.36); font-weight: 600; }}
  .hidden-row {{ display: flex; align-items: center; gap: 18px; flex-wrap: wrap; }}
  .enamel-pin {{
    width: 82px; height: 82px; border-radius: 50%; background: radial-gradient(circle at 30% 28%, #67F3FF, #1E3A8A);
    display: flex; align-items: center; justify-content: center; font-weight: 900; font-size: 15px; text-align: center;
    padding: 8px; box-shadow: inset 4px 5px 10px rgba(255,255,255,0.4), 0 10px 24px rgba(0,0,0,0.5); flex-shrink: 0;
  }}

  /* SLIDE 6: FOUR SEASONS CASSETTES */
  .slide-seasons {{ background: #0A0B0E; border: 1px solid rgba(255,255,255,0.10); }}
  .seasons-grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; margin-top: 14px; }}
  .season-card {{
    border: 1.5px solid rgba(255,255,255,0.16); border-radius: 20px; padding: 18px 18px;
    display: flex; align-items: center; justify-content: space-between; gap: 12px;
  }}
  .season-off {{ background: rgba(255,255,255,0.03); border-style: dashed; opacity: 0.62; }}
  .season-kicker {{ font-family: var(--font-mono); font-size: 11px; font-weight: 900; letter-spacing: 0.14em; }}
  .season-info h3 {{ font-family: var(--font-display); font-size: 26px; margin: 2px 0 6px; }}
  .season-meta, .season-proj {{ font-size: 13px; color: rgba(255,255,255,0.85); line-height: 1.45; }}
  .season-stat {{ margin-top: 6px; font-family: var(--font-mono); font-size: 11.5px; color: rgba(255,255,255,0.65); }}
  .season-tape-mini {{ width: 132px; flex-shrink: 0; }}
  .season-off-pill {{ font-family: var(--font-mono); font-size: 11px; font-weight: 800; padding: 5px 10px; border-radius: 999px; background: rgba(255,255,255,0.08); }}

  /* SLIDE 7: SPINNING VINYL CLOCK & 3AM CLUB */
  .slide-clock {{ background: #120824; border: 1px solid rgba(255,46,147,0.34); }}
  .clock-hero {{ display: grid; grid-template-columns: 200px 1fr; gap: 24px; align-items: center; margin-bottom: 18px; }}
  .cd-disc {{
    width: 184px; height: 184px; border-radius: 50%; margin: 0 auto; position: relative;
    background: conic-gradient(from 0deg, #00E5FF, #9D4EDD, #FF2E93, #1ED760, #00E5FF);
    display: flex; align-items: center; justify-content: center;
    box-shadow: 0 0 36px rgba(0,229,255,0.35);
    animation: spinReel 14s linear infinite;
  }}
  .cd-inner {{
    width: 120px; height: 120px; border-radius: 50%; background: #0B0D14;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    border: 4px solid rgba(255,255,255,0.22);
    animation: spinReel 14s linear infinite reverse;
  }}
  .cd-time-tape {{
    background: #EFECE3; color: #0B0B0B; font-family: var(--font-display); font-size: 24px;
    padding: 4px 12px; transform: rotate(-7deg); border-radius: 3px;
  }}
  .cd-sub {{ font-size: 10px; font-weight: 800; color: var(--cyan); margin-top: 6px; letter-spacing: 0.08em; }}
  .eq-chart {{ display: grid; grid-template-columns: repeat(24, minmax(0, 1fr)); gap: 4px; height: 96px; margin: 14px 0 18px; }}
  .eq-col {{ display: flex; flex-direction: column; align-items: center; height: 100%; }}
  .eq-track {{ flex: 1; width: 100%; display: flex; align-items: flex-end; }}
  .eq-bar {{ width: 100%; border-radius: 4px 4px 1px 1px; background: rgba(255,255,255,0.25); }}
  .eq-bar.night {{ background: var(--magenta); }}
  .eq-bar.peak {{ background: var(--yellow); box-shadow: 0 0 12px rgba(255,214,0,0.65); }}
  .eq-lbl {{ margin-top: 4px; font-size: 9.5px; font-family: var(--font-mono); color: rgba(255,255,255,0.6); height: 13px; }}
  .late-box {{ background: rgba(255,255,255,0.07); border-radius: 18px; padding: 16px 18px; }}
  .late-item {{ display: flex; gap: 14px; align-items: flex-start; padding: 9px 0; border-bottom: 1px solid rgba(255,255,255,0.09); }}
  .late-item:last-child {{ border-bottom: 0; padding-bottom: 0; }}
  .late-time {{ font-family: var(--font-display); font-size: 20px; color: var(--yellow); min-width: 66px; }}
  .late-meta {{ font-size: 11.5px; color: rgba(255,255,255,0.65); font-weight: 700; }}
  .late-snippet {{ font-size: 13.5px; line-height: 1.45; font-weight: 600; margin-top: 2px; }}

  /* SLIDE 8: CALENDAR BUSIEST DAY + 365 HEATMAP + REUNION B-SIDE */
  .slide-heat {{ background: #0A0B0E; border: 1px solid rgba(30,215,96,0.3); }}
  .cal-split {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; align-items: center; margin-bottom: 20px; }}
  .cal-grid {{ display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 6px; background: #13151B; padding: 14px; border-radius: 18px; }}
  .cal-cell {{
    aspect-ratio: 1; border-radius: 10px; background: rgba(255,255,255,0.04);
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    font-family: var(--font-mono); font-size: 12px; color: rgba(255,255,255,0.36); font-weight: 700;
  }}
  .cal-cell.empty {{ background: transparent; }}
  .cal-cell.focus {{
    background: linear-gradient(135deg, #00E5FF, #1ED760); color: #061319;
    box-shadow: 0 0 22px rgba(0,229,255,0.45); transform: scale(1.12); z-index: 2;
  }}
  .cal-cell.focus .cal-mon {{ font-size: 9px; font-weight: 900; }}
  .cal-cell.focus strong {{ font-family: var(--font-display); font-size: 18px; line-height: 1; }}
  .cal-cell.focus em {{ font-style: normal; font-size: 8px; font-weight: 900; }}
  .bday-big-num {{ font-family: var(--font-display); font-size: 52px; color: var(--yellow); line-height: 1; margin: 8px 0; }}
  .heatmap-scroll {{ background: #13151B; border-radius: 18px; padding: 16px; overflow-x: auto; }}
  .heatmap-svg {{ width: 100%; min-width: 660px; height: auto; display: block; }}

  /* SLIDE 9: CATCHPHRASES */
  .slide-words {{ background: var(--magenta); color: #0B0B0B; }}
  .slide-words .kicker {{ background: #0B0B0B; color: var(--yellow); }}
  .slide-words .section-lead {{ color: rgba(11,11,11,0.78); font-weight: 700; }}
  .sticker-wall {{ display: flex; flex-wrap: wrap; gap: 11px; margin: 18px 0 22px; }}
  .sticker-chip {{ background: #0B0B0B; color: #fff; font-weight: 900; border-radius: 999px; padding: 11px 20px; display: inline-flex; align-items: center; gap: 8px; box-shadow: 0 7px 0 rgba(11,11,11,0.22); }}
  .sticker-chip.lg {{ font-size: 20px; background: var(--yellow); color: #0B0B0B; }}
  .sticker-chip.md {{ font-size: 16px; }}
  .sticker-chip span {{ font-family: var(--font-mono); font-size: 13px; opacity: 0.78; }}
  .kw-cloud {{ display: flex; flex-wrap: wrap; gap: 8px; background: rgba(11,11,11,0.12); border-radius: 18px; padding: 16px; }}
  .kw-tag {{ background: rgba(255,255,255,0.92); color: #0B0B0B; font-weight: 800; font-size: 13.5px; padding: 6px 13px; border-radius: 10px; display: inline-flex; align-items: center; gap: 5px; }}
  .kw-tag small {{ font-family: var(--font-mono); font-size: 11px; opacity: 0.55; }}

  /* CHAPTER DIVIDER & 12 SPOTIFY MONTHLY CHAPTERS */
  .chapters-divider {{ text-align: center; padding: 18px 10px 2px; }}
  .chapters-divider h3 {{ font-family: var(--font-display); font-size: clamp(24px, 4vw, 38px); }}
  .chapters-divider p {{ color: rgba(255,255,255,0.62); font-size: 14px; margin-top: 6px; }}
  .month-slide {{ background: var(--m-bg, #181818); color: var(--m-fg, #fff); }}
  .month-empty {{ background: #14161B; color: #fff; border: 2px dashed rgba(255,255,255,0.18); min-height: 330px; }}
  .month-head-row {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 14px; flex-wrap: wrap; margin-bottom: 16px; }}
  .month-stamp-wrap {{ display: flex; align-items: center; gap: 16px; }}
  .month-big-num {{ font-family: var(--font-display); font-size: clamp(56px, 9vw, 88px); line-height: 0.85; letter-spacing: -0.05em; }}
  .muted-num {{ color: rgba(255,255,255,0.22); }}
  .month-en {{ font-family: var(--font-mono); font-size: 12px; font-weight: 800; letter-spacing: 0.14em; color: var(--m-muted, rgba(255,255,255,0.55)); }}
  .month-cn {{ font-size: 19px; font-weight: 900; margin-top: 2px; }}
  .month-badges {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
  .vibe-badge {{ background: var(--m-pill-bg, #fff); color: var(--m-pill-fg, #0B0B0B); font-size: 11.5px; font-weight: 900; letter-spacing: 0.08em; padding: 6px 13px; border-radius: 999px; }}
  .offline-badge {{ background: rgba(255,255,255,0.12); color: rgba(255,255,255,0.7); }}
  .delta-badge {{ background: var(--m-card, rgba(255,255,255,0.12)); color: var(--m-fg, #fff); font-size: 11.5px; font-weight: 900; padding: 6px 12px; border-radius: 999px; }}
  .peak-tag {{ background: #0B0B0B; color: #FFD600; }}
  .month-headline {{ font-family: var(--font-display); font-size: clamp(24px, 4.2vw, 40px); line-height: 1.12; letter-spacing: -0.02em; margin-bottom: 10px; }}
  .month-summary {{ font-size: 15.5px; line-height: 1.6; color: var(--m-muted, rgba(255,255,255,0.74)); max-width: 740px; font-weight: 600; }}
  .month-kpi-grid {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin-top: 20px; }}
  .mkpi {{ background: var(--m-card); border-radius: 16px; padding: 13px 15px; }}
  .mkpi span {{ display: block; font-size: 11px; font-weight: 800; color: var(--m-muted); }}
  .mkpi strong {{ display: block; font-family: var(--font-display); font-size: 25px; margin-top: 4px; }}
  .mkpi strong small {{ font-size: 13px; font-weight: 800; margin-left: 2px; }}
  .month-split-box {{ margin-top: 14px; background: var(--m-card); border-radius: 16px; padding: 13px 15px; }}
  .split-head {{ display: flex; justify-content: space-between; font-size: 12px; font-weight: 800; margin-bottom: 9px; gap: 8px; flex-wrap: wrap; }}
  .stack-bar {{ height: 11px; border-radius: 999px; overflow: hidden; display: flex; gap: 3px; background: rgba(0,0,0,0.18); }}
  .stack-seg {{ height: 100%; border-radius: 999px; }}
  .legend-row {{ display: flex; flex-wrap: wrap; gap: 11px; margin-top: 9px; font-size: 12px; font-weight: 800; }}
  .legend-chip {{ display: inline-flex; align-items: center; gap: 6px; }}
  .legend-chip i {{ width: 9px; height: 9px; border-radius: 50%; display: inline-block; }}
  .month-bottom-grid {{ display: grid; grid-template-columns: 0.9fr 1.1fr; gap: 12px; margin-top: 13px; }}
  .month-topics-box, .month-highlight-box {{ background: var(--m-card); border-radius: 16px; padding: 15px; }}
  .topic-pills {{ display: flex; flex-wrap: wrap; gap: 7px; }}
  .topic-pill {{ background: var(--m-pill-bg); color: var(--m-pill-fg); font-weight: 900; font-size: 12.5px; padding: 6px 12px; border-radius: 10px; }}
  .month-highlight-box p {{ font-size: 14px; line-height: 1.55; font-weight: 700; }}
  .offline-box {{ margin-top: 18px; background: rgba(255,255,255,0.05); border-radius: 16px; padding: 16px 18px; display: flex; gap: 14px; align-items: flex-start; }}
  .offline-icon {{ font-size: 26px; opacity: 0.6; }}
  .offline-box p {{ margin-top: 5px; font-size: 13px; color: rgba(255,255,255,0.65); line-height: 1.5; }}

  /* MIXTAPE STACKED SPINES */
  .slide-mixtape {{ background: radial-gradient(circle at 50% 0%, rgba(0,229,255,0.16), transparent 50%), #0A0C10; border: 1px solid rgba(255,255,255,0.10); }}
  .spines-wrap {{ display: flex; flex-direction: column; gap: 8px; margin-top: 14px; padding: 0 14px; }}
  .spine-row {{
    background: linear-gradient(90deg, rgba(255,255,255,0.12), rgba(255,255,255,0.05));
    border: 1px solid rgba(255,255,255,0.18); border-left: 7px solid var(--sp-col);
    border-radius: 10px; padding: 11px 16px; display: flex; align-items: center; gap: 14px;
    box-shadow: 0 6px 18px rgba(0,0,0,0.38);
  }}
  .spine-num {{ font-family: var(--font-mono); font-size: 15px; font-weight: 900; color: var(--sp-col); width: 28px; }}
  .spine-main {{ flex: 1; min-width: 0; }}
  .spine-main strong {{ display: block; font-size: 14.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .spine-main span {{ display: block; font-size: 11.5px; color: rgba(255,255,255,0.58); margin-top: 2px; }}
  .spine-tag {{ font-size: 11px; font-weight: 900; background: rgba(255,255,255,0.10); padding: 3px 9px; border-radius: 999px; white-space: nowrap; }}
  .spine-cnt {{ font-family: var(--font-mono); font-size: 12.5px; font-weight: 900; color: var(--yellow); min-width: 44px; text-align: right; }}

  /* PERSONALITY & FINALE CASSETTE POSTER */
  .slide-persona {{ background: #0C0E13; border: 2px solid var(--cyan); }}
  .slide-persona .kicker {{ background: var(--cyan); color: #0B0B0B; }}
  .persona-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 26px; align-items: center; }}
  .persona-code {{ font-family: var(--font-display); font-size: clamp(50px, 8vw, 82px); letter-spacing: 0.08em; color: var(--cyan); line-height: 0.95; }}
  .persona-cn {{ font-family: var(--font-display); font-size: clamp(26px, 4.2vw, 40px); margin-top: 8px; }}
  .persona-en {{ font-family: var(--font-mono); font-size: 12.5px; font-weight: 800; letter-spacing: 0.14em; color: var(--green); margin-top: 5px; }}
  .persona-desc {{ margin-top: 14px; font-size: 15px; line-height: 1.65; color: rgba(255,255,255,0.84); }}
  .axes-wrap {{ display: flex; flex-direction: column; gap: 13px; background: #161922; padding: 20px; border-radius: 20px; }}
  .axis-row {{ display: flex; align-items: center; gap: 13px; }}
  .axis-code {{ width: 38px; height: 38px; border-radius: 11px; background: var(--green); color: #0B0B0B; font-family: var(--font-display); font-size: 20px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }}
  .axis-body {{ flex: 1; }}
  .axis-top {{ display: flex; justify-content: space-between; font-size: 13px; margin-bottom: 5px; }}
  .axis-top span {{ font-family: var(--font-mono); color: rgba(255,255,255,0.68); font-size: 12px; }}
  .axis-bar {{ height: 9px; background: rgba(255,255,255,0.10); border-radius: 999px; overflow: hidden; }}
  .axis-fill {{ height: 100%; background: var(--cyan); border-radius: 999px; }}

  .slide-finale {{
    background: radial-gradient(circle at 50% 100%, var(--fin-glow, rgba(30,215,96,0.34)), transparent 58%), #0A0B0E;
    border: 1px solid rgba(255,255,255,0.12);
  }}
  .slide-finale[data-shell="cyan"] {{ --fin-glow: rgba(0,229,255,0.36); --poster-bg: #00E5FF; }}
  .slide-finale[data-shell="magenta"] {{ --fin-glow: rgba(255,46,147,0.38); --poster-bg: #FF2E93; }}
  .slide-finale[data-shell="green"] {{ --fin-glow: rgba(30,215,96,0.36); --poster-bg: #1ED760; }}
  .letter-box {{ background: rgba(255,255,255,0.05); border-left: 4px solid var(--green); border-radius: 0 16px 16px 0; padding: 16px 20px; margin: 12px 0 22px; font-size: 15px; line-height: 1.7; color: rgba(255,255,255,0.88); }}
  .finale-cassette-wrap {{ max-width: 440px; margin: 0 auto 14px; }}
  .shell-dots {{ display: flex; justify-content: center; gap: 10px; margin-bottom: 20px; }}
  .shell-dot {{ width: 22px; height: 22px; border-radius: 50%; border: 2px solid #fff; cursor: pointer; opacity: 0.65; transition: transform 0.15s, opacity 0.15s; }}
  .shell-dot.active, .shell-dot:hover {{ opacity: 1; transform: scale(1.18); }}
  .share-poster {{
    background: var(--poster-bg, #1ED760); color: #0B0B0B; border-radius: 22px; padding: 24px 26px 20px;
    max-width: 560px; margin: 0 auto; box-shadow: 0 20px 54px rgba(0,0,0,0.45);
  }}
  .poster-top {{ display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 14px; }}
  .poster-top strong {{ font-family: var(--font-display); font-size: 26px; letter-spacing: -0.03em; }}
  .poster-top span {{ font-family: var(--font-mono); font-size: 12px; font-weight: 900; background: #0B0B0B; color: #fff; padding: 4px 11px; border-radius: 999px; }}
  .poster-cols {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
  .poster-col h4 {{ font-size: 11px; font-weight: 900; letter-spacing: 0.12em; opacity: 0.72; margin-bottom: 8px; }}
  .poster-col ol {{ list-style: none; display: flex; flex-direction: column; gap: 6px; }}
  .poster-col li {{ display: flex; align-items: baseline; gap: 7px; font-size: 13.5px; font-weight: 800; }}
  .poster-col li span {{ font-family: var(--font-mono); font-size: 11.5px; opacity: 0.65; }}
  .poster-col li em {{ margin-left: auto; font-style: normal; font-family: var(--font-mono); font-size: 11.5px; opacity: 0.72; }}
  .poster-stats {{ margin-top: 16px; padding-top: 14px; border-top: 2px solid rgba(11,11,11,0.18); display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }}
  .poster-stats div span {{ display: block; font-size: 11px; font-weight: 800; opacity: 0.72; }}
  .poster-stats div strong {{ display: block; font-family: var(--font-display); font-size: 21px; margin-top: 2px; }}
  .poster-foot {{ margin-top: 14px; display: flex; justify-content: space-between; font-size: 11.5px; font-weight: 900; }}

  /* STORY MODE */
  body.story-mode {{ overflow: hidden; height: 100vh; }}
  body.story-mode .topbar, body.story-mode .chapters-divider {{ display: none; }}
  body.story-mode .deck {{ max-width: 100%; height: 100vh; padding: 0; gap: 0; align-items: center; justify-content: center; background: #050608; }}
  body.story-mode .slide {{ display: none; width: min(92vw, 880px); max-height: 86vh; overflow-y: auto; min-height: min(76vh, 620px); animation: storyPop 0.34s cubic-bezier(0.2, 0.9, 0.2, 1); }}
  body.story-mode .slide.story-active {{ display: flex; }}
  @keyframes storyPop {{ from {{ opacity: 0; transform: translateY(16px) scale(0.985); }} to {{ opacity: 1; transform: translateY(0) scale(1); }} }}
  .story-hud {{ display: none; position: fixed; inset: 0; pointer-events: none; z-index: 120; flex-direction: column; justify-content: space-between; padding: 14px 18px; }}
  body.story-mode .story-hud {{ display: flex; }}
  .story-bars {{ display: flex; gap: 4px; width: min(92vw, 880px); margin: 0 auto; pointer-events: auto; }}
  .story-seg {{ flex: 1; height: 4px; border-radius: 999px; background: rgba(255,255,255,0.22); cursor: pointer; }}
  .story-seg.done {{ background: rgba(255,255,255,0.85); }}
  .story-seg.current {{ background: var(--cyan); }}
  .story-controls {{ width: min(92vw, 880px); margin: 0 auto; display: flex; justify-content: space-between; align-items: center; pointer-events: auto; }}
  .story-btn {{ background: rgba(255,255,255,0.14); backdrop-filter: blur(10px); color: #fff; border: 1px solid rgba(255,255,255,0.2); border-radius: 999px; padding: 8px 16px; font-size: 13px; font-weight: 800; cursor: pointer; }}
  .story-btn:hover {{ background: var(--cyan); color: #061319; border-color: var(--cyan); }}
  .story-counter {{ font-family: var(--font-mono); font-size: 12px; font-weight: 800; color: rgba(255,255,255,0.72); }}

  /* SINGLE CARD EXPORT MODE (?card=<id>) — auto-hides intro theater & fits 3:4 / 9:16 cleanly */
  body.export-card-mode {{ background: #08090C; overflow: hidden; }}
  body.export-card-mode .intro-theater,
  body.export-card-mode .topbar,
  body.export-card-mode .story-hud,
  body.export-card-mode .chapters-divider,
  body.export-card-mode .cover-cta-row,
  body.export-card-mode .shell-dots,
  body.export-card-mode .flip-btn,
  body.export-card-mode .slide {{ display: none !important; }}
  body.export-card-mode .deck {{ max-width: 100%; padding: 0; margin: 0; }}
  body.export-card-mode .slide.export-target {{
    display: flex !important; width: 100vw; height: 100vh; min-height: 100vh; max-height: 100vh;
    border-radius: 0; box-shadow: none; padding: 26px 24px; overflow: hidden;
  }}
  body.export-card-mode .cover-grid {{ grid-template-columns: 1fr; gap: 14px; }}
  body.export-card-mode .cover-tapes {{ min-height: 170px; }}
  body.export-card-mode .cover-tape-a {{ width: 72%; }}
  body.export-card-mode .cover-tape-b {{ width: 58%; right: 6px; bottom: -10px; }}
  body.export-card-mode .cover-year {{ font-size: 74px; }}
  body.export-card-mode .cover-wrapped {{ font-size: 38px; }}
  body.export-card-mode .cover-sub {{ font-size: 13.5px; margin-top: 10px; }}
  body.export-card-mode .bside-wrap {{ margin: 14px -24px -26px; }}
  body.export-card-mode .bside-panel {{ padding: 14px 24px 18px; }}
  body.export-card-mode .heatmap-svg {{ min-width: 0; width: 100%; }}
  body.export-card-mode .heatmap-scroll {{ padding: 10px 12px; }}
  body.export-card-mode .cal-split {{ gap: 12px; margin-bottom: 12px; }}
  body.export-card-mode .cal-grid {{ padding: 10px; gap: 4px; }}
  body.export-card-mode .bday-big-num {{ font-size: 38px; margin: 4px 0; }}
  body.export-card-mode .month-big-num {{ font-size: 54px; }}
  body.export-card-mode .month-head-row {{ margin-bottom: 8px; }}
  body.export-card-mode .month-headline {{ font-size: 23px; margin-bottom: 6px; }}
  body.export-card-mode .month-summary {{ font-size: 12.5px; line-height: 1.46; }}
  body.export-card-mode .month-kpi-grid {{ grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 7px; margin-top: 10px; }}
  body.export-card-mode .mkpi {{ padding: 9px 9px; border-radius: 11px; }}
  body.export-card-mode .mkpi strong {{ font-size: 17px; }}
  body.export-card-mode .month-split-box {{ margin-top: 9px; padding: 9px 11px; border-radius: 11px; }}
  body.export-card-mode .legend-row {{ margin-top: 5px; gap: 7px; font-size: 10.5px; }}
  body.export-card-mode .month-bottom-grid {{ grid-template-columns: 1fr; gap: 8px; margin-top: 9px; }}
  body.export-card-mode .month-topics-box, body.export-card-mode .month-highlight-box {{ padding: 10px 12px; border-radius: 11px; }}
  body.export-card-mode .month-highlight-box p {{ font-size: 12px; line-height: 1.42; }}
  body.export-card-mode .topic-pill {{ font-size: 11px; padding: 4px 9px; }}
  body.export-card-mode .seasons-grid {{ grid-template-columns: 1fr; gap: 8px; margin-top: 8px; }}
  body.export-card-mode .season-card {{ padding: 11px 14px; }}
  body.export-card-mode .season-info h3 {{ font-size: 19px; margin: 0 0 3px; }}
  body.export-card-mode .season-tape-mini {{ width: 92px; }}
  body.export-card-mode .echo-list {{ gap: 4px; margin-top: 8px; }}
  body.export-card-mode .echo-bar {{ height: 22px; }}
  body.export-card-mode .echo-dot {{ width: 18px; height: 18px; font-size: 8px; }}
  body.export-card-mode .echo-lbl {{ font-size: 11px; }}
  body.export-card-mode .enamel-pin {{ width: 58px; height: 58px; font-size: 12px; }}
  body.export-card-mode .section-h2 {{ font-size: 25px; margin-bottom: 5px; }}
  body.export-card-mode .section-lead {{ font-size: 12.5px; margin-bottom: 10px; }}
  body.export-card-mode .letter-box {{ display: none; }}
  body.export-card-mode .finale-cassette-wrap {{ max-width: 280px; margin: 4px auto 12px; }}
  body.export-card-mode .share-poster {{ padding: 15px 17px 13px; border-radius: 16px; max-width: 100%; }}
  body.export-card-mode .poster-top {{ margin-bottom: 8px; }}
  body.export-card-mode .poster-top strong {{ font-size: 20px; }}
  body.export-card-mode .poster-col li {{ font-size: 11.5px; }}
  body.export-card-mode .poster-stats {{ margin-top: 10px; padding-top: 9px; }}
  body.export-card-mode .poster-stats div strong {{ font-size: 17px; }}

  @media (max-width: 760px) {{
    .slide {{ padding: 26px 20px; min-height: auto; border-radius: 22px; }}
    .bside-wrap {{ margin: 20px -20px -26px; }}
    .bside-panel {{ padding: 20px 20px 26px; }}
    .cover-grid, .seasons-grid, .clock-hero, .cal-split, .month-bottom-grid, .persona-grid, .poster-cols {{ grid-template-columns: 1fr; }}
    .ledger-grid, .month-kpi-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
    .pct-trio {{ grid-template-columns: 1fr; }}
  }}
  @media (prefers-reduced-motion: reduce) {{
    .spin-reel, .reel-spin, .coin-badge, .hang-note, .cd-disc, .cd-inner {{ animation: none !important; }}
  }}
</style>
</head>
<body>
  <!-- ==================== INTRO THEATER (0%->100% Tape Record + Physics Drop!) ==================== -->
  <div class="intro-theater" id="introTheater" aria-label="年度报告开场录制动画">
    <button class="intro-skip" id="btnSkipIntro" type="button">跳过 ✕</button>
    <div class="intro-loader" id="introLoader">
      <div class="dual-reels"><div class="spin-reel"></div><div class="spin-reel"></div></div>
      <div class="intro-rec-text">年度 AI 档案录制中 <span class="intro-pct" id="introPct">0%</span></div>
    </div>
    <div class="intro-stage" id="introStage">
      <div class="intro-head">
        <div class="big-yr">{esc(year)}</div>
        <div class="big-sub">年度 AI 对话报告</div>
        <div class="ab-tag">✦ 我的 AI · AB 面 ✦</div>
      </div>
      <div class="drop-arena">
        <div class="drop-item drop-pin pin-lime" style="--x:-135px;--y:96px;--r0:-45deg;--r1:-14deg;--dd:0.05s">
          <span>WRAPPED</span><strong>@{esc(year)}</strong>
        </div>
        <div class="drop-item drop-cassette-b" style="--x:72px;--y:86px;--r0:32deg;--r1:9deg;--dd:0.16s">
          {cassette_svg("B", "HIDDEN TRACKS", f"{t['active_months']}/12 MONTHS", shell_color="#2A2F3B", label_bg="#181B22", label_fg="#E5E7EB", accent="#D4FF00")}
        </div>
        <div class="drop-item drop-pin pin-cyan" style="--x:-110px;--y:62px;--r0:-35deg;--r1:-8deg;--dd:0.28s">
          <span>AI YOUTH</span><strong>@{esc(uname[:10])}</strong>
        </div>
        <div class="drop-item drop-cassette-a" style="--x:-14px;--y:-36px;--r0:-26deg;--r1:-8deg;--dd:0.40s">
          {cassette_svg("A", f"{year} AI MIX", f"{fmt_num(t['total_messages'])} MSGS · {top_app_1}", shell_color="#00D8FF", label_bg="#F3F7FA", label_fg="#091319", accent="#1ED760")}
        </div>
        <div class="drop-item drop-pin pin-pink" style="--x:148px;--y:-68px;--r0:40deg;--r1:14deg;--dd:0.52s">
          <span>TOP 1</span><strong>{esc(top_app_1[:10])}</strong>
        </div>
      </div>
      <div class="intro-ctas">
        <button class="intro-btn-cyan" id="btnIntroStory" type="button">点击进入（故事模式）</button>
        <button class="intro-btn-white" id="btnIntroScroll" type="button">直接看结果（1–12月）</button>
      </div>
    </div>
  </div>

  <!-- ==================== STICKY TOP NAV ==================== -->
  <header class="topbar">
    <a class="brand-pill" href="#cover"><span class="brand-dot"></span>{esc(year)} AI WRAPPED</a>
    <nav class="month-nav" aria-label="快速跳转">
      <a href="#opening" class="m-nav-pill active-m">AB面</a>
      <a href="#month-echo" class="m-nav-pill active-m">回响</a>
      {"".join(month_nav_links)}
      <a href="#finale" class="m-nav-pill active-m">磁带卡</a>
    </nav>
    <div class="nav-actions">
      <button class="replay-btn" id="btnReplayIntro" type="button" title="重看磁带录制与掉落开场动画">↻ 开场秀</button>
      <div class="mode-switch" role="group" aria-label="视图切换">
        <button class="mode-btn active" id="btnScrollMode" type="button">☰ 全景</button>
        <button class="mode-btn" id="btnStoryMode" type="button">▶ 故事</button>
      </div>
    </div>
  </header>

  <div class="story-hud" id="storyHud">
    <div class="story-bars" id="storyBars"></div>
    <div class="story-controls">
      <button class="story-btn" id="btnExitStory" type="button">✕ 返回全景</button>
      <div class="story-counter" id="storyCounter">1 / 24</div>
      <div style="display:flex;gap:8px;">
        <button class="story-btn" id="btnPrevSlide" type="button">← 上一页</button>
        <button class="story-btn" id="btnNextSlide" type="button">下一页 →</button>
      </div>
    </div>
  </div>

  <main class="deck" id="deck">
    <!-- SLIDE 1: COVER -->
    <section class="slide slide-cover" id="cover" data-slide-id="cover" data-slide-label="封面">
      {svg_motif("waves", "#1ED760")}
      <div class="slide-inner cover-grid">
        <div>
          <div class="kicker" style="background:rgba(0,229,255,0.16);color:#00E5FF;">✦ 我的 AI · AB 面 · 12个月档案</div>
          <div class="cover-year">{esc(year)}</div>
          <div class="cover-wrapped">AI WRAPPED</div>
          <div class="cover-sticker">@{esc(uname)} · 跨平台全量总结</div>
          <p class="cover-sub">{esc(editorial.get("hero_subtitle"))}</p>
          <div class="cover-meta">
            <span class="meta-chip">✦ {t["ai_apps_used"]} 款 AI</span>
            <span class="meta-chip">✦ {t["active_days"]} 活跃天</span>
            <span class="meta-chip">✦ {t["active_months"]}/12 月点亮</span>
            <span class="meta-chip">✦ {esc(pers["code"])}</span>
          </div>
          <div class="cover-cta-row">
            <button class="cta-primary" id="btnStartStory" type="button">▶ 开启故事卡片</button>
            <a class="cta-ghost" href="#month-echo">↓ 看 1–12 月逐月回响</a>
          </div>
        </div>
        <div class="cover-tapes">
          <div class="cover-tape-a">{cassette_svg("A", f"{year} AI MIX", f"TOP · {top_app_1}", shell_color="#00D8FF", accent="#1ED760")}</div>
          <div class="cover-tape-b">{cassette_svg("B", "SIDE B · SECRETS", f"@{uname}", shell_color="#272B36", label_bg="#171A21", label_fg="#E5E7EB", accent="#FF2E93", spin=False)}</div>
        </div>
      </div>
    </section>

    <!-- SLIDE 2: 3D SIDE A / SIDE B FLIP CASSETTE -->
    <section class="slide vinyl-bg slide-opening" id="opening" data-slide-id="opening" data-slide-label="开场AB面">
      <div class="slide-inner">
        <div class="opening-head" id="openingHeading"><span>{esc(year)}</span> 开场第一问</div>
        <div class="opening-date" id="openingDateLine">{esc(op_date_line)}</div>

        <div class="flip-scene" id="flipScene" title="点击翻转磁带，查看 B 面">
          <div class="flip-card" id="flipCard">
            <div class="flip-face flip-front">
              {cassette_svg("A", op_title, f"{opening.get('date', year)} · {op_app}", shell_color="#00D8FF", label_bg="#F4F7FA", label_fg="#091319", accent="#FFD600")}
            </div>
            <div class="flip-face flip-back">
              {cassette_svg("B", obs_name, f"FIRST OBSESSION · {obsession.get('app', op_app)}", shell_color="#8B5CF6", label_bg="#F5F3FF", label_fg="#1E1033", accent="#FF2E93")}
            </div>
          </div>
        </div>

        <div class="opening-quote" id="openingQuote">「{esc(op_snippet[:68])}」</div>
        <div class="opening-sub" id="openingSub">{esc(op_app)} · SIDE A 开场记忆</div>
        <button class="flip-btn" id="btnFlipTape" type="button">↻ 翻转磁带 · 查看 B 面「今年第一个偏爱」</button>
      </div>
    </section>

    <!-- SLIDE 3: LEDGER BIG NUMBERS + FLOATING COINS + TORN B-SIDE -->
    <section class="slide slide-numbers" id="numbers" data-slide-id="numbers" data-slide-label="总览数据">
      <div class="slide-inner">
        <div class="coin-wall">{float_badges_html}</div>
        <h2 class="section-h2">AI 全程在场</h2>
        <p class="section-lead">总有几个趁手的搭档，陪你把脑洞一次次落成现实{subagent_note}</p>
        <div class="ledger-grid">
          <div class="ledger-item"><span>全年活跃</span><strong>{t["active_days"]}<small>天</small></strong></div>
          <div class="ledger-item"><span>对话段数</span><strong>{fmt_num(t["sessions"])}<small>段</small></strong></div>
          <div class="ledger-item"><span>消息总量</span><strong>{fmt_num(t["total_messages"])}<small>条</small></strong></div>
          <div class="ledger-item"><span>累计吞吐</span><strong>{fmt_chars_cn(t["total_chars"])}</strong></div>
        </div>
        <div class="bside-wrap">
          {TORN_EDGE_SVG}
          <div class="bside-panel">
            <span class="bside-badge">SIDE B · 你的对话结构</span>
            <div class="pct-trio">
              <div><div class="pct-big">{round((top_apps[0]['share'] if top_apps else 1)*100, 1)}%</div><div class="pct-lbl">交给头号主力 · {esc(top_app_1)}</div></div>
              <div><div class="pct-big">{t["ai_apps_used"]} 款</div><div class="pct-lbl">全年跨平台调动 AI 软件</div></div>
              <div><div class="pct-big">{t["models_used"]} 个</div><div class="pct-lbl">累计体验不同底层模型</div></div>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- SLIDE 4: HANGING TORN NOTES TOP3 + TOP5 SQUAD + RISING B-SIDE -->
    <section class="slide slide-apps" id="apps" data-slide-id="apps" data-slide-label="AI 阵营">
      <div class="slide-inner">
        <div class="kicker" style="background:var(--lime);color:#0B0B0B;">YOUR TOP AI SQUAD · 年度阵营</div>
        <div class="hang-stage">{hanging_notes_html}</div>
        <h2 class="section-h2">年度 AI 搭档榜</h2>
        <p class="section-lead">{esc(editorial.get("apps_commentary"))}</p>
        <div class="rank-list">{"".join(app_rows_html)}</div>
        {f'<div class="model-strip">{model_pills_html}</div>' if model_pills_html else ''}
        <div class="bside-wrap">
          {TORN_EDGE_SVG}
          <div class="bside-panel">
            <span class="bside-badge">SIDE B · 有一种搭档，用着用着成了偏爱</span>
            <div><div class="taped-card">{esc(rising_title)}</div></div>
            <p style="font-size:14.5px;color:rgba(255,255,255,0.84);line-height:1.6;">{esc(rising_copy)}</p>
          </div>
        </div>
      </div>
    </section>

    <!-- SLIDE 5: 01–12 MONTH ECHO BARS + HIDDEN COMPANION B-SIDE -->
    <section class="slide slide-echo" id="month-echo" data-slide-id="month-echo" data-slide-label="月份回响">
      <div class="slide-inner">
        <div class="kicker" style="background:var(--cyan);color:#061319;">MONTH BY MONTH ECHO · 月份里的回响</div>
        <h2 class="section-h2">12 个月的声音长短</h2>
        <p class="section-lead">长短记录每月对话体量，点击任意月份直接跳转当月 Spotify 撞色章节</p>
        <div class="echo-list">{"".join(month_echo_rows)}</div>
        <div class="bside-wrap">
          {TORN_EDGE_SVG}
          <div class="bside-panel">
            <span class="bside-badge">SIDE B · 月度主角轮流登场，但 TA 一直藏在名单之外</span>
            <div class="hidden-row">
              <div class="enamel-pin">{esc(hid_name[:12])}</div>
              <div style="flex:1;min-width:220px;">
                <strong style="font-size:20px;display:block;margin-bottom:4px;">隐藏常客 · {esc(hid_name)}</strong>
                <p style="font-size:14px;color:rgba(255,255,255,0.82);line-height:1.55;">{esc(hid_copy)}</p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- SLIDE 6: FOUR SEASONS CASSETTES -->
    <section class="slide slide-seasons" id="seasons" data-slide-id="seasons" data-slide-label="四季磁带">
      <div class="slide-inner">
        <div class="kicker" style="background:var(--yellow);color:#0B0B0B;">FOUR SEASONS · 四季里的偏爱</div>
        <h2 class="section-h2">有些项目一打开，就想起那个季节</h2>
        <p class="section-lead">按春夏秋冬封存的 4 盘透明磁带，记录你这一年的重心迁徙</p>
        <div class="seasons-grid">{"".join(seasons_html)}</div>
      </div>
    </section>

    <!-- SLIDE 7: SPINNING VINYL CLOCK & 3AM CLUB -->
    <section class="slide slide-clock" id="clock" data-slide-id="clock" data-slide-label="时刻光盘">
      <div class="slide-inner">
        <div class="kicker" style="background:var(--magenta);color:#0B0B0B;">LISTENING CLOCK · 你的高频时刻</div>
        <div class="clock-hero">
          <div class="cd-disc">
            <div class="cd-inner">
              <div class="cd-time-tape">{clock["peak_hour"]:02d}:00</div>
              <div class="cd-sub">{esc(clock["peak_weekday"])}最猛</div>
            </div>
          </div>
          <div>
            <h2 class="section-h2">每天 {clock["peak_hour"]:02d}:00 是你的灵感爆发点</h2>
            <p class="section-lead" style="margin-bottom:0;">{esc(editorial.get("clock_commentary"))}</p>
          </div>
        </div>
        {hourly_bars}
        <div class="late-box">
          <div class="box-kicker">🌙 深夜高光时刻 (00:00–05:30 · 共 {clock["late_night_total"]} 条)</div>
          {"".join(late_cards_html)}
        </div>
      </div>
    </section>

    <!-- SLIDE 8: CALENDAR BUSIEST DAY + 365 HEATMAP + REUNION B-SIDE -->
    <section class="slide slide-heat" id="heatmap" data-slide-id="heatmap" data-slide-label="爆肝日历">
      <div class="slide-inner">
        <div class="kicker" style="background:var(--orange);color:#0B0B0B;">SPECIAL DAY &amp; STREAK · 这天的独家回忆</div>
        <div class="cal-split">
          <div>
            <h2 class="section-h2">年度爆肝日</h2>
            <div class="bday-big-num">{fmt_num(bday["messages"])} 条</div>
            <p style="font-size:14.5px;color:rgba(255,255,255,0.82);line-height:1.6;">
              <strong>{esc(bday["date"] or "—")}</strong>，你和 {esc(bday["top_app"] or "AI")} 单日连刷 {bday["sessions"]} 段对话；<br/>
              全年最长连续打卡 <strong>{streak["days"]} 天</strong>（{esc(streak["start"])} → {esc(streak["end"])}）。
            </p>
          </div>
          <div>{cal_html}</div>
        </div>
        <div class="heatmap-scroll">{heatmap_svg}</div>
        <div class="bside-wrap">
          {TORN_EDGE_SVG}
          <div class="bside-panel">
            <span class="bside-badge">SIDE B · 久别重逢的灵感</span>
            <p style="font-size:14.5px;color:rgba(255,255,255,0.86);line-height:1.6;">{esc(reun_copy)}</p>
          </div>
        </div>
      </div>
    </section>

    <!-- SLIDE 9: CATCHPHRASES -->
    <section class="slide slide-words" id="words" data-slide-id="words" data-slide-label="口头禅">
      {svg_motif("checker", "#0B0B0B")}
      <div class="slide-inner">
        <div class="kicker">AUDIO AURA · 你的 AI 口头禅</div>
        <h2 class="section-h2">今年你对 AI 说得最多的话</h2>
        <p class="section-lead">{esc(editorial.get("catchphrase_commentary"))}</p>
        <div class="sticker-wall">{"".join(cp_html)}</div>
        <div class="box-kicker" style="color:#0B0B0B;">年度高频词云</div>
        <div class="kw-cloud">{kw_html or '<span class="kw-tag">持续探索</span>'}</div>
      </div>
    </section>

    <div class="chapters-divider">
      <h3>12 个月逐月档案 · SPOTIFY CHAPTERS</h3>
      <p>01 月到 12 月，每一个月都是独一无二的高对比霓虹撞色海报</p>
    </div>

    <!-- SLIDES 10..21: 12 MONTHS -->
    {"".join(month_sections_html)}

    <!-- SLIDE 22: STACKED MIXTAPE SPINES -->
    <section class="slide slide-mixtape" id="mixtape" data-slide-id="mixtape" data-slide-label="年度磁带单">
      <div class="slide-inner">
        <div class="kicker" style="background:var(--green);color:#0B0B0B;">{esc(year)} MIXTAPE · 年度名场面磁带单</div>
        <h2 class="section-h2">把这一年的硬核深聊再听一遍</h2>
        <p class="section-lead">按深度与热力封存的年度 Top {len(mixtape[:8])} 磁带脊条</p>
        <div class="spines-wrap">{"".join(mixtape_html) or '<div class="spine-row"><strong>持续探索中</strong></div>'}</div>
      </div>
    </section>

    <!-- SLIDE 23: 4-AXIS AI PERSONALITY -->
    <section class="slide slide-persona" id="persona" data-slide-id="persona" data-slide-label="AI 人格">
      {svg_motif("rings", "#00E5FF")}
      <div class="slide-inner">
        <div class="kicker">YOUR AI PERSONALITY · 4维年度人格</div>
        <div class="persona-grid">
          <div>
            <div class="persona-code">{esc(pers["code"])}</div>
            <div class="persona-cn">{esc(pers["title_cn"])}</div>
            <div class="persona-en">{esc(pers["title_en"])}</div>
            <p class="persona-desc">{esc(editorial.get("personality_verdict") or pers["tagline"])}</p>
          </div>
          <div class="axes-wrap">{"".join(axes_html)}</div>
        </div>
      </div>
    </section>

    <!-- SLIDE 24: FINALE CASSETTE + SHAREABLE SPOTIFY POSTER -->
    <section class="slide slide-finale" id="finale" data-slide-id="finale" data-slide-label="总结磁带卡" data-shell="green">
      <div class="slide-inner">
        <div class="kicker" style="background:var(--yellow);color:#0B0B0B;">THAT'S A WRAP · @{esc(uname)} 年度总结卡</div>
        <h2 class="section-h2">致 {esc(year)} 年的 @{esc(uname)}</h2>
        <div class="letter-box">{esc(editorial.get("year_end_letter"))}</div>

        <div class="finale-cassette-wrap" id="finaleCassetteWrap">
          {cassette_svg("A", pers["title_cn"], f"{pers['code']} · {year} AI WRAPPED", shell_color="#1ED760", label_bg="#F4FBF6", label_fg="#09150E", accent="#FF2E93")}
        </div>
        <div class="shell-dots" aria-label="切换磁带外壳配色">
          <button class="shell-dot active" data-shell="green" data-hex="#1ED760" style="background:#1ED760" title="Spotify 酸绿"></button>
          <button class="shell-dot" data-shell="cyan" data-hex="#00E5FF" style="background:#00E5FF" title="酷狗电光青"></button>
          <button class="shell-dot" data-shell="magenta" data-hex="#FF2E93" style="background:#FF2E93" title="摇滚洋红"></button>
        </div>

        <div class="share-poster" id="summary-poster">
          <div class="poster-top"><strong>{esc(year)} AI WRAPPED</strong><span>@{esc(uname)}</span></div>
          <div class="poster-cols">
            <div class="poster-col"><h4>TOP AI APPS</h4><ol>{poster_apps}</ol></div>
            <div class="poster-col"><h4>TOP TOPICS</h4><ol>{poster_topics}</ol></div>
          </div>
          <div class="poster-stats">
            <div><span>总消息数</span><strong>{fmt_num(t["total_messages"])}</strong></div>
            <div><span>活跃天数</span><strong>{t["active_days"]} 天</strong></div>
            <div><span>峰值月份</span><strong>{esc(peak_m_cn)}</strong></div>
          </div>
          <div class="poster-foot"><span>人格 · {esc(pers["code"])} {esc(pers["title_cn"])}</span><span>AI-WRAPPED v2</span></div>
        </div>
      </div>
    </section>
  </main>

<script>
(() => {{
  const slides = Array.from(document.querySelectorAll('.slide'));
  const params = new URLSearchParams(window.location.search);
  const cardParam = params.get('card');

  // 1. Intro Theater (0% -> 100% cassette spin + physics gravity drop)
  const theater = document.getElementById('introTheater');
  const loader = document.getElementById('introLoader');
  const stage = document.getElementById('introStage');
  const pctEl = document.getElementById('introPct');
  let introTimer = null;

  function closeIntro(goStory) {{
    clearInterval(introTimer);
    theater.classList.add('hidden');
    if (goStory) {{ curIdx = 1; setMode(true); }}
  }}
  function playIntro() {{
    clearInterval(introTimer);
    theater.classList.remove('hidden');
    loader.classList.remove('done');
    stage.classList.remove('show');
    // Re-trigger drop animations cleanly
    stage.querySelectorAll('.drop-item').forEach(el => {{ el.style.animation = 'none'; void el.offsetWidth; el.style.animation = ''; }});
    let p = 0;
    pctEl.textContent = '0%';
    introTimer = setInterval(() => {{
      p += Math.floor(Math.random() * 14) + 7;
      if (p >= 100) {{
        p = 100;
        pctEl.textContent = '100%';
        clearInterval(introTimer);
        setTimeout(() => {{
          loader.classList.add('done');
          stage.classList.add('show');
        }}, 220);
      }} else {{
        pctEl.textContent = p + '%';
      }}
    }}, 85);
  }}

  document.getElementById('btnSkipIntro').addEventListener('click', () => closeIntro(false));
  document.getElementById('btnIntroScroll').addEventListener('click', () => closeIntro(false));
  document.getElementById('btnIntroStory').addEventListener('click', () => closeIntro(true));
  document.getElementById('btnReplayIntro').addEventListener('click', () => playIntro());

  // 2. 3D Side A / Side B Cassette Flip
  const flipCard = document.getElementById('flipCard');
  const btnFlip = document.getElementById('btnFlipTape');
  const opHead = document.getElementById('openingHeading');
  const opDate = document.getElementById('openingDateLine');
  const opQuote = document.getElementById('openingQuote');
  const opSub = document.getElementById('openingSub');
  const sideA = {{
    head: '<span>{esc(year)}</span> 开场第一问',
    date: {json.dumps(op_date_line, ensure_ascii=False)},
    quote: {json.dumps("「" + op_snippet[:68] + "」", ensure_ascii=False)},
    sub: {json.dumps(op_app + " · SIDE A 开场记忆", ensure_ascii=False)},
    btn: '↻ 翻转磁带 · 查看 B 面「今年第一个偏爱」'
  }};
  const sideB = {{
    head: '<span>{esc(year)}</span> 第一个偏爱',
    date: {json.dumps(obs_meta, ensure_ascii=False)},
    quote: {json.dumps("《" + obs_name + "》", ensure_ascii=False)},
    sub: 'SIDE B · 最早让你反复回头深聊的方向',
    btn: '↻ 翻回 A 面 · 看「开场第一问」'
  }};
  function toggleFlip() {{
    const isB = flipCard.classList.toggle('flipped');
    const d = isB ? sideB : sideA;
    opHead.innerHTML = d.head;
    opDate.textContent = d.date;
    opQuote.textContent = d.quote;
    opSub.textContent = d.sub;
    btnFlip.textContent = d.btn;
  }}
  document.getElementById('flipScene').addEventListener('click', toggleFlip);
  btnFlip.addEventListener('click', toggleFlip);

  // 3. Finale Cassette Shell Color Switcher
  const finaleSec = document.getElementById('finale');
  document.querySelectorAll('.shell-dot').forEach(dot => {{
    dot.addEventListener('click', () => {{
      document.querySelectorAll('.shell-dot').forEach(d => d.classList.remove('active'));
      dot.classList.add('active');
      finaleSec.dataset.shell = dot.dataset.shell;
      const hex = dot.dataset.hex;
      finaleSec.querySelectorAll('#finaleCassetteWrap stop').forEach((st, idx) => {{
        if (idx < 2) st.setAttribute('stop-color', hex);
      }});
      const win = finaleSec.querySelector('#finaleCassetteWrap rect[rx="33"]');
      if (win) win.setAttribute('fill', hex);
    }});
  }});

  // 4. Story Mode Deck Controller
  const btnScroll = document.getElementById('btnScrollMode');
  const btnStory = document.getElementById('btnStoryMode');
  const barsEl = document.getElementById('storyBars');
  const counterEl = document.getElementById('storyCounter');
  let curIdx = 0;

  slides.forEach((s, i) => {{
    const seg = document.createElement('div');
    seg.className = 'story-seg';
    seg.title = s.dataset.slideLabel || ('Slide ' + (i + 1));
    seg.addEventListener('click', () => showSlide(i));
    barsEl.appendChild(seg);
  }});
  const segs = Array.from(barsEl.children);

  function showSlide(i) {{
    curIdx = Math.max(0, Math.min(slides.length - 1, i));
    slides.forEach((s, idx) => s.classList.toggle('story-active', idx === curIdx));
    segs.forEach((seg, idx) => {{
      seg.classList.toggle('done', idx < curIdx);
      seg.classList.toggle('current', idx === curIdx);
    }});
    counterEl.textContent = (curIdx + 1) + ' / ' + slides.length + ' · ' + (slides[curIdx].dataset.slideLabel || '');
  }}
  function setMode(story) {{
    document.body.classList.toggle('story-mode', story);
    btnStory.classList.toggle('active', story);
    btnScroll.classList.toggle('active', !story);
    if (story) showSlide(curIdx);
  }}

  btnStory.addEventListener('click', () => setMode(true));
  document.getElementById('btnStartStory').addEventListener('click', () => {{ curIdx = 0; setMode(true); }});
  btnScroll.addEventListener('click', () => setMode(false));
  document.getElementById('btnExitStory').addEventListener('click', () => setMode(false));
  document.getElementById('btnPrevSlide').addEventListener('click', () => showSlide(curIdx - 1));
  document.getElementById('btnNextSlide').addEventListener('click', () => showSlide(curIdx + 1));

  document.addEventListener('keydown', (e) => {{
    if (!document.body.classList.contains('story-mode')) return;
    if (e.key === 'ArrowRight' || e.key === ' ') {{ e.preventDefault(); showSlide(curIdx + 1); }}
    else if (e.key === 'ArrowLeft') {{ e.preventDefault(); showSlide(curIdx - 1); }}
    else if (e.key === 'Escape') {{ setMode(false); }}
  }});

  let touchX = null;
  document.addEventListener('touchstart', (e) => {{ touchX = e.touches[0].clientX; }}, {{ passive: true }});
  document.addEventListener('touchend', (e) => {{
    if (touchX === null || !document.body.classList.contains('story-mode')) return;
    const dx = e.changedTouches[0].clientX - touchX;
    if (Math.abs(dx) > 45) showSlide(curIdx + (dx < 0 ? 1 : -1));
    touchX = null;
  }});

  // 5. Boot Mode Handling
  if (cardParam) {{
    const target = slides.find(s => s.dataset.slideId === cardParam || s.id === cardParam);
    if (target) {{
      document.body.classList.add('export-card-mode');
      target.classList.add('export-target');
    }}
  }} else if (params.get('skipIntro') === '1') {{
    theater.classList.add('hidden');
    if (params.get('mode') === 'story') setMode(true);
  }} else {{
    playIntro();
  }}
}})();
</script>
</body>
</html>
'''


# ---------------------------------------------------------------------------
# Markdown Companion Report
# ---------------------------------------------------------------------------

def render_markdown(metrics: Dict[str, Any], editorial: Dict[str, Any]) -> str:
    t = metrics["totals"]
    p = metrics["personality"]
    peak_m = metrics["peak_month"]["month"]
    peak_m_cn = MONTH_NAMES_CN[peak_m - 1] if 1 <= peak_m <= 12 else "—"
    m_ed = editorial.get("months") or {}
    opening = metrics.get("opening_chat") or {}
    hidden = metrics.get("hidden_companion") or {}

    lines = [
        f"# {metrics['year']} AI WRAPPED · @{metrics['user_name']} 年度总结（AB 面档案）",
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
        f"| 年度 AI 人格 | **`{p['code']}` · {p['title_cn']}** ({p['title_en']}) |",
        "",
    ]
    if opening.get("date"):
        lines.append(f"- **Side A · 年度开场第一问**：`{opening['date']} {opening.get('time', '')}` [{opening.get('app', '')}] 「{opening.get('snippet', '')[:80]}」")
    if hidden.get("name"):
        lines.append(f"- **Side B · 隐藏常客**：`{hidden['name']}`（从未单月第一，却跨越 {hidden['months']} 个月 / {hidden['days']} 天）")
    lines.extend(["", "## Top AI 搭档阵营", ""])
    for i, a in enumerate(metrics["top_apps"][:5], 1):
        lines.append(f"{i}. **{a['label']}** — {a['messages']:,} 条消息 ({round(a['share']*100, 1)}%) · {a['sessions']} 段对话")
    if metrics["top_models"]:
        lines.extend(["", "**Top 模型**: " + " · ".join(f"`{m['model']}` ({round(m['share']*100)}%)" for m in metrics["top_models"][:5])])
    if metrics["top_catchphrases"]:
        lines.extend(["", "**年度口头禅**: " + " · ".join(f"「{c['phrase']}」×{c['count']}" for c in metrics["top_catchphrases"][:6])])

    lines.extend(["", "---", "", "## 12 个月逐月年终总结", ""])
    for m in metrics["months"]:
        mk = m["key"]
        idx = m["month"] - 1
        ed = m_ed.get(mk) or {}
        if not m["active"]:
            lines.append(f"### {mk}月 · {MONTH_NAMES_EN[idx]} — {ed.get('headline', '离线充电')}")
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
        lines.append("")

    lines.extend(["---", "", f"## 致 {metrics['year']} 年的自己", "", editorial.get("year_end_letter", ""), ""])
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Render AI Wrapped v2.0 (Spotify × Tactile Cassette A/B) HTML & Markdown")
    parser.add_argument("--metrics", required=True, help="Path to raw-metrics.json")
    parser.add_argument("--editorial", default=None, help="Optional path to editorial.json crafted by the Agent")
    parser.add_argument("--out", default=None, help="Output directory (defaults to metrics parent dir)")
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

    html_path.write_text(render_html(metrics, editorial), encoding="utf-8")
    md_path.write_text(render_markdown(metrics, editorial), encoding="utf-8")

    print(json.dumps({"status": "ok", "version": "2.0.0", "html_path": str(html_path.resolve()), "markdown_path": str(md_path.resolve()), "year": metrics["year"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

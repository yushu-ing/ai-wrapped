#!/usr/bin/env python3
"""
AI Wrapped — Spotify Wrapped Styled Interactive HTML & Markdown Renderer.

Zero third-party dependencies (Python 3.9+).
Reads `raw-metrics.json` (from `collect_chats.py`) + optional `editorial.json`
(LLM-crafted monthly themes, highlights, personality copy & year-end letter),
and outputs:
  1. `index.html` — Self-contained Spotify Wrapped experience with both
     Story Mode (swipeable 9:16 cards) and Scroll Magazine Mode (sticky 01–12
     month jump bar + full-bleed color-blocked poster chapters + export hooks).
  2. `wrapped-summary.md` — Clean Markdown companion report for Notion/Obsidian.
"""

from __future__ import annotations

import argparse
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

# Authentic Spotify Wrapped bold color-blocked palettes (high contrast!)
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

APP_BAR_COLORS = ["#1ED760", "#FF2E93", "#00E5FF", "#FFD600", "#FF5722", "#9D4EDD", "#D4FF00"]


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
        dots = []
        for r in range(5):
            for c in range(6):
                dots.append(f'<circle cx="{420 + c*26}" cy="{24 + r*26}" r="{5.5 - r*0.6:.1f}"/>')
        return f'''<svg class="bg-motif" viewBox="0 0 600 400" preserveAspectRatio="xMaxYMin meet" aria-hidden="true">
          <g fill="{stroke}" opacity="0.09">{"".join(dots)}</g>
        </svg>'''
    if kind == "checker":
        rects = []
        for r in range(4):
            for c in range(6):
                if (r + c) % 2 == 0:
                    rects.append(f'<rect x="{390 + c*36}" y="{r*36}" width="36" height="36"/>')
        return f'''<svg class="bg-motif" viewBox="0 0 600 400" preserveAspectRatio="xMaxYMin slice" aria-hidden="true">
          <g fill="{stroke}" opacity="0.10">{"".join(rects)}</g>
        </svg>'''
    # rays
    return f'''<svg class="bg-motif" viewBox="0 0 600 400" preserveAspectRatio="xMaxYMin slice" aria-hidden="true">
      <g stroke="{stroke}" stroke-width="14" opacity="0.11">
        <line x1="560" y1="20" x2="360" y2="120"/><line x1="560" y1="20" x2="410" y2="210"/>
        <line x1="560" y1="20" x2="490" y2="260"/><line x1="560" y1="20" x2="330" y2="40"/>
      </g>
    </svg>'''


# ---------------------------------------------------------------------------
# Fallback Editorial Auto-Generator (when editorial.json is omitted or partial)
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
            vibe = "PEAK ENERGY"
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
# SVG Charts (Heatmap, 24h Equalizer, Stacked Bars)
# ---------------------------------------------------------------------------

def render_heatmap_svg(metrics: Dict[str, Any]) -> str:
    year_int = metrics.get("target_year_int") or dt.date.today().year
    daily = metrics.get("daily_heatmap") or {}
    max_val = max(daily.values()) if daily else 1

    start = dt.date(year_int, 1, 1)
    end = dt.date(year_int, 12, 31)
    # Align grid start to Monday on or before Jan 1
    grid_start = start - dt.timedelta(days=start.weekday())
    total_days = (end - grid_start).days + 1
    weeks = (total_days + 6) // 7

    cell = 11
    gap = 3
    step = cell + gap
    pad_top = 22
    w = weeks * step + 12
    h = pad_top + 7 * step + 6

    rects: List[str] = []
    month_labels: List[str] = []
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
                if ratio < 0.25:
                    fill = "#0E5A2A"
                elif ratio < 0.50:
                    fill = "#159944"
                elif ratio < 0.78:
                    fill = "#1ED760"
                else:
                    fill = "#D4FF00"
            rects.append(
                f'<rect x="{wk * step}" y="{pad_top + wd * step}" width="{cell}" height="{cell}" rx="2.5" fill="{fill}"><title>{ds}: {cnt} 条消息</title></rect>'
            )

    return f'''<svg class="heatmap-svg" viewBox="0 0 {w} {h}" role="img" aria-label="365天活跃热力图">
      {"".join(month_labels)}
      {"".join(rects)}
    </svg>'''


def render_hourly_bars_html(hourly: Sequence[int], peak_hour: int) -> str:
    mx = max(hourly) if hourly else 1
    mx = max(mx, 1)
    bars: List[str] = []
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
# HTML Document Assembly (Spotify Wrapped Authentic System)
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

    # Top 5 Apps Rows
    app_rows_html = []
    for idx, app in enumerate(top_apps[:5]):
        pct = round(app["share"] * 100, 1)
        bar_w = max(8, round(app["share"] * 100))
        color = APP_BAR_COLORS[idx % len(APP_BAR_COLORS)]
        app_rows_html.append(
            f'''<div class="rank-row">
              <div class="rank-num" style="color:{color}">0{idx + 1}</div>
              <div class="rank-body">
                <div class="rank-top">
                  <span class="rank-name">{esc(app["label"])}</span>
                  <span class="rank-val">{fmt_num(app["messages"])} 条 · {pct}%</span>
                </div>
                <div class="rank-bar-bg"><div class="rank-bar-fill" style="width:{bar_w}%;background:{color}"></div></div>
                <div class="rank-sub">{app["sessions"]} 段对话</div>
              </div>
            </div>'''
        )
    if not app_rows_html:
        app_rows_html.append('<div class="empty-note">暂未扫描到 AI 对话记录</div>')

    model_pills_html = "".join(
        f'<span class="model-pill"><strong>#{i+1}</strong> {esc(m["model"])} <em>{round(m["share"]*100)}%</em></span>'
        for i, m in enumerate(top_models[:6])
    )

    # Late night list
    late_cards_html = []
    for lm in clock["late_night_moments"][:3]:
        late_cards_html.append(
            f'''<div class="late-item">
              <div class="late-time">{esc(lm["time"])}</div>
              <div class="late-info">
                <div class="late-meta">{esc(lm["date"])} · {esc(lm["app"])}{(" · " + esc(lm["project"])) if lm["project"] else ""}</div>
                <div class="late-snippet">「{esc(lm["snippet"][:78])}」</div>
              </div>
            </div>'''
        )
    if not late_cards_html:
        late_cards_html.append('<div class="late-item"><div class="late-time">Zzz</div><div class="late-info"><div class="late-snippet">这一年凌晨 00:00–05:30 几乎都在乖乖睡觉，作息健康击败 95% 熬夜玩家！</div></div></div>')

    # Catchphrases + Keywords wall
    cp_html = []
    for i, c in enumerate(top_catchphrases[:6]):
        size = "lg" if i < 2 else "md"
        cp_html.append(f'<div class="sticker-chip {size}">「{esc(c["phrase"])}」<span>×{c["count"]}</span></div>')
    if not cp_html:
        cp_html.append('<div class="sticker-chip md">「直击重点 · 惜字如金」</div>')

    kw_html = "".join(
        f'<span class="kw-tag" style="--i:{i}">{esc(k["word"])}<small>{k["count"]}</small></span>'
        for i, k in enumerate(top_keywords[:14])
    )

    # Monthly trend mini-bars for overview & Month jump nav
    max_m_msgs = max((m["total_messages"] for m in months), default=1) or 1
    month_nav_links = []
    month_spark_bars = []
    for m in months:
        mk = m["key"]
        active_cls = "active-m" if m["active"] else "empty-m"
        peak_cls = " is-peak" if m["month"] == peak_m["month"] and m["active"] else ""
        month_nav_links.append(
            f'<a href="#month-{mk}" class="m-nav-pill {active_cls}{peak_cls}" data-jump-slide="month-{mk}">{mk}</a>'
        )
        bar_h = max(8, round((m["total_messages"] / max_m_msgs) * 100)) if m["active"] else 4
        th = MONTH_THEMES[m["month"] - 1]
        bar_col = th["bg"] if m["active"] else "#2C2C2C"
        if m["month"] == 12 and m["active"]:
            bar_col = "#1ED760"
        month_spark_bars.append(
            f'<a href="#month-{mk}" class="spark-col" title="{mk}月 · {m["total_messages"]} 条消息" data-jump-slide="month-{mk}">'
            f'<div class="spark-track"><div class="spark-fill" style="height:{bar_h}%;background:{bar_col}"></div></div>'
            f'<span class="spark-lbl">{mk}月</span></a>'
        )

    # 12 Month Editorial Chapters (Slides 7..18)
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
                      <div>
                        <strong>本月未检测到本地 AI 聊天记录</strong>
                        <p>{esc(highlight)}</p>
                      </div>
                    </div>
                  </div>
                </section>'''
            )
            continue

        # Stacked app share bar
        stack_segs = []
        app_legend = []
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
            arrow = "▲" if mom >= 0 else "▼"
            sign = "+" if mom > 0 else ""
            delta_badge = f'<span class="delta-badge">{arrow} 环比 {sign}{mom}%</span>'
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
                  <div class="month-badges">
                    {delta_badge}
                    <span class="vibe-badge">{esc(vibe)}</span>
                  </div>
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
                  <div class="split-head">
                    <span>本月 AI 阵营分布</span>
                    <span>主力模型 · <strong>{esc(top_model_str)}</strong></span>
                  </div>
                  <div class="stack-bar">{"".join(stack_segs)}</div>
                  <div class="legend-row">{"".join(app_legend)}</div>
                </div>

                <div class="month-bottom-grid">
                  <div class="month-topics-box">
                    <div class="box-kicker">TOP 关注焦点</div>
                    <div class="topic-pills">{topic_pills}</div>
                  </div>
                  <div class="month-highlight-box">
                    <div class="box-kicker">✦ 本月高光时刻</div>
                    <p>{esc(highlight)}</p>
                  </div>
                </div>
              </div>
            </section>'''
        )

    # Personality 4 Axes HTML
    axes_html = []
    for ax in pers["axes"]:
        axes_html.append(
            f'''<div class="axis-row">
              <div class="axis-code">{esc(ax["code"])}</div>
              <div class="axis-body">
                <div class="axis-top"><strong>{esc(ax["label"])}</strong><span>{esc(ax["metric"])}</span></div>
                <div class="axis-bar"><div class="axis-fill" style="width:{max(12, ax['pct'])}%"></div></div>
              </div>
            </div>'''
        )

    # Final Spotify Share Poster Summary Lists
    poster_apps = "".join(
        f'<li><span>0{i+1}</span><strong>{esc(a["label"])}</strong><em>{round(a["share"]*100)}%</em></li>'
        for i, a in enumerate(top_apps[:5])
    ) or '<li><span>01</span><strong>AI Partner</strong><em>100%</em></li>'

    poster_topics_src = (
        editorial.get("top_topics")
        or [p["name"] for p in top_projects[:5]]
        or [k["word"] for k in top_keywords[:5]]
        or ["AI Exploration"]
    )
    poster_topics = "".join(
        f'<li><span>0{i+1}</span><strong>{esc(tp)}</strong></li>'
        for i, tp in enumerate(poster_topics_src[:5])
    )

    heatmap_svg = render_heatmap_svg(metrics)
    hourly_bars = render_hourly_bars_html(clock["hourly"], clock["peak_hour"])
    subagent_note = f' · 调遣过 <strong>{t["subagent_sessions"]}</strong> 次 AI 子代理' if t.get("subagent_sessions", 0) > 0 else ""

    return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{esc(year)} AI WRAPPED · {esc(uname)}</title>
<style>
  :root {{
    --obsidian: #0E0E0E;
    --surface: #181818;
    --green: #1ED760;
    --magenta: #FF2E93;
    --orange: #FF5722;
    --lime: #D4FF00;
    --cyan: #00E5FF;
    --yellow: #FFD600;
    --violet: #9D4EDD;
    --font-display: "Arial Black", "Impact", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", system-ui, -apple-system, sans-serif;
    --font-sans: "Inter", "PingFang SC", "Hiragino Sans GB", "Noto Sans SC", "Microsoft YaHei", system-ui, -apple-system, sans-serif;
    --font-mono: "SF Mono", "JetBrains Mono", ui-monospace, Menlo, Consolas, monospace;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html {{ scroll-behavior: smooth; background: var(--obsidian); color: #fff; font-family: var(--font-sans); }}
  body {{ background: var(--obsidian); color: #fff; overflow-x: hidden; -webkit-font-smoothing: antialiased; }}

  /* Top Floating Navigation Bar (Scroll Mode) */
  .topbar {{
    position: sticky; top: 0; z-index: 90;
    background: rgba(14,14,14,0.88); backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px);
    border-bottom: 1px solid rgba(255,255,255,0.10);
    padding: 10px 18px; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
  }}
  .brand-pill {{
    display: inline-flex; align-items: center; gap: 8px; font-weight: 900; letter-spacing: 0.04em;
    font-size: 13px; color: #fff; text-decoration: none;
  }}
  .brand-dot {{ width: 10px; height: 10px; border-radius: 50%; background: var(--green); box-shadow: 0 0 12px var(--green); }}
  .mode-switch {{
    display: inline-flex; background: #222; border-radius: 999px; padding: 3px; gap: 3px;
  }}
  .mode-btn {{
    border: 0; background: transparent; color: rgba(255,255,255,0.72); font-size: 12px; font-weight: 700;
    padding: 6px 13px; border-radius: 999px; cursor: pointer; transition: all 0.18s ease;
  }}
  .mode-btn.active {{ background: var(--green); color: #0b0b0b; }}
  .mode-btn:hover:not(.active) {{ color: #fff; }}
  .month-nav {{
    display: flex; align-items: center; gap: 4px; overflow-x: auto; max-width: 100%; scrollbar-width: none;
  }}
  .month-nav::-webkit-scrollbar {{ display: none; }}
  .m-nav-pill {{
    text-decoration: none; font-size: 11px; font-weight: 800; font-family: var(--font-mono);
    padding: 5px 8px; border-radius: 999px; transition: transform 0.15s, background 0.15s;
  }}
  .m-nav-pill.active-m {{ background: rgba(255,255,255,0.11); color: #fff; }}
  .m-nav-pill.active-m:hover {{ background: var(--green); color: #0b0b0b; transform: translateY(-1px); }}
  .m-nav-pill.is-peak {{ background: var(--yellow); color: #0b0b0b; }}
  .m-nav-pill.empty-m {{ background: transparent; color: rgba(255,255,255,0.3); border: 1px dashed rgba(255,255,255,0.18); }}

  /* Main Container & Slides */
  .deck {{ max-width: 980px; margin: 0 auto; padding: 24px 16px 88px; display: flex; flex-direction: column; gap: 28px; }}
  .slide {{
    position: relative; overflow: hidden; border-radius: 28px;
    padding: 44px 40px; min-height: 520px; display: flex; flex-direction: column; justify-content: center;
    box-shadow: 0 24px 60px rgba(0,0,0,0.45);
  }}
  .slide-inner {{ position: relative; z-index: 2; width: 100%; }}
  .bg-motif {{ position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; z-index: 1; }}

  .kicker {{
    display: inline-flex; align-items: center; gap: 8px; font-size: 12px; font-weight: 900;
    letter-spacing: 0.14em; text-transform: uppercase; padding: 6px 14px; border-radius: 999px;
    margin-bottom: 18px;
  }}
  .display-title {{
    font-family: var(--font-display); font-weight: 900; line-height: 0.96; letter-spacing: -0.03em;
  }}

  /* Slide 1: Cover */
  .slide-cover {{
    background: #0D0D0D; border: 2px solid rgba(30,215,96,0.35); min-height: 600px;
  }}
  .cover-year {{
    font-size: clamp(78px, 16vw, 152px); color: var(--green); line-height: 0.88;
    font-family: var(--font-display); letter-spacing: -0.05em;
  }}
  .cover-wrapped {{
    font-size: clamp(42px, 8.5vw, 84px); color: #fff; line-height: 0.95;
    font-family: var(--font-display); letter-spacing: -0.03em; margin-top: 4px;
  }}
  .cover-sticker {{
    display: inline-block; margin-top: 18px; background: var(--magenta); color: #0B0B0B;
    font-weight: 900; font-size: 15px; padding: 8px 18px; border-radius: 999px; transform: rotate(-1.5deg);
  }}
  .cover-sub {{ margin-top: 22px; font-size: 19px; line-height: 1.55; color: rgba(255,255,255,0.86); max-width: 640px; font-weight: 600; }}
  .cover-meta {{
    margin-top: 30px; display: flex; flex-wrap: wrap; gap: 10px;
  }}
  .meta-chip {{
    background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.14);
    padding: 8px 14px; border-radius: 999px; font-size: 13px; font-weight: 700; color: rgba(255,255,255,0.9);
  }}
  .cover-cta-row {{ margin-top: 30px; display: flex; flex-wrap: wrap; gap: 12px; }}
  .cta-primary {{
    background: var(--green); color: #0B0B0B; border: 0; border-radius: 999px;
    padding: 13px 26px; font-size: 15px; font-weight: 900; cursor: pointer; text-decoration: none;
    transition: transform 0.15s ease;
  }}
  .cta-primary:hover {{ transform: scale(1.03); }}
  .cta-ghost {{
    background: transparent; color: #fff; border: 2px solid rgba(255,255,255,0.28); border-radius: 999px;
    padding: 11px 22px; font-size: 14px; font-weight: 800; cursor: pointer; text-decoration: none;
  }}

  /* Slide 2: Big Numbers (Cyber Lime) */
  .slide-numbers {{ background: var(--lime); color: #0B0B0B; }}
  .slide-numbers .kicker {{ background: #0B0B0B; color: var(--lime); }}
  .big-hero-stat {{
    font-family: var(--font-display); font-size: clamp(56px, 11vw, 112px); line-height: 0.94;
    letter-spacing: -0.04em; margin: 4px 0 12px;
  }}
  .num-grid {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-top: 24px; }}
  .num-card {{
    background: rgba(11,11,11,0.09); border-radius: 18px; padding: 18px 16px;
  }}
  .num-card span {{ display: block; font-size: 12px; font-weight: 800; opacity: 0.72; text-transform: uppercase; }}
  .num-card strong {{ display: block; font-size: 30px; font-weight: 900; margin-top: 6px; font-family: var(--font-display); letter-spacing: -0.02em; }}
  .spark-wrap {{ margin-top: 26px; background: #0B0B0B; color: #fff; border-radius: 20px; padding: 18px 18px 14px; }}
  .spark-title {{ font-size: 12px; font-weight: 800; letter-spacing: 0.08em; color: rgba(255,255,255,0.68); margin-bottom: 12px; display: flex; justify-content: space-between; }}
  .spark-chart {{ display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); gap: 8px; align-items: end; height: 96px; }}
  .spark-col {{ display: flex; flex-direction: column; align-items: center; gap: 6px; text-decoration: none; height: 100%; }}
  .spark-track {{ flex: 1; width: 100%; display: flex; align-items: flex-end; }}
  .spark-fill {{ width: 100%; border-radius: 6px 6px 2px 2px; transition: transform 0.15s; }}
  .spark-col:hover .spark-fill {{ transform: scaleY(1.06); }}
  .spark-lbl {{ font-size: 10px; font-weight: 800; color: rgba(255,255,255,0.68); }}

  /* Slide 3: Top Apps & Models */
  .slide-apps {{ background: #141414; border: 1px solid rgba(255,255,255,0.10); }}
  .slide-apps .kicker {{ background: var(--green); color: #0B0B0B; }}
  .section-h2 {{ font-family: var(--font-display); font-size: clamp(32px, 5vw, 52px); line-height: 1.05; letter-spacing: -0.03em; margin-bottom: 10px; }}
  .section-lead {{ font-size: 16px; color: rgba(255,255,255,0.74); margin-bottom: 26px; line-height: 1.55; }}
  .rank-list {{ display: flex; flex-direction: column; gap: 16px; }}
  .rank-row {{ display: flex; align-items: center; gap: 18px; }}
  .rank-num {{ font-family: var(--font-display); font-size: 38px; line-height: 1; width: 58px; flex-shrink: 0; }}
  .rank-body {{ flex: 1; min-width: 0; }}
  .rank-top {{ display: flex; justify-content: space-between; align-items: baseline; gap: 10px; margin-bottom: 7px; }}
  .rank-name {{ font-size: 20px; font-weight: 900; }}
  .rank-val {{ font-size: 13px; font-weight: 800; font-family: var(--font-mono); color: rgba(255,255,255,0.82); }}
  .rank-bar-bg {{ height: 12px; background: rgba(255,255,255,0.09); border-radius: 999px; overflow: hidden; }}
  .rank-bar-fill {{ height: 100%; border-radius: 999px; }}
  .rank-sub {{ margin-top: 5px; font-size: 12px; color: rgba(255,255,255,0.52); font-weight: 600; }}
  .model-strip {{ margin-top: 28px; padding-top: 20px; border-top: 1px solid rgba(255,255,255,0.12); display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
  .model-pill {{
    background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.12);
    padding: 7px 13px; border-radius: 999px; font-size: 13px; font-weight: 700;
  }}
  .model-pill strong {{ color: var(--cyan); margin-right: 4px; }}
  .model-pill em {{ font-style: normal; opacity: 0.65; margin-left: 4px; font-family: var(--font-mono); font-size: 12px; }}

  /* Slide 4: Clock & 3AM Club (Ultraviolet + Magenta) */
  .slide-clock {{ background: #1B0933; color: #fff; border: 1px solid rgba(255,46,147,0.35); }}
  .slide-clock .kicker {{ background: var(--magenta); color: #0B0B0B; }}
  .eq-chart {{ display: grid; grid-template-columns: repeat(24, minmax(0, 1fr)); gap: 4px; height: 120px; margin: 20px 0 22px; }}
  .eq-col {{ display: flex; flex-direction: column; align-items: center; height: 100%; }}
  .eq-track {{ flex: 1; width: 100%; display: flex; align-items: flex-end; }}
  .eq-bar {{ width: 100%; border-radius: 4px 4px 1px 1px; background: rgba(255,255,255,0.28); }}
  .eq-bar.night {{ background: var(--magenta); }}
  .eq-bar.peak {{ background: var(--yellow); box-shadow: 0 0 14px rgba(255,214,0,0.6); }}
  .eq-lbl {{ margin-top: 5px; font-size: 10px; font-family: var(--font-mono); color: rgba(255,255,255,0.62); height: 14px; }}
  .clock-split {{ display: grid; grid-template-columns: 1.15fr 0.85fr; gap: 16px; }}
  .late-box, .bday-box {{ background: rgba(255,255,255,0.07); border-radius: 20px; padding: 18px 20px; }}
  .box-kicker {{ font-size: 11px; font-weight: 900; letter-spacing: 0.12em; text-transform: uppercase; opacity: 0.72; margin-bottom: 12px; }}
  .late-item {{ display: flex; gap: 14px; align-items: flex-start; padding: 10px 0; border-bottom: 1px solid rgba(255,255,255,0.10); }}
  .late-item:last-child {{ border-bottom: 0; padding-bottom: 0; }}
  .late-time {{
    font-family: var(--font-display); font-size: 22px; color: var(--yellow); min-width: 72px; line-height: 1.1;
  }}
  .late-meta {{ font-size: 12px; color: rgba(255,255,255,0.68); font-weight: 700; margin-bottom: 3px; }}
  .late-snippet {{ font-size: 14px; line-height: 1.45; color: #fff; font-weight: 600; }}
  .bday-date {{ font-family: var(--font-display); font-size: 32px; color: var(--cyan); line-height: 1.05; }}
  .bday-stat {{ font-size: 15px; font-weight: 800; margin: 8px 0 12px; color: #fff; }}
  .bday-sub {{ font-size: 13px; color: rgba(255,255,255,0.75); line-height: 1.5; }}

  /* Slide 5: 365-Day Heatmap & Streak */
  .slide-heat {{ background: #121212; border: 1px solid rgba(30,215,96,0.3); }}
  .slide-heat .kicker {{ background: var(--orange); color: #0B0B0B; }}
  .streak-row {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin: 18px 0 22px; }}
  .streak-card {{ background: #1D1D1D; border-radius: 18px; padding: 18px; border: 1px solid rgba(255,255,255,0.08); }}
  .streak-card span {{ font-size: 12px; font-weight: 800; color: rgba(255,255,255,0.6); }}
  .streak-card strong {{ display: block; font-family: var(--font-display); font-size: 32px; color: var(--green); margin-top: 6px; }}
  .streak-card small {{ display: block; font-size: 12px; color: rgba(255,255,255,0.55); margin-top: 4px; }}
  .heatmap-scroll {{ background: #171717; border-radius: 20px; padding: 18px; overflow-x: auto; border: 1px solid rgba(255,255,255,0.08); }}
  .heatmap-svg {{ width: 100%; min-width: 680px; height: auto; display: block; }}

  /* Slide 6: Catchphrases & Keywords (Hot Magenta) */
  .slide-words {{ background: var(--magenta); color: #0B0B0B; }}
  .slide-words .kicker {{ background: #0B0B0B; color: var(--yellow); }}
  .slide-words .section-lead {{ color: rgba(11,11,11,0.78); font-weight: 700; }}
  .sticker-wall {{ display: flex; flex-wrap: wrap; gap: 12px; margin: 20px 0 26px; }}
  .sticker-chip {{
    background: #0B0B0B; color: #fff; font-weight: 900; border-radius: 999px;
    padding: 12px 22px; display: inline-flex; align-items: center; gap: 10px;
    box-shadow: 0 8px 0 rgba(11,11,11,0.22);
  }}
  .sticker-chip.lg {{ font-size: 22px; background: var(--yellow); color: #0B0B0B; }}
  .sticker-chip.md {{ font-size: 17px; }}
  .sticker-chip span {{ font-family: var(--font-mono); font-size: 14px; opacity: 0.78; }}
  .kw-cloud {{ display: flex; flex-wrap: wrap; gap: 8px; background: rgba(11,11,11,0.12); border-radius: 20px; padding: 18px; }}
  .kw-tag {{
    background: rgba(255,255,255,0.9); color: #0B0B0B; font-weight: 800; font-size: 14px;
    padding: 7px 14px; border-radius: 10px; display: inline-flex; align-items: center; gap: 6px;
  }}
  .kw-tag small {{ font-family: var(--font-mono); font-size: 11px; opacity: 0.55; }}

  /* Monthly Chapter Banner Divider */
  .chapters-divider {{
    text-align: center; padding: 20px 10px 4px;
  }}
  .chapters-divider h3 {{
    font-family: var(--font-display); font-size: clamp(24px, 4vw, 38px); letter-spacing: -0.02em;
  }}
  .chapters-divider p {{ color: rgba(255,255,255,0.62); font-size: 14px; margin-top: 6px; }}

  /* Slides 7..18: 12 Month Editorial Chapters */
  .month-slide {{
    background: var(--m-bg, #181818); color: var(--m-fg, #fff);
  }}
  .month-empty {{
    background: #161616; color: #fff; border: 2px dashed rgba(255,255,255,0.18); min-height: 360px;
  }}
  .month-head-row {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; flex-wrap: wrap; margin-bottom: 18px; }}
  .month-stamp-wrap {{ display: flex; align-items: center; gap: 16px; }}
  .month-big-num {{
    font-family: var(--font-display); font-size: clamp(58px, 9vw, 92px); line-height: 0.85; letter-spacing: -0.05em;
  }}
  .muted-num {{ color: rgba(255,255,255,0.22); }}
  .month-en {{ font-family: var(--font-mono); font-size: 12px; font-weight: 800; letter-spacing: 0.14em; color: var(--m-muted, rgba(255,255,255,0.55)); }}
  .month-cn {{ font-size: 20px; font-weight: 900; margin-top: 2px; }}
  .month-badges {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
  .vibe-badge {{
    background: var(--m-pill-bg, #fff); color: var(--m-pill-fg, #0B0B0B);
    font-size: 12px; font-weight: 900; letter-spacing: 0.08em; padding: 7px 14px; border-radius: 999px;
  }}
  .offline-badge {{ background: rgba(255,255,255,0.12); color: rgba(255,255,255,0.7); }}
  .delta-badge {{
    background: var(--m-card, rgba(255,255,255,0.12)); color: var(--m-fg, #fff);
    font-size: 12px; font-weight: 900; padding: 7px 12px; border-radius: 999px;
  }}
  .peak-tag {{ background: #0B0B0B; color: #FFD600; }}
  .month-headline {{
    font-family: var(--font-display); font-size: clamp(26px, 4.4vw, 42px); line-height: 1.12;
    letter-spacing: -0.02em; margin-bottom: 12px;
  }}
  .month-summary {{ font-size: 16px; line-height: 1.6; color: var(--m-muted, rgba(255,255,255,0.74)); max-width: 740px; font-weight: 600; }}
  .month-kpi-grid {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin-top: 22px; }}
  .mkpi {{ background: var(--m-card); border-radius: 16px; padding: 14px 16px; }}
  .mkpi span {{ display: block; font-size: 11px; font-weight: 800; color: var(--m-muted); }}
  .mkpi strong {{ display: block; font-family: var(--font-display); font-size: 26px; margin-top: 4px; letter-spacing: -0.02em; }}
  .mkpi strong small {{ font-size: 14px; font-weight: 800; margin-left: 2px; }}
  .month-split-box {{ margin-top: 16px; background: var(--m-card); border-radius: 16px; padding: 14px 16px; }}
  .split-head {{ display: flex; justify-content: space-between; font-size: 12px; font-weight: 800; margin-bottom: 10px; gap: 8px; flex-wrap: wrap; }}
  .stack-bar {{ height: 12px; border-radius: 999px; overflow: hidden; display: flex; gap: 3px; background: rgba(0,0,0,0.18); }}
  .stack-seg {{ height: 100%; border-radius: 999px; }}
  .legend-row {{ display: flex; flex-wrap: wrap; gap: 12px; margin-top: 10px; font-size: 12px; font-weight: 800; }}
  .legend-chip {{ display: inline-flex; align-items: center; gap: 6px; }}
  .legend-chip i {{ width: 9px; height: 9px; border-radius: 50%; display: inline-block; }}
  .month-bottom-grid {{ display: grid; grid-template-columns: 0.9fr 1.1fr; gap: 12px; margin-top: 14px; }}
  .month-topics-box, .month-highlight-box {{ background: var(--m-card); border-radius: 16px; padding: 16px; }}
  .topic-pills {{ display: flex; flex-wrap: wrap; gap: 8px; }}
  .topic-pill {{
    background: var(--m-pill-bg); color: var(--m-pill-fg); font-weight: 900; font-size: 13px;
    padding: 7px 13px; border-radius: 10px;
  }}
  .month-highlight-box p {{ font-size: 14px; line-height: 1.55; font-weight: 700; }}
  .offline-box {{
    margin-top: 22px; background: rgba(255,255,255,0.05); border-radius: 18px; padding: 18px 20px;
    display: flex; gap: 14px; align-items: flex-start;
  }}
  .offline-icon {{ font-size: 28px; line-height: 1; opacity: 0.6; }}
  .offline-box p {{ margin-top: 6px; font-size: 13px; color: rgba(255,255,255,0.65); line-height: 1.5; }}

  /* Slide 19: AI Personality Card */
  .slide-persona {{
    background: #0F0F0F; border: 2px solid var(--cyan);
  }}
  .slide-persona .kicker {{ background: var(--cyan); color: #0B0B0B; }}
  .persona-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 28px; align-items: center; margin-top: 10px; }}
  .persona-code {{
    font-family: var(--font-display); font-size: clamp(54px, 8vw, 88px); letter-spacing: 0.08em;
    color: var(--cyan); line-height: 0.95;
  }}
  .persona-cn {{ font-family: var(--font-display); font-size: clamp(28px, 4.5vw, 42px); margin-top: 10px; }}
  .persona-en {{ font-family: var(--font-mono); font-size: 13px; font-weight: 800; letter-spacing: 0.14em; color: var(--green); margin-top: 6px; }}
  .persona-desc {{ margin-top: 16px; font-size: 16px; line-height: 1.65; color: rgba(255,255,255,0.84); }}
  .axes-wrap {{ display: flex; flex-direction: column; gap: 14px; background: #191919; padding: 22px; border-radius: 22px; }}
  .axis-row {{ display: flex; align-items: center; gap: 14px; }}
  .axis-code {{
    width: 40px; height: 40px; border-radius: 12px; background: var(--green); color: #0B0B0B;
    font-family: var(--font-display); font-size: 22px; display: flex; align-items: center; justify-content: center; flex-shrink: 0;
  }}
  .axis-body {{ flex: 1; }}
  .axis-top {{ display: flex; justify-content: space-between; font-size: 13px; margin-bottom: 6px; }}
  .axis-top span {{ font-family: var(--font-mono); color: rgba(255,255,255,0.68); font-size: 12px; }}
  .axis-bar {{ height: 9px; background: rgba(255,255,255,0.10); border-radius: 999px; overflow: hidden; }}
  .axis-fill {{ height: 100%; background: var(--cyan); border-radius: 999px; }}

  /* Slide 20: Year-End Letter & Final Shareable Summary Poster */
  .slide-finale {{ background: #141414; border: 1px solid rgba(255,255,255,0.12); }}
  .slide-finale .kicker {{ background: var(--yellow); color: #0B0B0B; }}
  .letter-box {{
    background: rgba(255,255,255,0.05); border-left: 4px solid var(--green); border-radius: 0 18px 18px 0;
    padding: 20px 24px; margin: 16px 0 28px; font-size: 16px; line-height: 1.75; color: rgba(255,255,255,0.9);
  }}
  .share-poster {{
    background: #1ED760; color: #0B0B0B; border-radius: 24px; padding: 30px 30px 24px;
    position: relative; overflow: hidden; max-width: 560px; margin: 0 auto;
    box-shadow: 0 24px 60px rgba(30,215,96,0.22);
  }}
  .poster-top {{ display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 18px; }}
  .poster-top strong {{ font-family: var(--font-display); font-size: 28px; letter-spacing: -0.03em; }}
  .poster-top span {{ font-family: var(--font-mono); font-size: 12px; font-weight: 900; background: #0B0B0B; color: #1ED760; padding: 5px 11px; border-radius: 999px; }}
  .poster-cols {{ display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }}
  .poster-col h4 {{ font-size: 11px; font-weight: 900; letter-spacing: 0.12em; text-transform: uppercase; opacity: 0.72; margin-bottom: 10px; }}
  .poster-col ol {{ list-style: none; display: flex; flex-direction: column; gap: 7px; }}
  .poster-col li {{ display: flex; align-items: baseline; gap: 8px; font-size: 14px; font-weight: 800; }}
  .poster-col li span {{ font-family: var(--font-mono); font-size: 12px; opacity: 0.65; }}
  .poster-col li em {{ margin-left: auto; font-style: normal; font-family: var(--font-mono); font-size: 12px; opacity: 0.72; }}
  .poster-stats {{
    margin-top: 20px; padding-top: 16px; border-top: 2px solid rgba(11,11,11,0.18);
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px;
  }}
  .poster-stats div span {{ display: block; font-size: 11px; font-weight: 800; opacity: 0.7; }}
  .poster-stats div strong {{ display: block; font-family: var(--font-display); font-size: 22px; margin-top: 2px; }}
  .poster-foot {{
    margin-top: 18px; display: flex; justify-content: space-between; align-items: center;
    font-size: 12px; font-weight: 900; letter-spacing: 0.04em;
  }}

  /* Story Mode (Spotify Wrapped Interactive Deck) */
  body.story-mode {{ overflow: hidden; height: 100vh; }}
  body.story-mode .topbar {{ display: none; }}
  body.story-mode .chapters-divider {{ display: none; }}
  body.story-mode .deck {{
    max-width: 100%; height: 100vh; padding: 0; gap: 0;
    align-items: center; justify-content: center; background: #060606;
  }}
  body.story-mode .slide {{
    display: none; width: min(92vw, 860px); max-height: 86vh; overflow-y: auto;
    min-height: min(76vh, 640px); animation: storyPop 0.34s cubic-bezier(0.2, 0.9, 0.2, 1);
  }}
  body.story-mode .slide.story-active {{ display: flex; }}
  @keyframes storyPop {{
    from {{ opacity: 0; transform: translateY(16px) scale(0.985); }}
    to {{ opacity: 1; transform: translateY(0) scale(1); }}
  }}
  .story-hud {{
    display: none; position: fixed; inset: 0; pointer-events: none; z-index: 120;
    flex-direction: column; justify-content: space-between; padding: 14px 18px;
  }}
  body.story-mode .story-hud {{ display: flex; }}
  .story-bars {{ display: flex; gap: 4px; width: min(92vw, 860px); margin: 0 auto; pointer-events: auto; }}
  .story-seg {{
    flex: 1; height: 4px; border-radius: 999px; background: rgba(255,255,255,0.22); cursor: pointer; overflow: hidden;
  }}
  .story-seg.done {{ background: rgba(255,255,255,0.85); }}
  .story-seg.current {{ background: var(--green); }}
  .story-controls {{
    width: min(92vw, 860px); margin: 0 auto; display: flex; justify-content: space-between; align-items: center;
    pointer-events: auto;
  }}
  .story-btn {{
    background: rgba(255,255,255,0.14); backdrop-filter: blur(10px); color: #fff; border: 1px solid rgba(255,255,255,0.2);
    border-radius: 999px; padding: 9px 18px; font-size: 13px; font-weight: 800; cursor: pointer;
  }}
  .story-btn:hover {{ background: var(--green); color: #0B0B0B; border-color: var(--green); }}
  .story-counter {{ font-family: var(--font-mono); font-size: 12px; font-weight: 800; color: rgba(255,255,255,0.72); }}

  /* Single Card Export Mode (?card=<id>) — zero-clip compact poster fit */
  body.export-card-mode {{ background: #0B0B0B; overflow: hidden; }}
  body.export-card-mode .topbar,
  body.export-card-mode .story-hud,
  body.export-card-mode .chapters-divider,
  body.export-card-mode .cover-cta-row,
  body.export-card-mode .slide {{ display: none !important; }}
  body.export-card-mode .deck {{ max-width: 100%; padding: 0; margin: 0; }}
  body.export-card-mode .slide.export-target {{
    display: flex !important; width: 100vw; height: 100vh; min-height: 100vh; max-height: 100vh;
    border-radius: 0; box-shadow: none; padding: 30px 28px; overflow: hidden;
  }}
  body.export-card-mode .month-big-num {{ font-size: 56px; }}
  body.export-card-mode .month-head-row {{ margin-bottom: 10px; }}
  body.export-card-mode .month-headline {{ font-size: 24px; margin-bottom: 8px; }}
  body.export-card-mode .month-summary {{ font-size: 13px; line-height: 1.48; }}
  body.export-card-mode .month-kpi-grid {{ grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; margin-top: 12px; }}
  body.export-card-mode .mkpi {{ padding: 10px 10px; border-radius: 12px; }}
  body.export-card-mode .mkpi strong {{ font-size: 18px; }}
  body.export-card-mode .month-split-box {{ margin-top: 10px; padding: 10px 12px; border-radius: 12px; }}
  body.export-card-mode .legend-row {{ margin-top: 6px; gap: 8px; font-size: 11px; }}
  body.export-card-mode .month-bottom-grid {{ grid-template-columns: 1fr; gap: 8px; margin-top: 10px; }}
  body.export-card-mode .month-topics-box,
  body.export-card-mode .month-highlight-box {{ padding: 11px 13px; border-radius: 12px; }}
  body.export-card-mode .month-highlight-box p {{ font-size: 12.5px; line-height: 1.45; }}
  body.export-card-mode .topic-pill {{ font-size: 11.5px; padding: 5px 10px; }}
  body.export-card-mode .box-kicker {{ margin-bottom: 6px; font-size: 10px; }}
  body.export-card-mode .letter-box {{ padding: 12px 16px; margin: 10px 0 14px; font-size: 12.5px; line-height: 1.5; }}
  body.export-card-mode .section-h2 {{ font-size: 28px; margin-bottom: 6px; }}
  body.export-card-mode .share-poster {{ padding: 18px 20px 16px; border-radius: 18px; max-width: 100%; }}
  body.export-card-mode .poster-top {{ margin-bottom: 10px; }}
  body.export-card-mode .poster-top strong {{ font-size: 22px; }}
  body.export-card-mode .poster-cols {{ grid-template-columns: 1fr 1fr; gap: 12px; }}
  body.export-card-mode .poster-col li {{ font-size: 12px; gap: 6px; }}
  body.export-card-mode .poster-stats {{ margin-top: 12px; padding-top: 10px; }}
  body.export-card-mode .poster-stats div strong {{ font-size: 18px; }}
  body.export-card-mode .poster-foot {{ margin-top: 10px; font-size: 11px; }}

  @media (max-width: 760px) {{
    .slide {{ padding: 28px 22px; min-height: auto; border-radius: 22px; }}
    .num-grid, .month-kpi-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
    .clock-split, .month-bottom-grid, .persona-grid, .streak-row, .poster-cols {{ grid-template-columns: 1fr; }}
  }}
  @media print {{
    .topbar, .story-hud, .cover-cta-row {{ display: none !important; }}
    body {{ background: #0E0E0E; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
    .slide {{ break-inside: avoid; page-break-inside: avoid; margin-bottom: 16px; }}
  }}
</style>
</head>
<body>
  <header class="topbar">
    <a class="brand-pill" href="#cover"><span class="brand-dot"></span>{esc(year)} AI WRAPPED</a>
    <nav class="month-nav" aria-label="月份快速跳转">
      <a href="#numbers" class="m-nav-pill active-m" data-jump-slide="numbers">总览</a>
      <a href="#apps" class="m-nav-pill active-m" data-jump-slide="apps">AI</a>
      {"".join(month_nav_links)}
      <a href="#persona" class="m-nav-pill active-m" data-jump-slide="persona">人格</a>
      <a href="#finale" class="m-nav-pill active-m" data-jump-slide="finale">总结卡</a>
    </nav>
    <div class="mode-switch" role="group" aria-label="视图切换">
      <button class="mode-btn active" id="btnScrollMode" type="button">☰ 逐月全景</button>
      <button class="mode-btn" id="btnStoryMode" type="button">▶ 卡片故事</button>
    </div>
  </header>

  <div class="story-hud" id="storyHud">
    <div class="story-bars" id="storyBars"></div>
    <div class="story-controls">
      <button class="story-btn" id="btnExitStory" type="button">✕ 返回全景</button>
      <div class="story-counter" id="storyCounter">1 / 20</div>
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
      <div class="slide-inner">
        <div class="kicker" style="background:rgba(30,215,96,0.16);color:#1ED760;">LOCAL-FIRST · ALL-AI YEAR IN REVIEW</div>
        <div class="cover-year">{esc(year)}</div>
        <div class="cover-wrapped">AI WRAPPED</div>
        <div class="cover-sticker">@{esc(uname)} · 12 个月完整档案</div>
        <p class="cover-sub">{esc(editorial.get("hero_subtitle"))}</p>
        <div class="cover-meta">
          <span class="meta-chip">✦ {t["ai_apps_used"]} 款 AI 软件</span>
          <span class="meta-chip">✦ {t["active_days"]} 个活跃日</span>
          <span class="meta-chip">✦ {t["active_months"]} / 12 个月点亮</span>
          <span class="meta-chip">✦ 人格 {esc(pers["code"])}</span>
        </div>
        <div class="cover-cta-row">
          <button class="cta-primary" id="btnStartStory" type="button">▶ 开启 Spotify 故事卡片</button>
          <a class="cta-ghost" href="#month-01">↓ 直接看 1–12 月逐月总结</a>
        </div>
      </div>
    </section>

    <!-- SLIDE 2: BIG NUMBERS -->
    <section class="slide slide-numbers" id="numbers" data-slide-id="numbers" data-slide-label="年度总览">
      {svg_motif("rings", "#0B0B0B")}
      <div class="slide-inner">
        <div class="kicker">THE BIG PICTURE · 年度体量</div>
        <div style="font-size:18px;font-weight:900;opacity:0.78;">这一年，你和 AI 一共来回交手了</div>
        <div class="big-hero-stat">{fmt_num(t["total_messages"])} 条</div>
        <div style="font-size:15px;font-weight:800;opacity:0.82;">
          覆盖 <strong>{t["sessions"]}</strong> 段独立对话 · 累计吞吐 <strong>{fmt_chars_cn(t["total_chars"])}</strong>{subagent_note}
        </div>
        <div class="num-grid">
          <div class="num-card"><span>你的提问</span><strong>{fmt_num(t["user_messages"])}</strong></div>
          <div class="num-card"><span>累计敲字</span><strong>{fmt_chars_cn(t["user_chars"])}</strong></div>
          <div class="num-card"><span>活跃天数</span><strong>{t["active_days"]} 天</strong></div>
          <div class="num-card"><span>全年峰值月</span><strong>{esc(peak_m_cn)}</strong></div>
        </div>
        <div class="spark-wrap">
          <div class="spark-title">
            <span>12 个月活跃节奏（点击任意月份直达当月总结）</span>
            <span>PEAK · {esc(peak_m_cn)} ({fmt_num(peak_m["messages"])}条)</span>
          </div>
          <div class="spark-chart">{"".join(month_spark_bars)}</div>
        </div>
      </div>
    </section>

    <!-- SLIDE 3: TOP AI APPS & MODELS -->
    <section class="slide slide-apps" id="apps" data-slide-id="apps" data-slide-label="AI 阵营">
      {svg_motif("stripes", "#FFFFFF")}
      <div class="slide-inner">
        <div class="kicker">YOUR TOP AI SQUAD · 年度 AI 阵营</div>
        <h2 class="section-h2">你的 Top {min(5, max(1, len(top_apps)))} AI 搭档</h2>
        <p class="section-lead">{esc(editorial.get("apps_commentary"))}</p>
        <div class="rank-list">{"".join(app_rows_html)}</div>
        {f'<div class="model-strip"><span style="font-size:12px;font-weight:900;opacity:0.6;margin-right:6px;">TOP 模型</span>{model_pills_html}</div>' if model_pills_html else ''}
      </div>
    </section>

    <!-- SLIDE 4: CLOCK & 3AM CLUB -->
    <section class="slide slide-clock" id="clock" data-slide-id="clock" data-slide-label="深夜高光">
      {svg_motif("dots", "#FF2E93")}
      <div class="slide-inner">
        <div class="kicker">LISTENING CLOCK · 作息与深夜高光</div>
        <h2 class="section-h2">每天 {clock["peak_hour"]:02d}:00 是你的灵感爆发点</h2>
        <p class="section-lead">{esc(editorial.get("clock_commentary"))}</p>
        {hourly_bars}
        <div class="clock-split">
          <div class="late-box">
            <div class="box-kicker">🌙 深夜高光时刻 (00:00–05:30 · 共 {clock["late_night_total"]} 条)</div>
            {"".join(late_cards_html)}
          </div>
          <div class="bday-box">
            <div class="box-kicker">🔥 年度爆肝日 · BUSIEST DAY</div>
            <div class="bday-date">{esc(bday["date"] or "—")}</div>
            <div class="bday-stat">单日 {fmt_num(bday["messages"])} 条消息 · {bday["sessions"]} 段对话</div>
            <div class="bday-sub">
              主力搭档：{esc(bday["top_app"] or "AI")}<br/>
              当天聚焦：{esc(" / ".join(bday["topics"][:3]) or "多主题冲刺")}<br/>
              最猛工作日：<strong>{esc(clock["peak_weekday"])}</strong>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- SLIDE 5: 365-DAY HEATMAP & STREAK -->
    <section class="slide slide-heat" id="heatmap" data-slide-id="heatmap" data-slide-label="热力图">
      <div class="slide-inner">
        <div class="kicker">CONSISTENCY · 365天活跃热力图</div>
        <h2 class="section-h2">你的每一个绿色方格，都是一次推进</h2>
        <div class="streak-row">
          <div class="streak-card">
            <span>最长连续打卡</span>
            <strong>{streak["days"]} 天</strong>
            <small>{esc(streak["start"])} → {esc(streak["end"])}</small>
          </div>
          <div class="streak-card">
            <span>最长单次深聊</span>
            <strong>{lsess.get("turns", 0)} 轮</strong>
            <small>{esc(lsess.get("date", ""))} · {esc(lsess.get("app", ""))} · {esc(str(lsess.get("title", ""))[:22])}</small>
          </div>
          <div class="streak-card">
            <span>平均每条提问</span>
            <strong>{int(round(t["avg_user_chars"]))} 字</strong>
            <small>{"擅长给足上下文" if t["avg_user_chars"] >= 110 else "主打短平快直给"}</small>
          </div>
        </div>
        <div class="heatmap-scroll">{heatmap_svg}</div>
      </div>
    </section>

    <!-- SLIDE 6: CATCHPHRASES & KEYWORDS -->
    <section class="slide slide-words" id="words" data-slide-id="words" data-slide-label="口头禅">
      {svg_motif("checker", "#0B0B0B")}
      <div class="slide-inner">
        <div class="kicker">AUDIO AURA · 你的 AI 口头禅与高频词</div>
        <h2 class="section-h2">今年你对 AI 说得最多的话</h2>
        <p class="section-lead">{esc(editorial.get("catchphrase_commentary"))}</p>
        <div class="sticker-wall">{"".join(cp_html)}</div>
        <div class="box-kicker" style="color:#0B0B0B;">年度高频领域 & 项目词云</div>
        <div class="kw-cloud">{kw_html or '<span class="kw-tag">持续探索</span>'}</div>
      </div>
    </section>

    <div class="chapters-divider">
      <h3>12 个月逐月档案 · MONTH BY MONTH</h3>
      <p>从 01 月到 12 月，每一个月都有属于它的主题色、战绩与高光时刻</p>
    </div>

    <!-- SLIDES 7..18: 12 MONTHS -->
    {"".join(month_sections_html)}

    <!-- SLIDE 19: AI PERSONALITY -->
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
          <div class="axes-wrap">
            {"".join(axes_html)}
          </div>
        </div>
      </div>
    </section>

    <!-- SLIDE 20: FINALE & SHAREABLE SUMMARY POSTER -->
    <section class="slide slide-finale" id="finale" data-slide-id="finale" data-slide-label="总结海报">
      {svg_motif("waves", "#1ED760")}
      <div class="slide-inner">
        <div class="kicker">THAT'S A WRAP · 年度收尾与分享卡</div>
        <h2 class="section-h2">致 {esc(year)} 年的 @{esc(uname)}</h2>
        <div class="letter-box">{esc(editorial.get("year_end_letter"))}</div>

        <div class="share-poster" id="summary-poster">
          <div class="poster-top">
            <strong>{esc(year)} AI WRAPPED</strong>
            <span>@{esc(uname)}</span>
          </div>
          <div class="poster-cols">
            <div class="poster-col">
              <h4>TOP AI APPS</h4>
              <ol>{poster_apps}</ol>
            </div>
            <div class="poster-col">
              <h4>TOP TOPICS</h4>
              <ol>{poster_topics}</ol>
            </div>
          </div>
          <div class="poster-stats">
            <div><span>总消息数</span><strong>{fmt_num(t["total_messages"])}</strong></div>
            <div><span>活跃天数</span><strong>{t["active_days"]} 天</strong></div>
            <div><span>峰值月份</span><strong>{esc(peak_m_cn)}</strong></div>
          </div>
          <div class="poster-foot">
            <span>人格 · {esc(pers["code"])} {esc(pers["title_cn"])}</span>
            <span>AI-WRAPPED</span>
          </div>
        </div>
      </div>
    </section>
  </main>

<script>
(() => {{
  const slides = Array.from(document.querySelectorAll('.slide'));
  const btnScroll = document.getElementById('btnScrollMode');
  const btnStory = document.getElementById('btnStoryMode');
  const btnStart = document.getElementById('btnStartStory');
  const btnExit = document.getElementById('btnExitStory');
  const btnPrev = document.getElementById('btnPrevSlide');
  const btnNext = document.getElementById('btnNextSlide');
  const barsEl = document.getElementById('storyBars');
  const counterEl = document.getElementById('storyCounter');
  let curIdx = 0;

  // Build story progress bars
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
  btnStart.addEventListener('click', () => {{ curIdx = 0; setMode(true); }});
  btnScroll.addEventListener('click', () => setMode(false));
  btnExit.addEventListener('click', () => setMode(false));
  btnPrev.addEventListener('click', () => showSlide(curIdx - 1));
  btnNext.addEventListener('click', () => showSlide(curIdx + 1));

  document.addEventListener('keydown', (e) => {{
    if (!document.body.classList.contains('story-mode')) return;
    if (e.key === 'ArrowRight' || e.key === ' ') {{ e.preventDefault(); showSlide(curIdx + 1); }}
    else if (e.key === 'ArrowLeft') {{ e.preventDefault(); showSlide(curIdx - 1); }}
    else if (e.key === 'Escape') {{ setMode(false); }}
  }});

  // Touch swipe in Story Mode
  let touchX = null;
  document.addEventListener('touchstart', (e) => {{ touchX = e.touches[0].clientX; }}, {{ passive: true }});
  document.addEventListener('touchend', (e) => {{
    if (touchX === null || !document.body.classList.contains('story-mode')) return;
    const dx = e.changedTouches[0].clientX - touchX;
    if (Math.abs(dx) > 45) showSlide(curIdx + (dx < 0 ? 1 : -1));
    touchX = null;
  }});

  // URL Query hooks for ?mode=story and ?card=<slide-id> (used by headless PNG exporter)
  const params = new URLSearchParams(window.location.search);
  const cardParam = params.get('card');
  if (cardParam) {{
    const target = slides.find(s => s.dataset.slideId === cardParam || s.id === cardParam);
    if (target) {{
      document.body.classList.add('export-card-mode');
      target.classList.add('export-target');
    }}
  }} else if (params.get('mode') === 'story') {{
    setMode(true);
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

    lines = [
        f"# {metrics['year']} AI WRAPPED · @{metrics['user_name']} 年度总结",
        "",
        f"> {editorial.get('hero_subtitle', '')}",
        "",
        "## 年度总览",
        "",
        f"| 指标 | 数据 |",
        f"| :--- | :--- |",
        f"| 对话总数 | **{t['sessions']:,}** 段 |",
        f"| 消息总数 | **{t['total_messages']:,}** 条（提问 {t['user_messages']:,} 次） |",
        f"| 累计字数 | **{fmt_chars_cn(t['total_chars'])}**（本人敲下 {fmt_chars_cn(t['user_chars'])}） |",
        f"| 活跃天数 / 月份 | **{t['active_days']} 天** / **{t['active_months']} 个月** |",
        f"| 最长连续打卡 | **{metrics['streak']['days']} 天**（{metrics['streak']['start']} → {metrics['streak']['end']}） |",
        f"| 全年峰值月份 | **{peak_m_cn}**（{metrics['peak_month']['messages']:,} 条消息） |",
        f"| 年度爆肝日 | **{metrics['busiest_day']['date']}**（{metrics['busiest_day']['messages']:,} 条消息） |",
        f"| 年度 AI 人格 | **`{p['code']}` · {p['title_cn']}** ({p['title_en']}) |",
        "",
        "## Top AI 搭档阵营",
        "",
    ]
    for i, a in enumerate(metrics["top_apps"][:5], 1):
        lines.append(f"{i}. **{a['label']}** — {a['messages']:,} 条消息 ({round(a['share']*100, 1)}%) · {a['sessions']} 段对话")
    if metrics["top_models"]:
        lines.append("")
        lines.append("**Top 模型**: " + " · ".join(f"`{m['model']}` ({round(m['share']*100)}%)" for m in metrics["top_models"][:5]))
    if metrics["top_catchphrases"]:
        lines.append("")
        lines.append("**年度口头禅**: " + " · ".join(f"「{c['phrase']}」×{c['count']}" for c in metrics["top_catchphrases"][:6]))

    lines.extend(["", "---", "", "## 12 个月逐月年终总结", ""])
    for m in metrics["months"]:
        mk = m["key"]
        idx = m["month"] - 1
        ed = m_ed.get(mk) or {}
        if not m["active"]:
            lines.append(f"### {mk}月 · {MONTH_NAMES_EN[idx]} — {ed.get('headline', '离线充电')}")
            lines.append(f"- 状态：未检测到本地聊天记录（可导入 ChatGPT / Claude / DeepSeek 导出包补全）")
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

    lines.extend([
        "---",
        "",
        f"## 致 {metrics['year']} 年的自己",
        "",
        editorial.get("year_end_letter", ""),
        "",
    ])
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Render Spotify Wrapped HTML & Markdown from AI Wrapped metrics")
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

    print(
        json.dumps(
            {
                "status": "ok",
                "html_path": str(html_path.resolve()),
                "markdown_path": str(md_path.resolve()),
                "year": metrics["year"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

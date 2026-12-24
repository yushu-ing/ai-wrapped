#!/usr/bin/env python3
"""Make a reproducible, populated 2026 report without opening any local history."""

import argparse
import datetime as dt
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "skills/ai-wrapped/scripts"))

import collect_chats as cc
import render_wrapped as rw


def example_metrics(first_month=7):
    apps = [
        ("codex", "Codex", "gpt-5.3-codex"),
        ("antigravity", "Antigravity", "gemini-3.1-pro"),
        ("claude-code", "Claude Code", "claude-opus-4-6"),
        ("pi-agent", "Pi Agent", "deepseek-v4-pro"),
        ("kimi-code", "Kimi Code", "kimi-k2.6"),
    ]
    sessions = []
    for month in range(first_month, 13):
        for day in range(1, 24):
            app, name, model = apps[(day+month) % len(apps) if day % 3 else 0]
            time = dt.datetime(2026, month, day, day*5%24, 13, tzinfo=dt.timezone.utc).timestamp()
            messages = []
            for turn in range(3+(day*month)%7):
                request = "能不能帮我检查这张月相日历，标出满月和新月？"
                messages.append(cc.MessageRec(time+60*turn, "user", request, model=model))
                messages.append(cc.MessageRec(time+60*turn+4, "assistant", "月相日历已经更新。" * 20, model=model))
            sessions.append(cc.SessionRec(app, name, f"demo-{month}-{day}", title=f"{month} 月的月相日历",
                                          project="MoonCalendar", messages=messages))
    return cc.aggregate_year(sessions, "2026", dt.timezone.utc, [], user_name="Demo")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=pathlib.Path)
    parser.add_argument("--all-active", action="store_true", help="Exercise both halves of each poster and reader layout")
    args = parser.parse_args()
    folder = args.folder
    folder.mkdir(parents=True, exist_ok=True)
    metrics = example_metrics(first_month=1 if args.all_active else 7)
    path = folder / "index.html"
    path.write_text(rw.render_html(metrics, rw.build_default_editorial(metrics)), encoding="utf-8")
    print(path)

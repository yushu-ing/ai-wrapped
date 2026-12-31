#!/usr/bin/env python3
"""Automated unit & end-to-end tests for ai-wrapped skill."""

from __future__ import annotations

import base64
import contextlib
import datetime as dt
import io
import json
import os
import pathlib
import re
import sqlite3
import struct
import sys
import tempfile
import unittest
import zipfile
import zlib
from unittest import mock

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent.parent / "skills/ai-wrapped/scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import collect_chats as cc  # noqa: E402
import export_cards as ec  # noqa: E402
import render_wrapped as rw  # noqa: E402


class TestCleanAndRedact(unittest.TestCase):
    def test_redacts_secrets_and_paths(self) -> None:
        raw = (
            "Check /Users/alice/Projects/app with key sk-proj-abc1234567890XYZ987654, "
            "nvapi-0qmcLNeZ9-amOMO2fDCcmamlYYy, gsk_CGTrIA9CWC4AxDKo6JJoWGdyb3FY, "
            "and token ghp_1234567890abcdefghijklmnop and mail alice@example.com"
        )
        safe = cc.redact_text(raw, redact_pii=False)
        self.assertNotIn("sk-proj-", safe)
        self.assertNotIn("nvapi-", safe)
        self.assertNotIn("gsk_", safe)
        self.assertNotIn("ghp_123456", safe)
        self.assertNotIn("/Users/alice", safe)
        self.assertIn("[REDACTED_API_KEY]", safe)
        self.assertIn("[REDACTED_GH_TOKEN]", safe)
        self.assertIn("alice@example.com", safe)

        safe_pii = cc.redact_text(raw, redact_pii=True)
        self.assertNotIn("alice@example.com", safe_pii)
        self.assertIn("[EMAIL]", safe_pii)

    def test_unwraps_antigravity_and_codex_wrappers(self) -> None:
        wrapped = (
            "<t3_code_instructions>long system prompt</t3_code_instructions>\n"
            "<user_request>\n帮我做一个 Spotify 排版的年终总结\n</user_request>\n"
            "<runtime_info>stuff</runtime_info>"
        )
        self.assertEqual(cc.clean_user_text(wrapped), "帮我做一个 Spotify 排版的年终总结")
        # Unclosed truncated <user_request>
        self.assertEqual(cc.clean_user_text("<user_request>\n被截断的提问内容"), "被截断的提问内容")
        # Truncated system instructions only
        self.assertEqual(cc.clean_user_text("<t3_code_instructions>\n## T3 Code interaction mode: Default"), "")
        # Cross-thread automated T3 message
        self.assertEqual(
            cc.clean_user_text("[T3 Code: the agent in T3 thread \"abc\" sent this message, not the user.] Do X"),
            "",
        )
        # Codex attached files wrapper
        codex_msg = "# Files mentioned by the user:\n## a.pdf: ~/a.pdf\n## My request for Codex:\n帮我改一下这个封面"
        self.assertEqual(cc.clean_user_text(codex_msg), "帮我改一下这个封面")

    def test_filters_boilerplate_only_prompts(self) -> None:
        self.assertEqual(cc.clean_user_text("<environment_context>cwd=/tmp</environment_context>"), "")
        self.assertEqual(cc.clean_user_text("# AGENTS.md instructions for /tmp\nhello"), "")


class TestWebExportParsers(unittest.TestCase):
    def test_chatgpt_zip_import(self) -> None:
        payload = [
            {
                "id": "cgpt-1",
                "title": "Build Audio Player",
                "create_time": 1770000000.0,
                "mapping": {
                    "n1": {
                        "message": {
                            "author": {"role": "user"},
                            "create_time": 1770000010.0,
                            "content": {"parts": ["帮我看看这段 SwiftUI 音频播放代码为什么报错"]},
                        }
                    },
                    "n2": {
                        "message": {
                            "author": {"role": "assistant"},
                            "create_time": 1770000040.0,
                            "metadata": {"model_slug": "gpt-5"},
                            "content": {"parts": ["问题是 AVAudioSession 没有激活。"]},
                        }
                    },
                },
            }
        ]
        with tempfile.TemporaryDirectory() as td:
            zpath = pathlib.Path(td) / "chatgpt-export.zip"
            with zipfile.ZipFile(zpath, "w") as zf:
                zf.writestr("conversations.json", json.dumps(payload))
            sessions = cc.collect_imported_path(zpath)
            self.assertEqual(len(sessions), 1)
            self.assertEqual(sessions[0].source_id, "chatgpt")
            self.assertEqual(sessions[0].title, "Build Audio Player")
            self.assertEqual(len(sessions[0].messages), 2)
            self.assertEqual(sessions[0].messages[1].model, "gpt-5")

    def test_claude_web_and_gemini_takeout(self) -> None:
        claude_data = [
            {
                "uuid": "cl-1",
                "name": "Architecture Review",
                "created_at": "2026-03-15T18:20:00Z",
                "chat_messages": [
                    {"sender": "human", "text": "直接改一下这个数据库索引设计", "created_at": "2026-03-15T18:20:05Z"},
                    {"sender": "assistant", "text": "建议增加联合索引。", "created_at": "2026-03-15T18:20:20Z"},
                ],
            }
        ]
        gemini_data = [
            {
                "header": "Gemini Apps",
                "title": "Prompted 帮我整理一下四月读书清单",
                "time": "2026-04-08T02:15:00Z",
            }
        ]
        c_sess = cc.parse_generic_export_json(claude_data, label_hint="Claude")
        g_sess = cc.parse_generic_export_json(gemini_data, label_hint="Gemini")
        self.assertEqual(len(c_sess), 1)
        self.assertEqual(c_sess[0].source_id, "claude-web")
        self.assertEqual(len(g_sess), 1)
        self.assertEqual(g_sess[0].source_id, "gemini-web")
        self.assertIn("四月读书清单", g_sess[0].messages[0].text)


class TestEndToEndAggregationAndRender(unittest.TestCase):
    def test_12_month_pipeline_and_editorial_render(self) -> None:
        tz = dt.timezone(dt.timedelta(hours=8))
        sessions = []
        # Populate months 1, 3, 7, 11, 12 across multiple AI tools (leaving other months empty to verify graceful offline handling)
        specs = [
            (1, 10, 14, "chatgpt", "ChatGPT", "gpt-5", "PodcastHelper", "帮我看看播客剪辑脚本怎么加速"),
            (3, 18, 2, "claude-code", "Claude Code", "claude-opus-4", "MacGPS", "直接改一下 SwiftUI 玻璃质感阴影，凌晨还在调"),
            (7, 5, 23, "codex", "Codex", "gpt-5.3-codex", "token-receipt", "帮我看看小票机热敏纸 58mm 怎么无灰底打印"),
            (7, 6, 1, "codex", "Codex", "gpt-5.3-codex", "token-receipt", "优化一下防双算代理对账逻辑"),
            (7, 7, 15, "antigravity", "Antigravity", "gemini-4-neon", "token-receipt", "直接改 README 补上 Windows 安装命令"),
            (11, 19, 3, "antigravity", "Antigravity", "gemini-4-neon", "ShotFlow", "帮我看看 OCR 框偏移的问题"),
            (12, 22, 21, "antigravity", "Antigravity", "gemini-4-neon", "ai-wrapped", "帮我做一个 Spotify 排版的 AI 年终总结 Skill"),
        ]
        for idx, (m, d, h, sid, slbl, model, proj, prompt) in enumerate(specs):
            ts = dt.datetime(2026, m, d, h, 30, tzinfo=tz).timestamp()
            sessions.append(
                cc.SessionRec(
                    source_id=sid,
                    source_label=slbl,
                    session_id=f"s-{idx}",
                    title=f"{proj} Session {idx}",
                    project=proj,
                    messages=[
                        cc.MessageRec(ts=ts, role="user", text=prompt, model=model),
                        cc.MessageRec(ts=ts + 30, role="assistant", text="好的，已经定位并修复完成。", model=model),
                    ],
                )
            )
        # Add a subagent session to ensure it is separated cleanly
        sub_ts = dt.datetime(2026, 7, 7, 16, 0, tzinfo=tz).timestamp()
        sessions.append(
            cc.SessionRec(
                source_id="codex",
                source_label="Codex",
                session_id="sub-1",
                is_subagent=True,
                messages=[cc.MessageRec(ts=sub_ts, role="user", text="automated child prompt")],
            )
        )

        metrics = cc.aggregate_year(
            all_sessions=sessions,
            year_arg="2026",
            tz=tz,
            source_inventory=[],
            user_name="TestUser",
        )
        self.assertEqual(metrics["totals"]["sessions"], 7)
        self.assertEqual(metrics["totals"]["subagent_sessions"], 1)
        self.assertEqual(metrics["totals"]["active_months"], 5)
        self.assertEqual(metrics["peak_month"]["month"], 7)
        self.assertEqual(metrics["streak"]["days"], 3)
        self.assertEqual(len(metrics["months"]), 12)
        self.assertFalse(metrics["months"][1]["active"])  # Feb empty
        self.assertTrue(metrics["months"][6]["active"])   # Jul active
        self.assertNotIn("personality", metrics)
        # v2.0 storytelling metrics
        self.assertEqual(metrics["opening_chat"]["app"], "ChatGPT")
        self.assertEqual(metrics["first_obsession"]["name"], "token-receipt")
        self.assertEqual(len(metrics["seasons"]), 4)
        self.assertTrue(len(metrics["mixtape_top10"]) >= 1)

        editorial = rw.merge_editorial(
            rw.build_default_editorial(metrics),
            {
                "months": {
                    "07": {"headline": "七月热敏小票大爆发", "vibe": "HOT BUILD"},
                }
            },
        )
        html_doc = rw.render_html(metrics, editorial)
        md_doc = rw.render_markdown(metrics, editorial)

        self.assertIn("2026", html_doc)
        self.assertIn("七月热敏小票大爆发", html_doc)
        self.assertIn('id="month-01"', html_doc)
        self.assertIn('id="month-12"', html_doc)
        self.assertIn('id="before-active"', html_doc)
        self.assertIn("intro-theater", html_doc)
        self.assertNotIn('id="panorama"', html_doc)
        self.assertNotIn('id="cover"', html_doc)
        self.assertNotIn('id="seasons"', html_doc)
        self.assertNotIn('id="starship"', html_doc)
        self.assertNotIn('id="crowns"', html_doc)
        self.assertNotIn('id="finale"', html_doc)
        self.assertNotIn('id="ada-stinger"', html_doc)
        self.assertIn('id="swat-modal"', html_doc)
        self.assertIn("flip-card", html_doc)
        self.assertIn('class="skyline"', html_doc)
        self.assertIn('class="flip-toggle rise"', html_doc)
        self.assertIn('class="wave-canvas"', html_doc)
        self.assertIn("data-count=", html_doc)
        self.assertIn("较上个活跃月", html_doc)
        self.assertIn("聊到忘了时间", html_doc)
        self.assertEqual(html_doc.count('class="tower"'), 12)
        self.assertEqual(html_doc.count('class="disc"'), 0)
        self.assertNotIn('id="closing"', html_doc)
        self.assertNotIn('id="persona"', html_doc)
        self.assertEqual(html_doc.count('class="trait rise"'), 0)
        # 3 base JPEGs + 1 card_pack_bg + 2 active news photos (months 01 & 03)
        self.assertEqual(html_doc.count("data:image/jpeg;base64,"), 6)
        self.assertTrue("requestAnimationFrame" in html_doc and "IntersectionObserver" in html_doc)
        self.assertFalse("setInterval(" in html_doc or "https://fonts." in html_doc)
        self.assertFalse(re.search(r'<(?:script|img|link)\b[^>]+(?:src|href)="https?://', html_doc))
        index = ec.CardIndex()
        index.feed(html_doc)
        self.assertEqual(index.ids[0], "opening")
        self.assertEqual(index.ids[-1], "share-card")
        self.assertNotIn("closing", index.ids)
        self.assertNotIn("persona", index.ids)
        self.assertEqual(ec.select_cards("months", index.ids), ["month-01", "month-03", "month-07", "month-11", "month-12"])
        self.assertNotIn("starship-log", index.ids)
        self.assertIn("story-mode", html_doc)
        for month in metrics["months"]:
            if month["active"]:
                self.assertIn(f'<template id="edition-month-{month["key"]}"', html_doc)
            else:
                self.assertNotIn(f'id="month-{month["key"]}"', html_doc)
        self.assertEqual(md_doc.count("月科技新闻**"), 6)
        self.assertNotIn("## 星舰飞行志", md_doc)
        self.assertIn("## 12 个月逐月年终总结", md_doc)


class TestV3Data(unittest.TestCase):
    @staticmethod
    def series(messages, year="2026", name="Tester"):
        session = cc.SessionRec("codex", "Codex", "s0", messages=messages, project="light-trails")
        return cc.aggregate_year([session], year, dt.timezone.utc, [], user_name=name)

    @staticmethod
    def msg(stamp, role="user", text="请看看这盏灯亮了吗"):
        ts = dt.datetime.fromisoformat(stamp).replace(tzinfo=dt.timezone.utc).timestamp()
        return cc.MessageRec(ts=ts, role=role, text=text)

    def test_night_towers_and_prompt_quotes_have_distinct_units(self):
        metrics = self.series([
            self.msg("2026-01-31T21:59"), self.msg("2026-01-31T22:00"),
            self.msg("2026-02-01T00:00", "assistant"),
            self.msg("2026-02-01T05:30"), self.msg("2026-02-01T05:31"),
        ])
        jan, feb = metrics["months"][:2]
        self.assertEqual((jan["night_messages"], feb["night_messages"]), (1, 2))
        self.assertEqual((jan["late_night_count"], feb["late_night_count"]), (0, 1))
        self.assertEqual((feb["assistant_messages"], feb["user_messages"]), (1, 2))
        self.assertEqual(metrics["top_apps"][0]["active_months"], [1, 2])
        self.assertEqual([q["time"] for q in metrics["clock"]["late_night_moments"]], ["05:30"])
        self.assertIn("凌晨 00:00–05:30 有 1 次用户提问", cc.build_prompt_digest(metrics))
        self.assertIn(f"还有<br><em>{rw.count(3)}</em> 条消息", rw.clock_card(metrics, rw.build_default_editorial(metrics)))
        tallies = re.findall(r'class="tower".*?<title[^>]*>(.*?)</title>', rw.night_city(metrics))
        self.assertEqual(tallies[:3], ["1 月 · 1 条", "2 月 · 2 条", "3 月 · 0 条"])
        # A v2 report has only prompt counts. Never re-label those as evening messages.
        for month in metrics["months"]:
            month.pop("night_messages")
        metrics["top_apps"][0].pop("active_months")
        ed = rw.build_default_editorial(metrics)
        self.assertIn("00:00–05:30 的提问", rw.clock_card(metrics, ed))
        self.assertIn("首次相遇于 1 月", rw.apps_card(metrics, ed))

    def test_short_first_message_and_single_session_back(self):
        data = self.series([self.msg("2026-05-01T10:42", text="你好"),
                            self.msg("2026-05-01T11:13", text="接下来我们能做些什么？")])
        card = rw.opening_card(data)
        self.assertIn("“你好”", card)
        self.assertEqual(data["first_obsession"]["first_time"], "10:42")
        self.assertIn("记得那段最长的对话吗", card)
        self.assertNotIn("反复回头", card)

    def test_rankings_keep_ties_and_count_beyond_the_display_limit(self):
        sessions = [
            cc.SessionRec(str(i), "App " + str(i), str(i), messages=[
                self.msg(f"2026-{m:02d}-01T12:00") for m in (1, 2, 3)])
            for i in range(12)
        ]
        data = cc.aggregate_year(sessions, "2026", dt.timezone.utc, [], user_name="Tester")
        self.assertEqual(data["totals"]["ai_apps_used"], 12)
        self.assertEqual(len(data["top_apps"]), 10)
        self.assertFalse(data["hidden_companion"])
        self.assertFalse(data["rising_shift"])

    def test_rising_share_uses_full_counts_beyond_monthly_top_five(self):
        sessions = []
        for i in range(6):
            msgs = [self.msg("2026-01-01T13:00")] * (10 if i < 5 else 5)
            if i == 5:
                msgs += [self.msg("2026-02-01T13:00")] * 10
            sessions.append(cc.SessionRec(str(i), "App " + str(i), str(i), messages=msgs))
        data = cc.aggregate_year(sessions, "2026", dt.timezone.utc, [], user_name="Tester")
        self.assertEqual(data["rising_shift"]["early_pct"], 9.1)
        self.assertEqual(data["rising_shift"]["late_pct"], 100.0)

    def test_leap_year_heatmap_and_last_day_of_each_month(self):
        data = self.series([self.msg("2024-02-29T11:00"), self.msg("2024-12-31T18:12")], "2024")
        chart = rw.render_heatmap_svg(data)
        self.assertEqual(chart.count("<rect "), 366)
        self.assertEqual(re.findall(r'data-en="([A-Z]{3})"', chart), rw.MONTH_NAMES_SHORT)
        self.assertEqual(re.findall(r'>(\d+)月</text>', chart), [str(i) for i in range(1,13)])
        self.assertIn("2024-02-29 · 1 条消息", chart)
        self.assertIn("2024-12-31 · 1 条消息", chart)
        tracks = rw.light_tracks(data)
        self.assertEqual(tracks.count('class="light"'), 2)
        self.assertIn("2 月 28–29 日 · 1 条", tracks)
        self.assertIn("12 月 28–31 日 · 1 条", tracks)
        self.assertEqual(tracks.count('data-to="month-'), 12)

    def test_all_time_folds_dates_without_losing_leap_day(self):
        data = self.series([self.msg("2024-02-29T23:00"), self.msg("2024-03-01T11:00"),
                            self.msg("2025-03-01T15:12")], "all")
        self.assertEqual(rw.calendar_counts(data), {"02-29": 1, "03-01": 2})
        self.assertIn("历年同日合计", rw.heatmap_card(data))
        doc = rw.render_html(data, rw.build_default_editorial(data))
        self.assertIn("历年 AI 报告", doc)
        self.assertNotIn("ALL-TIME 年的你", doc)
        self.assertNotIn("首次相遇于", doc)

    def test_empty_report_and_missing_art(self):
        data = self.series([])
        ed = rw.build_default_editorial(data)
        self.assertEqual(rw.light_tracks(data).count('class="light"'), 0)
        self.assertEqual(rw.render_heatmap_svg(data).count("<rect "), 365)
        self.assertIn("等待第一位搭档", rw.apps_card(data, ed))
        self.assertFalse(hasattr(rw, "closing_card"))
        self.assertFalse(hasattr(rw, "personality_card"))
        self.assertNotIn("年度 AI 人格", rw.render_markdown(data, ed))
        self.assertNotIn("0 个日子", ed["year_end_letter"])
        doc = rw.render_html(data, ed)
        # v8 collapses all 12 empty 2026 months into ONE dense before-active fast-forward slide
        self.assertIn('id="before-active"', doc)
        self.assertIn('bf-timeline is-dense', doc)
        self.assertNotIn('id="month-01"', doc)
        self.assertNotIn('class="jump-active ', doc)
        self.assertNotIn('id="models"', doc)
        self.assertNotIn('id="crowns"', doc)
        self.assertNotIn('id="families"', doc)
        self.assertNotIn('id="spend"', doc)
        self.assertNotIn('id="launches"', doc)
        self.assertNotIn('id="orchestration"', doc)
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(rw, "ASSETS", pathlib.Path(folder)):
            self.assertEqual(rw.embedded_art(), "")

    def test_sensitive_fragments_and_unsafe_markup_stay_out_of_cards(self):
        secret = "x" * 16
        msg = "加上插图，api：" + secret
        self.assertNotIn(secret, cc.redact_text(msg))
        data = self.series([self.msg("2026-03-01T21:00", text=msg)], name="</title><script>alert(3)</script>")
        ed = rw.merge_editorial(rw.build_default_editorial(data), {
            "months": {"3": {"headline": '<img src=x onerror="bad">', "topics": ["Tea & coffee", "A < B"]}},
        })
        doc = rw.render_html(data, ed)
        self.assertEqual(doc.count("<script>"), 1)
        self.assertTrue("&lt;img src=x" in doc and "Tea &amp; coffee" in doc)
        self.assertFalse(secret in doc or secret in rw.render_markdown(data, ed))
        self.assertIn("加上插图", rw.opening_card(data))
        self.assertNotIn(secret, rw.excerpt(msg))

    def test_cutoff_is_inclusive_and_preserves_editorial(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(cc, "collect_t3_titles", return_value={}):
            out = pathlib.Path(folder)
            editorial = out / "editorial.json"
            editorial.write_text('{"note":"preserve"}', encoding="utf-8")
            session = cc.SessionRec("test", "Test", "s", messages=[
                self.msg("2026-08-01T05:29"), self.msg("2026-08-01T05:30"), self.msg("2026-08-01T05:31"),
            ])
            src = out / "input.json"
            src.write_text("[]")
            with mock.patch.object(cc, "collect_imported_path", return_value=[session]), contextlib.redirect_stdout(io.StringIO()):
                result = cc.main(["--sources", "none", "--year", "2026", "--tz", "UTC", "--import", str(src),
                                  "--as-of", "2026-08-01T05:30:00+00:00", "--out", folder])
            self.assertEqual(result, 0)
            self.assertEqual(json.loads((out / "raw-metrics.json").read_text(encoding="utf-8"))["totals"]["total_messages"], 2)
            self.assertEqual(editorial.read_text(encoding="utf-8"), '{"note":"preserve"}')


class TestV3Export(unittest.TestCase):
    def test_layout_attributes_are_not_animated(self):
        styles = (rw.ASSETS / "report.css").read_text(encoding="utf-8")
        scripts = (rw.ASSETS / "report.js").read_text(encoding="utf-8")
        self.assertIn("prefers-reduced-motion", styles)
        self.assertIn(".export .slide.export-target", styles)
        self.assertIn("rotateY(180deg)", styles)
        forbidden = re.compile(r"\b(?:width|height|top|left|margin|padding|filter|all)\b")
        for rule in re.findall(r"@keyframes.*?\}\s*\}", styles, re.S):
            self.assertFalse(forbidden.search(rule), rule)
        for rule in re.findall(r"transition:\s*([^;}]+)", styles):
            self.assertFalse(forbidden.search(rule), rule)
        self.assertFalse(re.search(r"style\.(?:width|height|margin|padding|top|left|filter)\s*=", scripts))
        self.assertIn("reel.animate(", scripts)
        self.assertIn("slide.querySelectorAll('.counter')", scripts)
        self.assertIn("getContext('webgl2'", scripts)
        self.assertIn("getContext('webgl'", scripts)
        self.assertIn("Math.pow(1-t,3)", scripts)
        self.assertIn("content-visibility: auto", styles)
        self.assertIn("translate3d", scripts)
        for frame in ("draw", "record", "frame", "motionTick"):
            body = re.search(rf"\b{frame}\(\w+\) \{{(.*?)\n +\}}\n", scripts, re.S)
            self.assertIsNotNone(body, frame)
            self.assertNotRegex(body.group(), r"\.textContent\s*=|\.offset\w+|\.getBoundingClientRect\(")
        art = rw.embedded_art()
        self.assertNotIn(":root", art)
        self.assertEqual(art.count("data:image/jpeg;base64,"), 3)
        self.assertEqual(art.count("data:image/webp;base64,"), 3)

    def test_netease_palette_and_cinema_loops(self):
        styles = (rw.ASSETS / "report.css").read_text(encoding="utf-8")
        # Zero tea-stain brown / murky ochre hexes
        for bad in ("#24150d", "#713a21", "#775109", "#fae6cf"):
            self.assertNotIn(bad, styles.lower())
            self.assertFalse(any(bad in "".join(t).lower() for t in rw.MONTH_THEMES))
        # Deduplicated 4090 Cycles 60fps loops payload (v8 slimmed to 3 ambient + 1 pack) & opt-out
        loops_tag = rw.embedded_cinema_loops(True)
        self.assertIn('id="cinema-3d"', loops_tag)
        payload = json.loads(re.search(r">(\{.*\})<", loops_tag).group(1))
        self.assertEqual(set(payload.keys()), set(rw.CINEMA_LOOPS) | {rw.PACK_VIDEO})
        self.assertEqual(len(payload), 4)
        self.assertEqual(rw.embedded_cinema_loops(False), "")
        data = TestV3Data.series([TestV3Data.msg("2026-10-12T23:30", text="做一个网易云风格年度报告")])
        ed = rw.build_default_editorial(data)
        doc_with = rw.render_html(data, ed, include_video=True)
        doc_without = rw.render_html(data, ed, include_video=False)
        self.assertIn('id="cinema-3d"', doc_with)
        self.assertEqual(doc_with.count('<video class="cinema-bg"'), 4)
        self.assertEqual(doc_with.count('<video class="pack-video"'), 1)
        self.assertEqual(doc_with.count('aria-hidden="true"></video>'), 5)
        self.assertEqual(doc_with.count('data-loop="hero_horizon"'), 1)
        self.assertEqual(doc_with.count('data-loop="crystal_vinyl"'), 2)
        self.assertEqual(doc_with.count('data-loop="night_moon_sky"'), 1)
        self.assertIn('data-loop="crystal_vinyl"', doc_with.split('</dialog>')[0])
        for key, encoded in payload.items():
            fname = (key + ".mp4") if key == rw.PACK_VIDEO else (key + "_loop.mp4")
            source = rw.ASSETS / "cinema3d" / fname
            self.assertEqual(base64.b64decode(encoded), source.read_bytes())
            self.assertEqual(doc_with.count(encoded), 1)
        self.assertIn('id="share-card"', doc_without)
        self.assertIn(base64.b64encode((rw.ASSETS / "art/hero_horizon.jpg").read_bytes()).decode(), doc_without)
        self.assertNotIn('id="cinema-3d"', doc_without)
        self.assertEqual(doc_without.count("<video "), 0)

    def test_png_verification_rejects_flat_capture(self):
        def chunk(name, content):
            return struct.pack(">I", len(content)) + name + content + struct.pack(">I", zlib.crc32(name+content))
        def picture(row):
            return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB",4,2,8,2,0,0,0)) +
                    chunk(b"IDAT", zlib.compress((b"\0"+row)*2)) + chunk(b"IEND",b""))
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "test.png"
            path.write_bytes(picture(bytes(12)))
            self.assertEqual(ec.png_size(path), (4, 2))
            self.assertFalse(ec.has_picture(path))
            path.write_bytes(picture(bytes(11) + b"\x80"))
            self.assertTrue(ec.has_picture(path))
            original = path.read_bytes()
            ec.credit_news_image(path)
            credited = path.read_bytes()
            self.assertTrue(ec.has_picture(path))
            self.assertIn(b"iTXtCopyright\x00", credited)
            self.assertIn(b"Steve Jurvetson", credited)
            self.assertIn(b"creativecommons.org/licenses/by/2.0/", credited)
            self.assertTrue(credited.endswith(original[33:]))
            path.write_bytes(b"bad")
            self.assertFalse(ec.has_picture(path))
            self.assertIsNone(ec.png_size(path))

    def test_invalid_selection_stale_images_and_partial_failure(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(ec, "find_browser", return_value="chrome"):
            source = pathlib.Path(folder) / "index.html"
            source.write_text('<section id="cover" class="slide"></section><section class="slide" id="finale"></section>')
            with mock.patch.object(ec, "export_card", side_effect=[True,False]) as render, \
                    contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(ec.main(["--html", str(source), "--cards", "all", "--preset", "story"]), 1)
                self.assertEqual(render.call_count, 2)
                self.assertEqual(json.loads(output.getvalue())["failed"], ["finale"])
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                ec.main(["--html", str(source), "--cards", "missing"])
            stale = pathlib.Path(folder) / "stale.png"
            stale.write_bytes(b"old image")
            with mock.patch.object(ec.subprocess, "run", return_value=mock.Mock(returncode=0)):
                self.assertFalse(ec.export_card("chrome",source,"cover",stale,(1080,1440)))
            self.assertEqual(stale.read_bytes(), b"old image")



class TestClaudeRadar(unittest.TestCase):
    utc = dt.timezone.utc
    base = dt.datetime(2026, 4, 1, 12, tzinfo=utc).timestamp()

    @staticmethod
    def session(*messages, sid="codex"):
        return cc.SessionRec(sid, "Local", "a", messages=list(messages))

    def test_no_claim_for_news_questions_negation_quotes_or_missing_legacy_field(self):
        samples = [
            "朋友说我的 Claude 号挂了，其实是他说自己的", "我的 Claude 账号没有被封",
            "我没有被 Claude 封过", "如果我的 Claude 被封了怎么办？", "如何避免 Claude 封号",
            "网上都说 Claude 最近封号了", "请翻译 My Claude account was suspended.",
            "My friend says Anthropic banned me", "What does Claude account_suspended mean?",
            "我想替 Claude 加个封号检测，看看他被封过几次", "我的 Claude 封面图做好了吗",
            "我看到别人转发的新闻，Claude 把我封号了", "我被别的平台封号了，能换 Claude 吗",
            "Claude 账号封号怎么办？", "克劳德的号被封了", "Gemini API error: account disabled",
        ]
        messages = [cc.MessageRec(self.base+i, "user", s) for i,s in enumerate(samples)]
        messages.append(cc.MessageRec(self.base, "assistant", "我的 Claude 号被封了"))
        child = self.session(cc.MessageRec(self.base, "user", "Claude banned me"))
        child.is_subagent = True
        data = cc.aggregate_year([self.session(*messages),child], "2026", self.utc, [], include_subagents=True)
        self.assertEqual(data["claude_bans"], {
            "detected_incidents": 0, "confirmed_error_logs": 0, "chat_mentions": 0,
            "manual_override": None, "claude_used": False, "claude_messages": 0, "incidents": [],
        })
        radar = rw.ban_radar(data)
        self.assertIn('data-claude-used="false"', radar)
        self.assertIn('data-brand="claude"', radar)
        self.assertIn("未检测到本地 Claude 使用记录", radar)
        self.assertIn("未用过不计入 0 封号", radar)
        self.assertIn("未检测到本地 Claude 使用记录", rw.render_markdown(data, rw.build_default_editorial(data)))
        # When Claude WAS actually used (e.g. claude-code session or claude-* model) with 0 bans, show 0 bans honestly
        used_session = self.session(cc.MessageRec(self.base, "user", "帮我重构代码", model="claude-opus-4-6"), sid="claude-code")
        used_data = cc.aggregate_year([used_session], "2026", self.utc, [])
        self.assertTrue(used_data["claude_bans"]["claude_used"])
        self.assertEqual(used_data["claude_bans"]["claude_messages"], 1)
        used_radar = rw.ban_radar(used_data)
        self.assertIn('data-claude-used="true"', used_radar)
        self.assertIn('data-final="0"', used_radar)
        self.assertIn("仅据本机", used_radar)
        self.assertIn("本地检测到 0 次 Claude 封号", rw.render_markdown(used_data, rw.build_default_editorial(used_data)))
        data.pop("claude_bans")
        self.assertEqual(rw.ban_radar(data), "")
        self.assertNotIn("封号雷达", rw.render_markdown(data, rw.build_default_editorial(data)))

    def test_chat_clustering_order_boundaries_and_mixed_languages(self):
        samples = [
            "我的 Claude 号被封了，求助", "我以前Claude号被封了", "我被Claude封",
            "Claude 把我给封了", "我的克劳德账号又挂了", "my Anthropic account has been suspended",
            "Claude banned me", "I was banned by Anthropic", "我又被 Claude 封号了",
            "Claude: Your organization has been disabled.",
        ]
        messages = [cc.MessageRec(self.base+i, "user", s) for i,s in enumerate(samples)]
        messages.extend([
            cc.MessageRec(self.base + 72*3600, "user", "我的 Claude 账号已被封禁"),
            cc.MessageRec(self.base + 72*3600+1, "user", "Claude 报错 account_suspended"),
            cc.MessageRec(self.base + 9*86400, "assistant", "API Error: 403 Anthropic your account has been disabled"),
        ])
        data = cc.detect_claude_bans([self.session(*reversed(messages))], 2026, self.utc)
        self.assertEqual(data["chat_mentions"], len(samples)+2)
        self.assertEqual(data["confirmed_error_logs"], 1)
        self.assertEqual(data["detected_incidents"], 3)
        self.assertEqual([e["date"] for e in data["incidents"]], ["2026-04-01","2026-04-04","2026-04-10"])
        radar = rw.ban_radar({"claude_bans":data,"target_year_int":2026})
        self.assertIn("疑似被 Claude 封号", radar)
        self.assertIn("高危幸存者", radar)
        self.assertIn("04/10", radar)

    def test_debug_project_and_chat_evidence_with_cutoff_and_timezone(self):
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp)
            (root/"debug").mkdir()
            (root/"projects/demo/sub").mkdir(parents=True)
            (root/"debug/record.txt").write_text(
                "2026-29-95T08:30:00Z [ERROR] Your account has been disabled\n"
                "2025-12-30T08:30:00Z [ERROR] Your account has been disabled\n"
                "2025-12-31T16:00:00Z [ERROR] 403 Your organization has been disabled, contact private@example.net\n"
                "2026-01-02T11:00:00Z [DEBUG] prompt: API Error: your account has been disabled\n"
                "2026-03-05T01:00:00Z [USER] Anthropic account_suspended\n"
                "2026-04-14T10:32:00Z [ERROR] Caught exception: account_suspended\n",
                encoding="utf-8")
            stamp = "2026-02-28T18:22:00Z"
            error = "API Error: 403 Your account has been disabled"
            records = [
                {"type":"user","message":{"content":error}},
                {"type":"assistant","message":{"content":"For example, your account has been disabled."}},
                {"type":"assistant","isSidechain":True,"error":"account_suspended"},
                {"type":"assistant","isApiErrorMessage":True,
                 "message":{"content":[{"type":"text","text":error}]}},
                {"type":"system","subtype":"api_error","error":{"message":"Your account has been disabled"}},
            ]
            events = [json.dumps(dict(row, timestamp=stamp)) for row in records]
            (root/"projects/demo/sub/log.jsonl").write_text("not json account_suspended\n"+"\n".join(events),encoding="utf-8")
            zone = dt.timezone(dt.timedelta(hours=8))
            logs = list(cc.claude_log_errors(zone, root))
            self.assertEqual(len(logs), 5)
            sessions = [
                self.session(cc.MessageRec(cc.parse_timestamp("2026-02-27T13:14:00Z"),"user","我的 Claude 号挂了")),
                self.session(cc.MessageRec(cc.parse_timestamp(stamp),"assistant",error),sid="claude-code"),
            ]
            data = cc.aggregate_year(sessions, "2026", zone, [], claude_errors=logs, cutoff=cc.parse_timestamp(stamp))
            radar = data["claude_bans"]
            self.assertEqual(radar["confirmed_error_logs"], 2)
            self.assertEqual(radar["chat_mentions"], 1)
            self.assertEqual(radar["detected_incidents"], 2)
            self.assertEqual([(e["date"], e["source"], e["kind"]) for e in radar["incidents"]], [
                ("2026-01-01", "claude-debug", "error_log"), ("2026-03-01", "claude-project", "error_log")])
            self.assertNotIn("private@", json.dumps(radar))
            radar["incidents"][0]["snippet"] = "PRIVATE_EVIDENCE_DO_NOT_PUBLISH"
            ed = rw.build_default_editorial(data)
            for text in (rw.render_html(data,ed,False),rw.render_markdown(data,ed),cc.build_prompt_digest(data)):
                self.assertNotIn("PRIVATE_EVIDENCE", text)
                self.assertIn("Claude 封号雷达", text)
            self.assertEqual(data["totals"]["total_messages"], 2)

    def test_manual_override_replaces_total_even_at_zero_and_honors_source_filter(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(cc,"collect_t3_titles",return_value={}), \
                mock.patch.object(cc,"claude_log_errors") as logs, contextlib.redirect_stdout(io.StringIO()):
            args = ["--sources","none","--year","2026","--tz","UTC","--out",tmp]
            for count in (0, 4):
                self.assertEqual(cc.main(args+["--claude-bans",str(count)]),0)
                data = json.loads((pathlib.Path(tmp)/"raw-metrics.json").read_text(encoding="utf-8"))
                self.assertEqual(data["claude_bans"]["manual_override"],count)
                data["claude_bans"]["detected_incidents"] = 2
                self.assertIn(f'data-final="{count}"',rw.ban_radar(data))
                self.assertIn(f"手动记录 Claude 封号 {count} 次",rw.ban_radar(data,markdown=True))
                self.assertIn("手动指定总数",cc.build_prompt_digest(data))
            logs.assert_not_called()
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                cc.main(args+["--claude-bans","-1"])


class TestV6Story(unittest.TestCase):
    @staticmethod
    def report(months=(7, 8, 9, 10, 11, 12), year="2026", edits=None):
        msgs = [TestV3Data.msg(f"{year}-{n:02}-01T13:00") for n in months]
        metrics = TestV3Data.series(msgs, year)
        ed = rw.merge_editorial(rw.build_default_editorial(metrics), edits)
        return rw.render_html(metrics, ed, include_video=False)

    @staticmethod
    def sections(doc):
        return dict(re.findall(r'<section id="([\w-]+)"(.*?)</section>', doc, re.S))

    @staticmethod
    def templates(doc):
        return dict(re.findall(r'<template id="([\w-]+)"[^>]*>(.*?)</template>', doc, re.S))

    def test_each_month_gets_its_own_issue_or_headline(self):
        doc = self.report()
        cards = self.sections(doc)
        editions = self.templates(doc)
        ids = list(cards)
        self.assertEqual(ec.select_cards("months", ids), [f"month-{i:02}" for i in range(7, 13)])
        self.assertEqual(ec.select_cards("news", ids), [])
        self.assertEqual(set(rw.ISSUES), {f"{i:02}" for i in range(1, 13)})
        # Months 1..6 (inactive) collapse into ONE before-active fast-forward slide
        self.assertIn("before-active", cards)
        for n in range(1, 7):
            self.assertNotIn(f"month-{n:02}", cards)
            self.assertIn(f">{n:02}<", cards["before-active"])
        # Active months 7..12 each have an inline .month-dispatch bar AND on-demand full bilingual <template>
        for n in range(7, 13):
            key = f"{n:02}"
            page = cards[f"month-{key}"]
            self.assertIn('class="kpis rise"', page)
            self.assertIn('class="month-dispatch rise"', page)
            self.assertIn('class="issue-toggle md-btn"', page)
            tpl = editions[f"edition-month-{key}"]
            self.assertEqual(tpl.count('class="issue-month"'), 1)
            self.assertIn(f'>{key} 月<', tpl)
            for lang in ("zh", "en"):
                article = rw.ISSUES[key][lang]
                self.assertGreaterEqual(len(article["paragraphs"]), 2)
                self.assertIn(rw.esc(article["title"]), re.sub(r"<[^>]+>", "", tpl))
        self.assertIn("养龙虾", cards["before-active"])
        self.assertIn("重返月球", cards["before-active"])
        self.assertIn("iPhone Duo", editions["edition-month-09"])
        self.assertIn("GTA VI", editions["edition-month-11"])
        self.assertIn("High-NA EUV", editions["edition-month-07"])
        self.assertEqual(list(cards)[-1], "share-card")
        self.assertNotIn("closing", cards)
        self.assertNotIn("persona", cards)
        self.assertIn('id="swat-modal"', doc)
        for i, page in enumerate(cards.values(), 1):
            self.assertIn(f">{i:02} / {len(cards):02}<", page)

    def test_news_photos_shared_across_languages_and_scoped_to_their_article(self):
        doc = self.report()  # active months 7..12 -> no Jan..May news photos embedded (saves ~345 KB!)
        all_active = self.report(range(1, 13))
        all_editions = self.templates(all_active)
        other_year = self.report((), year="2024")
        custom = self.report(range(1, 13), edits={"months": {"01": {"chronicle": False}, "02": {"chronicle": "本月自定义"}}})
        for key, rel in rw.NEWS_PHOTOS.items():
            month = int(key)
            data = (rw.ASSETS / rel).read_bytes()
            self.assertTrue(data.startswith(b"\xff\xd8"))
            encoded = base64.b64encode(data).decode("ascii")
            self.assertEqual(doc.count(encoded), 0)
            self.assertEqual(all_active.count(encoded), 1)
            self.assertEqual(all_editions[f"edition-month-{key}"].count(f'data-photo="{key}"'), 2)
            self.assertNotIn(encoded, other_year)
            self.assertEqual(encoded in custom, month > 2)
        for unillustrated in ("06", "07"):
            self.assertNotIn('class="news-hero"', all_editions[f"edition-month-{unillustrated}"])
        self.assertNotIn('class="news-hero"', other_year)
        self.assertNotIn('SpaceX Starship ignition during IFT-5', other_year)
        self.assertEqual(set(rw.NEWS_PHOTOS), {"01", "02", "03", "04", "05"})
        self.assertIn("NASA 公共领域实拍", all_editions["edition-month-04"])
        self.assertIn("NASA Public Domain", all_editions["edition-month-04"])
        self.assertIn("第 5 飞资料图", all_editions["edition-month-05"])
        self.assertIn("Flight 5 archive", all_editions["edition-month-05"])
        self.assertIn("第 12 飞", all_editions["edition-month-05"])
        self.assertIn("Codex CLI 产品资料图", all_editions["edition-month-02"])
        index = ec.CardIndex()
        index.feed(all_active)
        self.assertEqual(index.illustrated, {f"month-{k}" for k in rw.NEWS_PHOTOS})
        self.assertTrue(index.illustrated_card("month-04", "full"))
        self.assertTrue(index.illustrated_card("month-05", "full"))
        self.assertFalse(index.illustrated_card("month-05", "auto"))
        self.assertFalse(index.illustrated_card("month-06", "full"))
        for term in ("NASA Public Domain", "CC BY 2.0", "Steve Jurvetson", "Apache License", "OpenClaw Foundation", "Nous Research"):
            self.assertIn(term, all_active)
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(rw, 'ASSETS', pathlib.Path(tmp)):
            self.assertNotIn('class="news-hero"', rw.issue_card(2, "2026", rw.ISSUES["02"]))

    def test_first_active_shortcuts_and_navigation_across_gaps(self):
        doc = self.report((4, 8))
        cards = self.sections(doc)
        self.assertNotIn('jump-intro', doc)
        self.assertIn('jump-bf" data-to="month-04"', cards["before-active"])
        self.assertEqual(doc.count('class="active-month"'), 2)
        self.assertEqual(doc.count('class="quiet-month"'), 0)
        self.assertTrue(set(re.findall(r'data-to="([^"]+)"', doc)) <= cards.keys())

    def test_dated_editions_highlight_literal_phrases_in_either_format(self):
        dates = ("05–30", "05–19", "04–20", "01–26", "13–28", "08–30",
                 "01–28", "09–16", "03–29", "06–26", "12–23", "01–24")
        for month, day in enumerate(dates, 1):
            issue = rw.ISSUES[f"{month:02d}"]
            prefix = f"2026.{month:02d}"
            date = prefix + "." + day
            self.assertEqual(issue["date"], date)
            layout = rw.issue_card(month, "2026", issue)
            self.assertEqual(layout.count(f'<span class="press-date">{date}</span>'), 1)
            for lang in ("zh", "en"):
                article = issue[lang]
                plain = re.sub(r"<[^>]+>", "", layout)
                for line in article["paragraphs"]:
                    self.assertIn(rw.esc(line), plain)
                expected = [w for w in article["focus"] if w in "".join(article["paragraphs"])]
                self.assertIn(len(expected), (1, 2, 3))
                for phrase in expected:
                    self.assertIn(f'<mark class="hl">{rw.esc(phrase)}</mark>', layout)
        active = self.report(range(1, 13))
        self.assertEqual(active.count('<template id="edition-month-'), 12)
        # v8.6 compressed deck: opening + numbers + apps + clock + heatmap + words + mixtape + 12 months + share-card = 20
        self.assertEqual(len(self.sections(active)), 20)
        self.assertNotIn('id="edition-month-', self.report(()))
        self.assertIn("8 月 13 日", rw.ISSUES["08"]["zh"]["brief"])
        self.assertIn("老梗", rw.ISSUES["09"]["zh"]["brief"])
        for lang in ("zh", "en"):
            october = rw.ISSUES["10"][lang]
            self.assertIn("722", october["brief"])
            self.assertTrue(any("722" in phrase for phrase in october["focus"]))
            for term in ("372", "7/8", "Lean", "Mathocalypse", "Gemini 4 Argon", "GPT-6.1 Terra"):
                self.assertIn(term, "".join(october["paragraphs"]))
        for month, expected in {"09": ("186", "Lean 4"), "11": ("Valiant", "Alpöge"), "12": ("BSD", "150")}.items():
            for lang in ("zh", "en"):
                for term in expected:
                    self.assertIn(term, rw.ISSUES[month][lang]["dispatch"])

    def test_six_posters_and_six_reader_layouts_follow_the_calendar(self):
        active = self.report(range(1, 13))
        posters = self.sections(active)
        self.assertEqual(len(set(rw.POSTER_LAYOUTS)), 6)
        self.assertEqual(len(set(rw.READER_LAYOUTS)), 6)
        for month in range(1, 13):
            key = f"month-{month:02}"
            poster = posters[key]
            layout = rw.READER_LAYOUTS[(month-1) % 6]
            self.assertIn(f'data-layout="{rw.POSTER_LAYOUTS[(month-1) % 6]}"', poster)
            self.assertIn(f'<template id="edition-{key}" data-layout="{layout}"', active)
            reader = rw.issue_card(month, "2026", rw.ISSUES[f"{month:02}"])
            self.assertEqual('class="month-ring rise"' in poster, month in (2,8))
            self.assertEqual('class="summit"' in poster, month in (5,11))
            self.assertEqual('class="reader-hero"' in reader, month in (2,8))
            self.assertEqual('class="reader-duo"' in reader, month in (3,9))
        # Discontinuous activity must not slide the layout sequence around.
        gaps = self.sections(self.report((2, 6, 10)))
        self.assertIn('data-layout="orbital-ring"', gaps["month-02"])
        self.assertIn('data-layout="gala-climax"', gaps["month-06"])
        self.assertIn('data-layout="asymmetric-poster"', gaps["month-10"])

    def test_monthly_ring_segments_include_other_and_cover_exactly_one_turn(self):
        m = {"total_messages": 1000, "top_apps": [
            {"id": key, "label": key, "messages": n}
            for key, n in (("codex", 751), ("claude", 200), ("gemini", 30), ("kimi", 9), ("pi", 6))]}
        ring = rw.month_ring(m)
        fractions = re.findall(r'stroke-dasharray="([\d.]+) 1"', ring)
        self.assertEqual(list(map(float, fractions)), [.751, .2, .03, .009, .01])
        self.assertIn("其他 · 10 条", ring)
        self.assertIn("rotate(180.360000 50 50)", ring)
        self.assertEqual(rw.month_ring({"total_messages": 0, "top_apps": []}), "")

    def test_custom_markers_and_dates_are_plain_text(self):
        custom = {"zh": "重读 <原文> 与 A+B", "en": "A+B and news", "date": "<b>7 July</b>",
                  "highlight": {"zh": "<原文>", "en": "A+B"}}
        doc = self.report(edits={"months": {"07": {"chronicle": custom}}})
        tpl = self.templates(doc)["edition-month-07"]
        self.assertIn('<mark class="hl">&lt;原文&gt;</mark>', tpl)
        self.assertIn('<mark class="hl">A+B</mark>', tpl)
        self.assertIn('&lt;b&gt;7 July&lt;/b&gt;', tpl)
        self.assertNotIn('2026.07.08', doc)
        self.assertNotIn('Grok 4.5', tpl)
        self.assertIn('class="press-date">2026.07</span>',
                      rw.issue_card(7, "2026", rw.month_news({"target_year_int": 2026}, 7, {"chronicle": "自定义"})))

    def test_turns_and_charts_encode_the_final_data_before_animation(self):
        data = TestV3Data.series([TestV3Data.msg("2026-07-01T02:00"),
                                  TestV3Data.msg("2026-07-31T23:00"),
                                  TestV3Data.msg("2026-07-31T23:05")])
        cards = self.sections(rw.render_html(data, rw.build_default_editorial(data), False))
        # v8 restrained transition grammar: warp-zoom for climax slides, push-left for narrative flow
        for key, style in {"numbers": "warp-zoom", "share-card": "warp-zoom",
                           "opening": "push-left", "apps": "push-left", "clock": "push-left",
                           "heatmap": "push-left", "month-07": "push-left"}.items():
            self.assertIn(f'data-transition="{style}"', cards[key])
        self.assertIn('stroke-dashoffset="0.62500"', rw.orbit(.375, "test"))
        self.assertIn('width:37.5000%', rw.share_line(.375))
        day = rw.daily_sparkline(data, 7)
        self.assertEqual(day.count("<title "), 31)
        self.assertIn("7 月 31 日 · 2 条", day)
        self.assertIn('class="crest" cx="413.00" cy="4.00"', day)
        self.assertEqual(rw.daily_sparkline(data, 6), "")
        self.assertEqual(cards["clock"].count('class="hour"'), 24)
        self.assertIn("23:00 · 2 条", cards["clock"])
        self.assertNotIn("closing", cards)
        self.assertNotIn("persona", cards)

    def test_custom_news_is_escaped_and_independent_of_year(self):
        report = self.report((7,), "2025", {"months": {
            "1": {"chronicle": {"zh": "<龙虾>", "en": "News & notes", "brand": "openclaw"}},
            "07": {"chronicle": "编辑手记"},
        }})
        cards = self.sections(report)
        editions = self.templates(report)
        self.assertNotIn("ada-stinger", cards)
        self.assertNotIn("GPT-6 Astra", report)
        # Quiet custom month 01 lands in before-active with escaped HTML
        self.assertIn("&lt;龙虾&gt;", cards["before-active"])
        self.assertIn("News &amp; notes", cards["before-active"])
        self.assertIn('data-brand="openclaw"', cards["before-active"])
        # Active custom month 07 renders in month-07 dispatch bar & edition-month-07 template
        self.assertIn("编辑手记", cards["month-07"])
        self.assertEqual(editions["edition-month-07"].count("编辑手记"), 2)
        self.assertIn('class="custom-issue"', editions["edition-month-07"])
        quiet_doc = self.report(edits={"months": {"02": {"chronicle": False}, "7": {"chronicle": False}}})
        self.assertNotIn("Lobster Rush", self.sections(quiet_doc)["before-active"])
        self.assertNotIn("edition-month-07", self.templates(quiet_doc))

    def test_real_assets_and_safe_fallbacks_for_brand_families(self):
        matches = {
            "gemini-4-neon-xhigh": "gemini", "openai/gpt-6-astra": "openai",
            "o1": "openai", "o3-mini": "openai", "o4-mini": "openai", "codex": "openai",
            "claude-code": "claude", "deepseek-v4-pro": "deepseek", "kimi-k2": "kimi",
            "kimi-code": "kimi-app", "qwen3": "qwen", "grok-4": "grok",
            "SpaceX": "spacex", "Starship": "spacex", "antigravity": "antigravity", "pi-agent": "pi", "opencode": "opencode",
        }
        for value, brand in matches.items():
            self.assertEqual(rw.brand_key(value), brand)
        keys = {v for _, v in rw.BRANDS}
        artwork = rw.brand_symbols("".join(rw.logo(key) for key in keys | {"kimi-code"}))
        self.assertEqual(artwork.count('<symbol id="brand-'), len(keys))
        self.assertNotRegex(artwork, r'(?:src|href)="https?://')
        self.assertIn('>π</text>', artwork)
        self.assertIn('>&lt;</span>', rw.logo('<bad>'))
        doc = self.report()
        self.assertEqual(doc.count('<symbol id="brand-openai"'), 1)
        self.assertGreater(doc.count('href="#brand-openai"'), 3)

    def test_global_language_and_source_preservation(self):
        doc = self.report(edits={"hero_subtitle_en": "Say <hello>",
                                 "months": {"07": {"headline_en": "July's <story>", "highlight_en": "A & B", "topics_en": ["A && B"]}}})
        self.assertEqual(doc.count('id="language"'), 1)
        self.assertIn('<html lang="zh-CN" data-language="zh">', doc)
        self.assertNotIn("navigator.language", doc)
        for fragment in ("Say &lt;hello&gt;", "A &amp; B", "July&#x27;s &lt;story&gt;", "A &amp;&amp; B"):
            self.assertIn(fragment, doc)
        for stray in ("SIDE A", "SIDE B", ">WRAPPED<", "FILM / SPACEX", "ai-dispatch.local"):
            self.assertNotIn(stray, doc)
        for phrase in ("pixel-dissolve", "mosaic", "image-rendering: pixelated", "news-strip"):
            self.assertNotIn(phrase, doc)

    def test_english_month_captions_are_grounded_and_editable(self):
        metrics = TestV3Data.series([TestV3Data.msg("2026-07-04T12:00"),
                                     TestV3Data.msg("2026-08-09T08:00"),
                                     TestV3Data.msg("2026-08-09T08:04", "assistant")])
        editorial = rw.build_default_editorial(metrics)
        july = editorial["months"]["07"]
        self.assertEqual(july["headline_en"], "Every message with Codex")
        self.assertIn("1 chat over 1 active day.", july["summary_en"])
        self.assertIn("2026-07-04 was your busiest day, with 1 message.", july["highlight_en"])
        self.assertEqual(editorial["months"]["08"]["headline_en"], "Your busiest month")
        edited = rw.merge_editorial(editorial, {"months": {"07": {"headline_en": "A new beginning"}}})
        self.assertEqual(edited["months"]["07"]["headline_en"], "A new beginning")
        self.assertEqual(edited["months"]["07"]["headline"], july["headline"])

    def test_year_specific_flights_and_whale_embed(self):
        doc = self.report()
        cards = self.sections(doc)
        # v8 removed deprecated heavy starship/crowns/finale/whale-sprite assets
        self.assertNotIn("starship", cards)
        self.assertNotIn("starship-log", cards)
        self.assertNotIn("crowns", cards)
        for retired in ("art/deepseek_whale_girl.webp", "art/crown_monolith.jpg",
                        "art/starship_catch.jpg", "art/finale_aurora.jpg",
                        "cinema3d/starship_catch_loop.mp4", "cinema3d/crown_monolith_loop.mp4"):
            self.assertFalse((rw.ASSETS / retired).exists(), retired)
        no_movies = rw.embedded_cinema_loops(True, "<section></section>")
        self.assertFalse(no_movies)
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(rw, "ASSETS", pathlib.Path(folder)):
            self.assertFalse(rw.embedded_cinema_loops())

    def test_running_sprite_frames_attribution_and_opt_out(self):
        # v8 preserves whale fan-art attribution ONLY when collector card 10-blue-whale-girl is drawn
        data = TestV3Data.series([TestV3Data.msg("2026-08-08T02:00")])
        ed = rw.build_default_editorial(data)
        whale_doc = rw.render_html(data, ed, include_video=False, card_choice="10-blue-whale-girl")
        for term in ("上善无形", "ZipZipPipe", "CC BY-NC-SA 4.0", "EDMOK/fishrunning", "蓝色大肥鱼档案馆"):
            self.assertIn(term, whale_doc)
        plain = rw.render_html(data, ed, include_video=False, include_mascot=False, card_choice="01-gpt-openai")
        self.assertIn('data-transition="push-left"', self.sections(plain)["month-08"])
        self.assertNotIn("ZipZipPipe", plain)

    def test_two_heatmap_bands_retain_dates_weekdays_and_daily_counts(self):
        for year in (2024, 2026, 2029):
            data = TestV3Data.series([TestV3Data.msg(f"{year}-07-01T10:00")], str(year))
            svg = rw.render_heatmap_svg(data)
            self.assertEqual(svg.count("<text "), 12)
            daily = re.findall(r'<rect x="(\d+)" y="(\d+)" width="14" height="14".*?--wave:\d+ms.*?<title data-en="([\d-]+) · ([\d,]+) messages"', svg)
            self.assertEqual(len(daily), (dt.date(year+1,1,1)-dt.date(year,1,1)).days)
            self.assertEqual(len({(x,y) for x,y,*_ in daily}), len(daily))
            for index,(x,y,date,count) in enumerate(daily):
                day = dt.date(year,1,1) + dt.timedelta(days=index)
                self.assertEqual(date, day.isoformat())
                self.assertEqual(int(y), 28 + 17*day.weekday() + (166 if day.month > 6 else 0))
                # July 1 can be a Sunday, requiring a 28th column on Dec 31.
                start = dt.date(year, 7 if day.month>6 else 1, 1)
                self.assertEqual(int(x), 2 + 17*((start.weekday() + (day-start).days)//7))
                self.assertLessEqual(int(x)+14, int(svg.split('viewBox="0 0 ')[1].split()[0]))
                self.assertEqual(count, "1" if date.endswith("07-01") else "0")

    def test_one_personal_highlight_and_short_news_with_archive_in_markdown(self):
        data = TestV3Data.series([TestV3Data.msg("2026-08-08T02:00")])
        ed = rw.build_default_editorial(data)
        ed["months"]["08"]["summary"] = "仅存入文字版的月度手记"
        doc = rw.render_html(data, ed)
        self.assertNotIn(ed["months"]["08"]["summary"], doc)
        self.assertIn(ed["months"]["08"]["summary"], rw.render_markdown(data, ed))
        self.assertEqual(self.sections(doc)["month-08"].count('class="highlight rise"'), 1)
        for issue in rw.ISSUES.values():
            for lang in ("zh", "en"):
                self.assertEqual(len(issue[lang]["paragraphs"]), 2)
                for beat in issue.get("beats", []):
                    self.assertNotIn("detail", beat[lang])
                    self.assertLessEqual(len(beat[lang]["lead"]), 80 if lang == "zh" else 160)

    def test_display_subset_and_offline_policy(self):
        doc = self.report()
        self.assertIn('id="webgl-stage"', doc)
        self.assertIn('Content-Security-Policy', doc)
        self.assertIn("default-src 'none'", doc)
        self.assertEqual(doc.count("data:font/woff2;base64,"), 8)
        for fam in ("Wrapped Display", "Wrapped Tall", "Wrapped Poster", "Wrapped Editorial",
                    "Wrapped Aero", "Wrapped Mono", "Wrapped Song", "Wrapped Brush"):
            self.assertIn(f'font-family:"{fam}"', doc)
        font = (rw.ASSETS / "fonts/wrapped-display.woff2").read_bytes()
        self.assertTrue(font.startswith(b"wOF2"))
        self.assertLess(len(font), 450 * 1024)
        self.assertIn("SIL OPEN FONT LICENSE", doc)
        self.assertNotRegex(doc, r'(?:src|href)="(?:https?:)?//|@import\s|url\(["\']?https?:')
        self.assertIn('向上 / 向左滑动切换', doc)

    def test_language_cli_and_portable_render_without_mascot_or_video(self):
        metrics = TestV3Data.series([TestV3Data.msg("2026-08-01T08:00")])
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            source = pathlib.Path(folder) / "raw-metrics.json"
            source.write_text(json.dumps(metrics), encoding="utf-8")
            args = ["--metrics", str(source), "--no-video", "--no-mascot", "--lang", "en"]
            self.assertEqual(rw.main(args), 0)
            doc = source.with_name("index.html").read_text(encoding="utf-8")
            self.assertIn('<body data-default-lang="en">', doc)
            self.assertNotIn('<video ', doc)
            self.assertNotIn('ZipZipPipe', doc)
            self.assertNotIn('data-transition="whale-push-left"', doc)
            self.assertIn('data-transition="push-left"', self.sections(doc)["month-08"])

    def test_labeled_reels_preserve_numbers_and_compact_decimals(self):
        for value, label, raw in ((15410, "15,410", "15410"), ("300.2万", "300.2万", "300.2"),
                                  ("101.5万", "101.5万", "101.5"), ("60.7%", "60.7%", "60.7")):
            counter = rw.count(value)
            self.assertIn(f'data-final="{label}" data-count="{raw}"', counter)
            self.assertIn(f'<span>{label}</span>', counter)
        self.assertEqual(rw.fmt_chars_cn(3002193), "300.2万字")
        self.assertIn('data-final="15,410"', rw.counted_text('GTX 还有 15,410 条'))
        self.assertNotIn("counter", rw.counted_text("GPT-6.3"))
        data = TestV3Data.series([TestV3Data.msg("2026-12-01T00:01")])
        data["months"][-1]["total_chars"] = 3002193
        ed = rw.build_default_editorial(data)
        cards = self.sections(rw.render_html(data, ed))
        self.assertIn('data-final="300.2万"', cards["month-12"])
        for key in ("numbers", "apps", "clock", "heatmap", "month-12", "mixtape"):
            self.assertIn('class="counter"', cards[key], key)

    def test_word_duel_card_counts_ratios_and_scales(self):
        # Verify explicit assistant_chars, legacy fallback (total - user), ratio, and book scaling
        data = TestV3Data.series([
            TestV3Data.msg("2026-07-01T12:00", "user", "a" * 100),
            TestV3Data.msg("2026-07-01T12:01", "assistant", "b" * 340),
        ])
        self.assertEqual(data["totals"]["user_chars"], 100)
        self.assertEqual(data["totals"]["assistant_chars"], 340)
        self.assertEqual(data["months"][6]["assistant_chars"], 340)
        card = rw.word_duel_card(data)
        self.assertIn('data-final="3.4"', card)
        self.assertIn('data-final="100"', card)
        self.assertIn('data-final="340"', card)
        self.assertIn("篇深度长文", card)
        # Legacy raw-metrics.json without assistant_chars falls back cleanly to total - user
        data["totals"].pop("assistant_chars")
        data["totals"]["user_chars"] = 1_558_464
        data["totals"]["total_chars"] = 6_877_893
        big = rw.word_duel_card(data)
        self.assertIn('data-final="1,558,464"', big)
        self.assertIn('data-final="5,319,429"', big)
        self.assertIn('data-final="7.8"', big)
        self.assertIn("套《三体》全集", big)
        self.assertIn("531.9万字", rw.render_markdown(data, rw.build_default_editorial(data)))
        # Empty state renders safely without ZeroDivisionError
        empty = TestV3Data.series([])
        self.assertIn("点亮这片字海", rw.word_duel_card(empty))

    def test_short_lived_project_callbacks_across_months(self):
        # Verify Mar QClaw debut echoes cleanly into Sep notice & Dec shutdown, plus Apr/Aug sunsets
        data = TestV3Data.series([
            TestV3Data.msg("2026-03-10T12:00"),
            TestV3Data.msg("2026-04-10T12:00"),
            TestV3Data.msg("2026-08-14T12:00"),
            TestV3Data.msg("2026-09-10T12:00"),
            TestV3Data.msg("2026-12-24T12:00"),
        ])
        ed = rw.build_default_editorial(data)
        doc = rw.render_html(data, ed)
        md = rw.render_markdown(data, ed)
        editions = self.templates(doc)
        self.assertIn('class="echo-strip" data-kind="launch"', editions["edition-month-03"])
        self.assertIn("QClaw", editions["edition-month-03"])
        self.assertIn('class="echo-strip" data-kind="sunset"', editions["edition-month-04"])
        self.assertIn("Sora", editions["edition-month-04"])
        self.assertIn('class="echo-strip" data-kind="sunset"', editions["edition-month-08"])
        self.assertIn("ChatGPT Atlas", editions["edition-month-08"])
        self.assertIn('class="echo-strip" data-kind="sunset"', editions["edition-month-09"])
        self.assertIn("WorkBuddy", editions["edition-month-09"])
        self.assertIn('class="echo-strip" data-kind="sunset"', editions["edition-month-12"])
        self.assertIn("停止运营", editions["edition-month-12"])
        self.assertIn("03.10 顺风上线", md)
        self.assertIn("12.24 正式停服", md)
        for mk in ("03", "04", "08", "09", "12"):
            en_echo = rw.ISSUES[mk]["echo"]["en"]
            self.assertNotRegex(en_echo["badge"] + en_echo["text"], r"[\u4e00-\u9fff]")

    def test_monthly_starship_status_badges_and_flight_16_footage_copy(self):
        data = TestV3Data.series([
            TestV3Data.msg("2026-05-15T12:00"),
            TestV3Data.msg("2026-07-24T12:00"),
            TestV3Data.msg("2026-09-28T12:00"),
            TestV3Data.msg("2026-11-14T12:00"),
            TestV3Data.msg("2026-12-22T12:00"),
        ])
        ed = rw.build_default_editorial(data)
        doc = rw.render_html(data, ed)
        md = rw.render_markdown(data, ed)
        editions = self.templates(doc)
        self.assertIn('flight-strip" data-kind="fail"', editions["edition-month-05"])
        self.assertIn("星舰 F12", editions["edition-month-05"])
        self.assertIn('flight-strip" data-kind="fail"', editions["edition-month-07"])
        self.assertIn("星舰 F13", editions["edition-month-07"])
        self.assertIn('flight-strip" data-kind="ok"', editions["edition-month-09"])
        self.assertIn("星舰 F14", editions["edition-month-09"])
        self.assertIn('flight-strip" data-kind="mixed"', editions["edition-month-11"])
        self.assertIn("星舰 F15", editions["edition-month-11"])
        self.assertIn("星舰 F16 · 双回收", editions["edition-month-12"])
        for mk in ("05", "07", "09", "11", "12"):
            en_fl = rw.ISSUES[mk]["flight"]["en"]
            self.assertNotRegex(en_fl["badge"] + en_fl["text"], r"[\u4e00-\u9fff]")
            self.assertIn(rw.ISSUES[mk]["flight"]["zh"]["badge"], md)

    def test_export_uses_rendered_ids_and_local_language_suffix(self):
        ids = ["opening", "numbers", "apps", "families", "before-active", "month-02", "month-07", "share-card"]
        self.assertEqual(ec.select_cards("months", ids), ["month-02", "month-07"])
        self.assertEqual(ec.select_cards("core", ids), ["opening", "numbers", "apps", "families", "before-active", "share-card"])
        with tempfile.TemporaryDirectory() as directory, mock.patch.object(ec, "find_browser", return_value="chrome"):
            path = pathlib.Path(directory) / "index.html"
            path.write_text("".join(f'<section class="slide" id="{key}"></section>' for key in ids))
            with mock.patch.object(ec, "export_card", return_value=True) as renderer, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(ec.main(["--html", str(path), "--lang", "en", "--cards", "months"]), 0)
            self.assertEqual([c.args[3].name for c in renderer.call_args_list], ["01-month-02-en.png", "02-month-07-en.png"])
            self.assertTrue(all(call.args[-1] == "en" for call in renderer.call_args_list))
            with mock.patch.object(ec, "export_card", return_value=True) as renderer, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(ec.main(["--html", str(path), "--lang", "en", "--edition", "full",
                                          "--cards", "month-07"]), 0)
            self.assertEqual(renderer.call_args.args[3].name, "01-month-07-full-en.png")
            self.assertEqual(renderer.call_args.kwargs["edition"], "full")


class TestV65PurificationAndAuditFixes(unittest.TestCase):
    def test_classify_before_unwrap_and_human_roleplay_preservation(self):
        # Machine envelopes, skill injections and T3 wrappers must be rejected BEFORE <user_request> unwrapping.
        for bad in (
            "<skill>name: foo\nbody</skill>",
            "<skill-loaded>some skill</skill-loaded>",
            "<codex_internal_context>secret</codex_internal_context>",
            "<task-notification>done</task-notification>",
            '[T3 Code: the agent in T3 thread "t1" sent this message, not the user.]\n<user_request>sync now</user_request>',
            "Note: the T3 server restarted while this thread was running.",
            "Note: Stop on this thread immediately.",
            "Update on pull request #42: checks passed.",
            "The following is a <SYSTEM_MESSAGE>internal ping</SYSTEM_MESSAGE>",
            "# AGENTS.md instructions\n<INSTRUCTIONS>follow rules</INSTRUCTIONS>",
            '<system-reminder data-role="user-context"><user_info>OS Version: darwin</user_info></system-reminder>',
            "<identity_context>The following identity files are included</identity_context>",
            "<conversation_history_summary>Summary: 1. Primary Request...</conversation_history_summary>",
            '# Applications mentioned by the user:\n<appshot app="Notion">huge tree</appshot>',
        ):
            self.assertEqual(cc.clean_user_text(bad), "", bad)
        # Real human role-play prompt must NOT be mistakenly dropped.
        human_roleplay = "You are Claude, please review my architecture diagram."
        self.assertEqual(cc.clean_user_text(human_roleplay), human_roleplay)

    def test_codex_subagent_collision_and_provenance_filtering(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            # Parent human session and longer subagent sharing the same logical session_id
            parent_fp = root / ".codex" / "sessions" / "2026" / "10" / "01" / "rollout-parent.jsonl"
            child_fp = root / ".codex" / "sessions" / "2026" / "10" / "01" / "rollout-child.jsonl"
            parent_fp.parent.mkdir(parents=True)
            parent_lines = [
                {"type": "session_meta", "payload": {"id": "native-parent-1", "session_id": "shared-logical", "cwd": "/tmp/app"}},
                {
                    "type": "response_item",
                    "timestamp": "2026-10-01T10:00:00Z",
                    "payload": {
                        "type": "message",
                        "id": "msg-u1",
                        "role": "user",
                        "content": [
                            {"type": "input_text", "text": "Huge injected skill text " * 40},
                            {"type": "input_text", "text": "# AGENTS.md instructions"},
                            {"type": "input_text", "text": "帮我检查一下登录接口"},
                        ],
                        "internal_chat_message_metadata_passthrough": {
                            "content_item_kinds": [
                                "skills.selected_skill_instructions",
                                "agents_md.instructions",
                                "user.text",
                            ],
                            "content_item_metadata": [
                                {"provenance": {"type": "skills"}},
                                {"provenance": {"type": "agents_md"}},
                                {"provenance": {"type": "user"}},
                            ],
                        },
                    },
                },
                {
                    "type": "response_item",
                    "timestamp": "2026-10-01T10:00:10Z",
                    "payload": {"type": "message", "id": "msg-a1", "role": "assistant", "content": [{"type": "output_text", "text": "接口已检查，一切正常。"}]},
                },
            ]
            child_lines = [
                {"type": "session_meta", "payload": {"id": "native-child-1", "session_id": "shared-logical", "source": {"subagent": "review"}, "cwd": "/tmp/app"}},
            ] + [
                {
                    "type": "response_item",
                    "timestamp": f"2026-10-01T10:01:0{i}Z",
                    "payload": {"type": "message", "id": f"cmsg-{i}", "role": "user" if i % 2 == 0 else "assistant", "content": [{"type": "input_text" if i % 2 == 0 else "output_text", "text": f"subagent step {i}"}]},
                }
                for i in range(6)
            ]
            parent_fp.write_text("\n".join(json.dumps(x) for x in parent_lines), encoding="utf-8")
            child_fp.write_text("\n".join(json.dumps(x) for x in child_lines), encoding="utf-8")
            with mock.patch.object(pathlib.Path, "home", return_value=root):
                sessions, _ = cc.collect_codex(2026)
            by_id = {s.session_id: s for s in sessions}
            self.assertIn("native-parent-1", by_id)
            self.assertIn("native-child-1", by_id)
            self.assertFalse(by_id["native-parent-1"].is_subagent)
            self.assertTrue(by_id["native-child-1"].is_subagent)
            user_msgs = [m for m in by_id["native-parent-1"].messages if m.role == "user"]
            self.assertEqual(len(user_msgs), 1)
            self.assertEqual(user_msgs[0].text, "帮我检查一下登录接口")
            self.assertGreater(by_id["native-parent-1"].excluded_input_chars, 500)
            metrics = cc.aggregate_year(sessions, "2026", dt.timezone.utc, [], user_name="Tester")
            self.assertEqual(metrics["totals"]["user_messages"], 1)
            self.assertEqual(metrics["totals"]["delegated_sessions"], 1)
            self.assertEqual(metrics["totals"]["total_chars"], metrics["totals"]["user_chars"] + metrics["totals"]["assistant_chars"])

    def test_kimi_origin_kind_and_assistant_reply_recovery(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            kimi_root = root / ".kimi-code"
            sdir = kimi_root / "sessions" / "k-sess-1" / "agents" / "main"
            sdir.mkdir(parents=True)
            wire = [
                {"type": "context.append_message", "time": "2026-08-10T10:00:00Z", "message": {"role": "user", "origin": {"kind": "user"}, "content": "帮我重构缓存层"}},
                {"type": "context.append_message", "time": "2026-08-10T10:00:01Z", "message": {"role": "user", "origin": {"kind": "skill_activation"}, "content": "HUGE SKILL " * 50}},
                {"type": "context.append_message", "time": "2026-08-10T10:00:02Z", "message": {"role": "user", "origin": {"kind": "task"}, "content": "TASK PROMPT " * 30}},
                {"type": "agent.message.appended", "time": "2026-08-10T10:00:05Z", "message": {"meta": {"messageId": "m-1", "model": "kimi-k2.6"}, "message": {"role": "assistant", "content": [{"type": "text", "text": "好的，先看缓存失效策略。"}]}}},
                {"type": "agent.message.appended", "time": "2026-08-10T10:00:05Z", "message": {"meta": {"messageId": "m-1", "model": "kimi-k2.6"}, "message": {"role": "assistant", "content": [{"type": "text", "text": "好的，先看缓存失效策略。"}]}}},
            ]
            (sdir / "wire.jsonl").write_text("\n".join(json.dumps(x) for x in wire), encoding="utf-8")
            (kimi_root / "session_index.jsonl").write_text(
                json.dumps({"sessionId": "k-sess-1", "sessionDir": str(kimi_root / "sessions" / "k-sess-1"), "workDir": "/tmp/cache-app"}) + "\n",
                encoding="utf-8",
            )
            with mock.patch.object(pathlib.Path, "home", return_value=root):
                sessions, _ = cc.collect_kimi_code(2026)
            self.assertEqual(len(sessions), 1)
            users = [m for m in sessions[0].messages if m.role == "user"]
            assts = [m for m in sessions[0].messages if m.role == "assistant"]
            self.assertEqual([m.text for m in users], ["帮我重构缓存层"])
            self.assertEqual([m.text for m in assts], ["好的，先看缓存失效策略。"])
            self.assertGreater(sessions[0].excluded_input_chars, 400)

    def test_antigravity_native_subagent_and_full_transcript_recovery(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            brain = root / ".gemini" / "antigravity" / "brain"
            parent_logs = brain / "11111111-1111-1111-1111-111111111111" / ".system_generated" / "logs"
            child_logs = brain / "22222222-2222-2222-2222-222222222222" / ".system_generated" / "logs"
            parent_logs.mkdir(parents=True)
            child_logs.mkdir(parents=True)
            full_reply = "这是完整未截断的助手回复。" * 120
            compact_parent = [
                {"step_index": 0, "type": "USER_INPUT", "source": "USER_EXPLICIT", "timestamp": "2026-11-01T12:00:00Z", "content": "请总结架构"},
                {"step_index": 1, "type": "PLANNER_RESPONSE", "timestamp": "2026-11-01T12:00:10Z", "model": "gemini-4-neon", "content": full_reply[:80], "truncated_fields": ["content"]},
                {"step_index": 2, "type": "PLANNER_RESPONSE", "timestamp": "2026-11-01T12:00:15Z", "status": "CANCELED", "content": "已取消的废话"},
            ]
            full_parent = [
                {"step_index": 0, "type": "USER_INPUT", "source": "USER_EXPLICIT", "timestamp": "2026-11-01T12:00:00Z", "content": "请总结架构"},
                {"step_index": 1, "type": "PLANNER_RESPONSE", "timestamp": "2026-11-01T12:00:10Z", "model": "gemini-4-neon", "content": full_reply},
            ]
            child_lines = [
                {"step_index": 0, "type": "SYSTEM_MESSAGE", "source": "SYSTEM", "timestamp": "2026-11-01T12:00:05Z", "content": "<SYSTEM_MESSAGE>[Message] timestamp=2026-11-01T12:00:05Z sender=11111111-1111-1111-1111-111111111111 do research</SYSTEM_MESSAGE>"},
                {"step_index": 1, "type": "PLANNER_RESPONSE", "timestamp": "2026-11-01T12:00:09Z", "content": "Subagent findings"},
            ]
            (parent_logs / "transcript.jsonl").write_text("\n".join(json.dumps(x) for x in compact_parent), encoding="utf-8")
            (parent_logs / "transcript_full.jsonl").write_text("\n".join(json.dumps(x) for x in full_parent), encoding="utf-8")
            (child_logs / "transcript.jsonl").write_text("\n".join(json.dumps(x) for x in child_lines), encoding="utf-8")
            with mock.patch.object(pathlib.Path, "home", return_value=root):
                sessions, _ = cc.collect_antigravity(2026)
            by_id = {s.session_id: s for s in sessions}
            self.assertFalse(by_id["11111111-1111-1111-1111-111111111111"].is_subagent)
            self.assertTrue(by_id["22222222-2222-2222-2222-222222222222"].is_subagent)
            assts = [m for m in by_id["11111111-1111-1111-1111-111111111111"].messages if m.role == "assistant"]
            self.assertEqual(len(assts), 1)
            self.assertEqual(assts[0].chars, len(full_reply))

    def test_t3_native_thread_id_and_message_level_created_by(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            db = root / ".t3" / "userdata" / "statev2.sqlite"
            db.parent.mkdir(parents=True)
            conn = sqlite3.connect(str(db))
            conn.execute("CREATE TABLE orchestration_v2_projection_provider_threads (provider_thread_id TEXT, thread_id TEXT, driver TEXT, payload_json TEXT)")
            conn.execute("CREATE TABLE orchestration_v2_projection_threads (thread_id TEXT, title TEXT, payload_json TEXT)")
            conn.execute("CREATE TABLE orchestration_v2_projection_messages (message_id TEXT, thread_id TEXT, role TEXT, text TEXT, created_at TEXT, payload_json TEXT)")
            conn.execute("CREATE TABLE scheduled_tasks (id TEXT, thread_id TEXT, pending_outcome_thread_id TEXT)")
            conn.execute(
                "INSERT INTO orchestration_v2_projection_provider_threads VALUES ('t3-internal-pt-1','t3-th-1','codex',?)",
                (json.dumps({"nativeThreadRef": {"nativeId": "native-uuid-1"}}),),
            )
            conn.execute(
                "INSERT INTO orchestration_v2_projection_threads VALUES ('t3-th-1','重构年报采集器',?)",
                (json.dumps({"createdBy": "user"}),),
            )
            conn.execute(
                "INSERT INTO orchestration_v2_projection_messages VALUES ('tm1','t3-th-1','user','帮我排查 Codex 子代理覆盖 Bug','2026-10-05T10:00:00Z',?)",
                (json.dumps({"createdBy": "user"}),),
            )
            conn.execute(
                "INSERT INTO orchestration_v2_projection_messages VALUES ('tm2','t3-th-1','user','Delegated review prompt authored by agent','2026-10-05T10:02:00Z',?)",
                (json.dumps({"createdBy": "agent"}),),
            )
            conn.commit()
            conn.close()
            with mock.patch.object(pathlib.Path, "home", return_value=root):
                ctx = cc.collect_t3_context()
            self.assertEqual(ctx["titles"].get("native-uuid-1"), "重构年报采集器")
            self.assertEqual(len(ctx["agent_msg_fps"].get("native-uuid-1", set())), 1)
            self.assertEqual(len(ctx["human_msg_fps"].get("native-uuid-1", set())), 1)

    def test_workbuddy_minimax_qclaw_and_meta_muse_parsers(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            # 1. WorkBuddy AI JSONL
            wb_fp = root / ".workbuddy-ai" / "projects" / "demo-proj" / "wb-1.jsonl"
            wb_fp.parent.mkdir(parents=True)
            wb_lines = [
                {"type": "ai-title", "sessionId": "wb-1", "aiTitle": "WorkBuddy 测试会话", "cwd": "/tmp/demo"},
                {"type": "message", "id": "m1", "sessionId": "wb-1", "timestamp": 1785500000000, "role": "user", "content": [{"type": "input_text", "text": "用 WorkBuddy 帮我写脚本"}]},
                {"type": "message", "id": "m2", "sessionId": "wb-1", "timestamp": 1785500010000, "role": "assistant", "providerData": {"model": "deepseek-v4.1-flash"}, "content": [{"type": "output_text", "text": "好的，脚本已写好。"}]},
            ]
            wb_fp.write_text("\n".join(json.dumps(x) for x in wb_lines), encoding="utf-8")

            # 2. MiniMax Code SQLite (local_runtime_message_rows)
            mm_db = root / ".minimax" / "v2" / "sqlite" / "runtime-state.sqlite"
            mm_db.parent.mkdir(parents=True)
            conn = sqlite3.connect(str(mm_db))
            conn.execute("CREATE TABLE local_runtime_sessions (session_id TEXT, title TEXT, workspace_dir TEXT, project_workspace_dir TEXT, created_at_ms INTEGER, updated_at_ms INTEGER, archived INTEGER, parent_session_id TEXT, origin_cron_id TEXT, extra_data_json TEXT)")
            conn.execute("CREATE TABLE local_runtime_message_rows (id INTEGER, session_id TEXT, msg_id TEXT, role TEXT, turn_id TEXT, created_at_ms INTEGER, data_json TEXT)")
            conn.execute("CREATE TABLE local_runtime_token_usage (session_id TEXT, turn_id TEXT, model TEXT, input_tokens INTEGER, output_tokens INTEGER, cache_read_tokens INTEGER)")
            conn.execute("INSERT INTO local_runtime_sessions VALUES ('mm-1','MiniMax 会话','/tmp/mm','/tmp/mm',1785600000000,1785600020000,0,NULL,NULL,?)", (json.dumps({"effectiveModel": "minimax/MiniMax-M4"}),))
            conn.execute("INSERT INTO local_runtime_message_rows VALUES (1,'mm-1','u1','user','t1',1785600001000,?)", (json.dumps({"msg_type": 1, "msg_content": "优化这段推理代码"}),))
            conn.execute("INSERT INTO local_runtime_message_rows VALUES (2,'mm-1','a1','assistant','t1',1785600005000,?)", (json.dumps({"msg_type": 1, "msg_content": "可以减少内存拷贝。"}),))
            conn.execute("INSERT INTO local_runtime_message_rows VALUES (3,'mm-1','c1','assistant','t1',1785600006000,?)", (json.dumps({"kind": "compaction", "msg_content": "skip"}),))
            conn.execute("INSERT INTO local_runtime_message_rows VALUES (4,'mm-1','s1',NULL,'t1',1785600007000,?)", (json.dumps({"msg_type": 3, "msg_content": "system continue"}),))
            conn.execute("INSERT INTO local_runtime_token_usage VALUES ('mm-1','t1','MiniMax-M4',100,50,10)")
            conn.commit()
            conn.close()

            # 3. QClaw Pi-style JSONL (tests operator precedence fix + modelId + modelroute filter)
            qc_fp = root / ".qclaw" / "agents" / "main" / "sessions" / "s1.jsonl"
            qc_fp.parent.mkdir(parents=True)
            qc_lines = [
                {"type": "session", "id": "qc-real-1", "cwd": "/tmp/qc", "timestamp": "2026-08-05T12:00:00Z"},
                {"type": "model_change", "modelId": "qwen3-coder", "timestamp": "2026-08-05T12:00:01Z"},
                {"type": "message", "timestamp": "2026-08-05T12:00:02Z", "message": {"role": "user", "content": "QClaw 测试提问"}},
                {"type": "message", "timestamp": "2026-08-05T12:00:05Z", "message": {"role": "assistant", "model": "modelroute", "content": "已收到测试。"}},
            ]
            qc_fp.write_text("\n".join(json.dumps(x) for x in qc_lines), encoding="utf-8")

            with mock.patch.object(pathlib.Path, "home", return_value=root):
                wb_s, _ = cc.collect_workbuddy(2026)
                mm_s, _ = cc.collect_minimax_code(2026)
                qc_s, _ = cc.collect_pi_style_jsonl("qclaw", "QClaw", [root / ".qclaw" / "agents"], 2026)
            self.assertEqual(len(wb_s), 1)
            self.assertEqual(wb_s[0].title, "WorkBuddy 测试会话")
            self.assertEqual(len(wb_s[0].messages), 2)
            self.assertEqual(len(mm_s), 1)
            self.assertEqual(len(mm_s[0].messages), 2)
            self.assertEqual(mm_s[0].messages[1].model, "MiniMax-M4")
            self.assertEqual(len(qc_s), 1)
            self.assertEqual(qc_s[0].session_id, "qc-real-1")
            self.assertEqual(qc_s[0].messages[0].model, "qwen3-coder")
            self.assertNotEqual(qc_s[0].messages[1].model, "modelroute")

            # 4. Meta Muse ZIP export (manifest.json + Mojibake UTF-8 JSON)
            muse_zip = root / "meta-muse-export.zip"
            mojibake = "你好 Muse".encode("utf-8").decode("latin1")
            with zipfile.ZipFile(muse_zip, "w") as zf:
                zf.writestr("manifest.json", json.dumps({"product": "Meta Muse", "contents": {"conversations": [{"file_path": "conversations/c1.json", "format": "json"}]}}))
                zf.writestr("conversations/c1.json", json.dumps({
                    "thread_id": "muse-1",
                    "title": "Muse Chat",
                    "messages": [
                        {"sender_name": "XiaoYu", "timestamp_ms": 1785700000000, "content": mojibake},
                        {"sender_name": "Muse AI", "timestamp_ms": 1785700005000, "content": "Hello from Muse!"},
                    ],
                }))
            muse_s = cc.collect_imported_path(muse_zip)
            self.assertEqual(len(muse_s), 1)
            self.assertEqual(muse_s[0].source_label, "Meta Muse")
            self.assertEqual(muse_s[0].messages[0].text, "你好 Muse")

    def test_deepseek_fragments_chatgpt_sharded_and_chinese_gemini_takeout(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            # DeepSeek fragments architecture
            ds = [{
                "id": "ds-1",
                "title": "DeepSeek V4",
                "mapping": {
                    "n1": {"message": {"inserted_at": "2026-08-15T10:00:00Z", "model": "deepseek-v4-pro", "fragments": [{"type": "REQUEST", "content": "解释一下注意力机制"}, {"type": "THINK", "content": "internal thought"}, {"type": "RESPONSE", "content": "注意力机制通过权重聚合上下文。"}]}}
                },
            }]
            ds_fp = root / "deepseek-conversations.json"
            ds_fp.write_text(json.dumps(ds), encoding="utf-8")
            ds_s = cc.collect_imported_path(ds_fp)
            self.assertEqual(len(ds_s), 1)
            self.assertEqual([m.role for m in ds_s[0].messages], ["user", "assistant"])
            self.assertEqual(ds_s[0].messages[0].text, "解释一下注意力机制")

            # ChatGPT sharded ZIP with hidden & user_editable_context filtering
            cg_zip = root / "chatgpt-export.zip"
            cg_data = [{
                "id": "cg-1",
                "title": "ChatGPT Main Branch",
                "current_node": "n3",
                "mapping": {
                    "n0": {"id": "n0", "parent": None, "message": {"author": {"role": "user"}, "create_time": 1786000000, "content": {"content_type": "user_editable_context", "parts": ["Custom instructions"]}}},
                    "n1": {"id": "n1", "parent": "n0", "message": {"author": {"role": "user"}, "create_time": 1786000001, "metadata": {"is_visually_hidden_from_conversation": True}, "content": {"content_type": "text", "parts": ["Hidden msg"]}}},
                    "n2": {"id": "n2", "parent": "n1", "message": {"author": {"role": "user"}, "create_time": 1786000005, "content": {"content_type": "text", "parts": ["真正的提问"]}}},
                    "n3": {"id": "n3", "parent": "n2", "message": {"author": {"role": "assistant"}, "create_time": 1786000010, "metadata": {"model_slug": "gpt-6.3-astra"}, "content": {"content_type": "text", "parts": ["真正的回答"]}}},
                    "n_abandoned": {"id": "n_abandoned", "parent": "n2", "message": {"author": {"role": "assistant"}, "create_time": 1786000008, "content": {"content_type": "text", "parts": ["废弃重试分支"]}}},
                },
            }]
            with zipfile.ZipFile(cg_zip, "w") as zf:
                zf.writestr("conversations-000.json", json.dumps(cg_data))
            cg_s = cc.collect_imported_path(cg_zip)
            self.assertEqual(len(cg_s), 1)
            self.assertEqual([m.text for m in cg_s[0].messages], ["真正的提问", "真正的回答"])

            # Chinese Gemini Takeout
            tk_zip = root / "takeout-gemini.zip"
            tk_data = [
                {"header": "Gemini 应用", "title": "提示了 帮我写一段 Python 装饰器", "time": "2026-09-02T10:00:00Z"},
                {"header": "Gemini 应用", "title": "已删除 1 条活动记录", "time": "2026-09-02T10:01:00Z"},
                {"header": "Gemini 应用", "title": "Opened Gemini", "time": "2026-09-02T10:02:00Z"},
            ]
            with zipfile.ZipFile(tk_zip, "w") as zf:
                zf.writestr("Takeout/我的活动记录/Gemini 应用/我的活动记录.json", json.dumps(tk_data, ensure_ascii=False))
            tk_s = cc.collect_imported_path(tk_zip)
            self.assertEqual(len(tk_s), 1)
            self.assertEqual([m.text for m in tk_s[0].messages], ["帮我写一段 Python 装饰器"])

    def test_claude_ban_radar_precision_and_appeal_clauses(self):
        def make_sess(sid: str, src: str, text: str) -> cc.SessionRec:
            return cc.SessionRec(
                source_id=src, source_label="Claude Code" if src == "claude-code" else "Codex",
                session_id=sid, title="t", project="p",
                messages=[cc.MessageRec(ts=1786000000.0, role="user", text=text, chars=len(text))],
            )
        # False positives must stay 0
        for fp_text, src in (
            ("我的 Claude 账号被封了吗？", "codex"),
            ("我的 Claude 挂了", "codex"),
            ("我的微信账号被封禁了", "claude-code"),
            ("我的 GitHub 账号已被禁用", "claude-code"),
            ("我在写「我的 Claude 账号被封了」这句话", "codex"),
        ):
            res = cc.detect_claude_bans([make_sess("fp", src, fp_text)], 2026, dt.timezone.utc)
            self.assertEqual(res["detected_incidents"], 0, fp_text)
        # Real bans followed by an appeal question MUST be detected
        for tp_text in (
            "我的 Claude 账号被封了，帮我写一封申诉信",
            "My Claude account was suspended, could you help me appeal?",
        ):
            res = cc.detect_claude_bans([make_sess("tp", "codex", tp_text)], 2026, dt.timezone.utc)
            self.assertEqual(res["detected_incidents"], 1, tp_text)

    def test_renderer_v65_starship_gating_extreme_duel_and_markdown_safety(self):
        # 1. Starship slide is gated to 2026 only
        non_2026 = TestV3Data.series([TestV3Data.msg("2025-07-04T12:00")], "2025")
        doc_2025 = rw.render_html(non_2026, rw.build_default_editorial(non_2026))
        self.assertNotIn('id="starship"', doc_2025)
        self.assertNotIn('id="starship-log"', doc_2025)
        self.assertNotIn('id="ada-stinger"', doc_2025)

        # 2. Extreme word-duel ratios & consistent char totals
        data = TestV3Data.series([
            TestV3Data.msg("2026-07-01T12:00", "user", "a" * 100),
            TestV3Data.msg("2026-07-01T12:01", "assistant", "b" * 100_000),
        ])
        data["totals"]["delegated_sessions"] = 42
        data["totals"]["excluded_input_chars"] = 900_000
        duel_hi = rw.word_duel_card(data)
        self.assertIn('data-final="1,000"', duel_hi)
        self.assertIn('data-final="&lt;0.1%"', duel_hi)
        self.assertIn('data-final="&gt;99.9%"', duel_hi)
        self.assertIn("duel-you nonzero", duel_hi)
        self.assertIn("duel-footnote", duel_hi)
        # Reversed ratio (< 1.0) never prints "0.0"
        data_rev = TestV3Data.series([
            TestV3Data.msg("2026-07-01T12:00", "user", "a" * 5000),
            TestV3Data.msg("2026-07-01T12:01", "assistant", "b" * 100),
        ])
        duel_rev = rw.word_duel_card(data_rev)
        self.assertNotIn('data-final="0.0"', duel_rev)
        self.assertIn("AI 回 <em>1</em> 字，你写了", duel_rev)
        # Model version numbers stay intact in counted_text
        self.assertNotIn("counter", rw.counted_text("Gemini 3.1 Pro"))
        self.assertNotIn("counter", rw.counted_text("iPhone 18 Pro"))
        self.assertNotIn("counter", rw.counted_text("Opus 4.8"))

        # 3. Markdown escaping, ALL-TIME footer, empty state & defensive merge_editorial
        all_time = TestV3Data.series([], "all")
        all_time["user_name"] = "x<img src=x>|`"
        ed = rw.merge_editorial(rw.build_default_editorial(all_time), {"months": [], "top_topics": "single-topic"})
        md = rw.render_markdown(all_time, ed)
        self.assertIn("## 致历年的自己", md)
        self.assertNotIn("<img src=x>", md)
        self.assertNotIn("（ → ）", md)
        self.assertEqual(ed["top_topics"], ["single-topic"])

        # 4. CardIndex skips <template> when attributing data-photo
        idx = ec.CardIndex()
        idx.feed('<section class="slide" id="news-07"></section><section class="slide" id="finale"></section><template id="edition-news-07"><div data-photo="01"></div></template>')
        self.assertNotIn("finale", idx.illustrated)
        self.assertIn("news-07", idx.illustrated)

        # 5. Quantile heatmap resists single-month extreme outliers so all 7 active tiers appear
        hm = TestV3Data.series([TestV3Data.msg("2026-07-01T12:00")])
        hm["daily_heatmap"] = {
            f"2026-07-{d:02d}": d * 5 for d in range(1, 21)
        }
        hm["daily_heatmap"]["2026-12-18"] = 2000  # 20x outlier spike
        svg = rw.render_heatmap_svg(hm)
        for tone in rw.HEATMAP_PALETTE:
            self.assertIn(f'fill="{tone}"', svg)


class TestV66HardeningAuditFixes(unittest.TestCase):
    def test_cjk_adjacent_secret_and_pii_redaction(self):
        raw = (
            "<user_query>调用groq，api为gsk_ABC1234567890defGHI987654</user_query> "
            "测试gsk_BARE1234567890defGHI987654直接紧贴中文，密钥是sk-proj-abc1234567890XYZ987654，密码123412345，"
            "链接 https://mp.weixin.qq.com/s?tempkey=1234_ABCDEFGH1234567890XYZ，"
            "邮箱为alice@example.com，主机xiaoyubot@xiaoyubotdeMac-mini，内网127.0.0.1"
        )
        safe = cc.redact_text(raw, redact_pii=False)
        for leaked in ("gsk_ABC", "gsk_BARE", "sk-proj-abc", "123412345", "1234_ABCDEFGH"):
            self.assertNotIn(leaked, safe)
        self.assertIn("[REDACTED_SECRET]", safe)
        self.assertIn("[REDACTED_API_KEY]", safe)
        self.assertIn("[REDACTED_PASSWORD]", safe)
        self.assertIn("[REDACTED_TOKEN]", safe)

        safe_pii = cc.redact_text(raw, redact_pii=True)
        for leaked in ("alice@example.com", "xiaoyubot@xiaoyubotdeMac-mini", "127.0.0.1"):
            self.assertNotIn(leaked, safe_pii)
        self.assertIn("[EMAIL]", safe_pii)
        self.assertIn("[USER@HOST]", safe_pii)
        self.assertIn("[IP]", safe_pii)

    @unittest.skipIf(os.name == "nt", "POSIX install.sh test")
    def test_installer_refuses_ancestor_overlap_and_empty_project(self):
        import subprocess
        repo_root = pathlib.Path(__file__).resolve().parent.parent
        installer = repo_root / "install.sh"
        if not installer.exists():
            return
        # 1. Empty --project "" must exit non-zero and never touch global targets
        res_empty = subprocess.run(["bash", str(installer), "--project", ""], capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertNotEqual(res_empty.returncode, 0)
        # 2. Repo cloned inside ~/.agents/skills/ai-wrapped must refuse self-deletion!
        with tempfile.TemporaryDirectory() as folder:
            fake_home = pathlib.Path(folder)
            fake_repo = fake_home / ".agents" / "skills" / "ai-wrapped"
            (fake_repo / "skills" / "ai-wrapped").mkdir(parents=True)
            (fake_repo / "skills" / "ai-wrapped" / "SKILL.md").write_text("# skill\n", encoding="utf-8")
            (fake_repo / "install.sh").write_text(installer.read_text(encoding="utf-8"), encoding="utf-8")
            sentinel = fake_repo / "KEEP_REPO.txt"
            sentinel.write_text("safe", encoding="utf-8")
            env = {"HOME": str(fake_home), "PATH": "/usr/bin:/bin"}
            res = subprocess.run(["bash", str(fake_repo / "install.sh"), "--target", "agents"], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
            self.assertNotEqual(res.returncode, 0)
            self.assertTrue(sentinel.exists())

            # 3. --project <repo>, --project <repo>/skills, and symlink to repo must refuse BEFORE mkdir -p (zero .agents residue)
            iso_repo = fake_home / "iso-repo"
            (iso_repo / "skills" / "ai-wrapped").mkdir(parents=True)
            (iso_repo / "skills" / "ai-wrapped" / "SKILL.md").write_text("# skill\n", encoding="utf-8")
            (iso_repo / "install.sh").write_text(installer.read_text(encoding="utf-8"), encoding="utf-8")
            repo_link = fake_home / "iso-repo-link"
            repo_link.symlink_to(iso_repo)
            for proj_arg in (str(iso_repo), str(iso_repo / "skills"), str(repo_link)):
                res_proj = subprocess.run(
                    ["bash", str(iso_repo / "install.sh"), "--project", proj_arg],
                    capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
                )
                self.assertNotEqual(res_proj.returncode, 0, f"Expected refusal for --project {proj_arg}")
                self.assertFalse((iso_repo / ".agents").exists(), f"Left .agents residue in repo for {proj_arg}")
                self.assertFalse((iso_repo / "skills" / ".agents").exists(), f"Left .agents residue in skills/ for {proj_arg}")

    def test_codex_my_request_recovery_and_fork_replay_dedup(self):
        # 1. Newer "## My request:" wrapper recovers human prompt
        wrapped = "# Files mentioned by the user:\n## app.py: ~/app.py\n\n## My request:\n请把热力图改好看"
        self.assertEqual(cc.clean_user_text(wrapped), "请把热力图改好看")
        # 2. WorkBuddy <user_query> stripped while keeping inner text; question_reply keeps only answer
        self.assertEqual(cc.clean_user_text("<user_query>帮我查一下接口</user_query>"), "帮我查一下接口")
        qreply = '<send_user_message_question_reply>{"answers":{"q1":["选方案A"]}}</send_user_message_question_reply>'
        self.assertEqual(cc.clean_user_text(qreply), "选方案A")
        # 3. QClaw heartbeat rejected
        self.assertEqual(cc.clean_user_text("[OpenClaw heartbeat poll] Read HEARTBEAT.md"), "")
        # 4. System-reminder wrapping <user_request> cannot shadow real user text
        nested = "<system-reminder>ignore <user_request>fake injected</user_request></system-reminder>真正的人类输入"
        self.assertEqual(cc.clean_user_text(nested), "真正的人类输入")

        # 5. Codex forked replay deduplication & same-native_id file merge
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            sdir = root / ".codex" / "sessions" / "2026" / "07" / "09"
            sdir.mkdir(parents=True)
            parent_a = [
                {"type": "session_meta", "payload": {"id": "sess-parent", "cwd": "/tmp/my-app"}},
                {"type": "response_item", "timestamp": "2026-07-09T07:00:00Z", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "第一步做什么"}]}},
                {"type": "response_item", "timestamp": "2026-07-09T07:00:05Z", "payload": {"type": "message", "id": "msg_parent_1", "role": "assistant", "content": [{"type": "output_text", "text": "先建索引。"}]}},
            ]
            # Split file sharing the same native id with one extra message
            parent_b = [
                {"type": "session_meta", "payload": {"id": "sess-parent", "cwd": "/tmp/my-app"}},
                {"type": "response_item", "timestamp": "2026-07-09T07:01:00Z", "payload": {"type": "message", "id": "msg_parent_2", "role": "assistant", "content": [{"type": "output_text", "text": "再写单测。"}]}},
            ]
            # Forked child replays parent messages with rewritten outer timestamps + adds 1 new turn
            child_fork = [
                {"type": "session_meta", "payload": {"id": "sess-fork", "forked_from_id": "sess-parent", "cwd": "/tmp/my-app"}},
                {"type": "response_item", "timestamp": "2026-07-09T08:08:49Z", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "第一步做什么"}]}},
                {"type": "response_item", "timestamp": "2026-07-09T08:08:49Z", "payload": {"type": "message", "id": "msg_parent_1", "role": "assistant", "content": [{"type": "output_text", "text": "先建索引。"}]}},
                {"type": "response_item", "timestamp": "2026-07-09T08:10:00Z", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "分叉后的新问题"}]}},
                {"type": "response_item", "timestamp": "2026-07-09T08:10:05Z", "payload": {"type": "message", "id": "msg_fork_new", "role": "assistant", "content": [{"type": "output_text", "text": "分叉后的新回复。"}]}},
            ]
            (sdir / "rollout-a.jsonl").write_text("\n".join(json.dumps(x) for x in parent_a), encoding="utf-8")
            (sdir / "rollout-b.jsonl").write_text("\n".join(json.dumps(x) for x in parent_b), encoding="utf-8")
            (sdir / "rollout-fork.jsonl").write_text("\n".join(json.dumps(x) for x in child_fork), encoding="utf-8")
            with mock.patch.object(pathlib.Path, "home", return_value=root):
                sessions, meta = cc.collect_codex(2026)
            by_id = {s.session_id: s for s in sessions}
            # Same-id files merged: 1 user + 2 assistant = 3 messages
            self.assertEqual(len(by_id["sess-parent"].messages), 3)
            # Fork kept ONLY the 2 new post-fork messages (replayed parent user + assistant dropped!)
            self.assertEqual([m.text for m in by_id["sess-fork"].messages], ["分叉后的新问题", "分叉后的新回复。"])
            self.assertEqual(meta.get("fork_replays_deduped"), 2)

    def test_t3_pure_agent_run_assistant_reply_stripping_without_titles(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            db = root / ".t3" / "userdata" / "statev2.sqlite"
            db.parent.mkdir(parents=True)
            conn = sqlite3.connect(str(db))
            conn.execute("CREATE TABLE orchestration_v2_projection_provider_threads (provider_thread_id TEXT, thread_id TEXT, driver TEXT, payload_json TEXT)")
            conn.execute("CREATE TABLE orchestration_v2_projection_threads (thread_id TEXT, title TEXT, payload_json TEXT)")
            conn.execute("CREATE TABLE orchestration_v2_projection_runs (run_id TEXT, thread_id TEXT, payload_json TEXT)")
            conn.execute("CREATE TABLE orchestration_v2_projection_messages (message_id TEXT, thread_id TEXT, run_id TEXT, role TEXT, text TEXT, created_at TEXT, payload_json TEXT)")
            conn.execute("INSERT INTO orchestration_v2_projection_provider_threads VALUES ('pt-1','th-1','antigravity',?)", (json.dumps({"nativeThreadRef": {"nativeId": "nat-1"}}),))
            # Deliberately empty title to verify attribution still runs!
            conn.execute("INSERT INTO orchestration_v2_projection_threads VALUES ('th-1','',?)", (json.dumps({}),))
            conn.execute("INSERT INTO orchestration_v2_projection_runs VALUES ('run-human','th-1',?)", (json.dumps({"userMessageId": "m-u1"}),))
            conn.execute("INSERT INTO orchestration_v2_projection_runs VALUES ('run-cron','th-1',?)", (json.dumps({"userMessageId": "m-a1"}),))
            conn.execute("INSERT INTO orchestration_v2_projection_messages VALUES ('m-u1','th-1','run-human','user','帮我查一下日志','2026-12-15T10:00:00Z',?)", (json.dumps({"createdBy": "user"}),))
            conn.execute("INSERT INTO orchestration_v2_projection_messages VALUES ('m-u1-r','th-1','run-human','assistant','这是真人请求的回复','2026-12-15T10:00:10Z',?)", (json.dumps({"createdBy": "agent"}),))
            conn.execute("INSERT INTO orchestration_v2_projection_messages VALUES ('m-a1','th-1','run-cron','user','定时巡检触发消息','2026-12-15T14:30:00Z',?)", (json.dumps({"createdBy": "agent"}),))
            conn.execute("INSERT INTO orchestration_v2_projection_messages VALUES ('m-a1-r','th-1','run-cron','assistant','这是一条超长的定时任务自动输出回复','2026-12-15T14:30:10Z',?)", (json.dumps({"createdBy": "agent"}),))
            conn.commit()
            conn.close()
            with mock.patch.object(pathlib.Path, "home", return_value=root):
                ctx = cc.collect_t3_context()
            self.assertTrue(ctx["available"])
            self.assertEqual(ctx["titles"], {})
            self.assertEqual(len(ctx["agent_asst_sigs"]["nat-1"]), 1)

    def test_kimi_loop_events_pi_blank_strip_and_model_placeholder(self):
        self.assertEqual(cc.normalize_model("google/modelroute"), "")
        self.assertEqual(cc.normalize_model("provider/auto"), "")
        self.assertEqual(cc.normalize_model({"id": "kimi-k3"}), "kimi-k3")
        self.assertEqual(cc.project_name_from_cwd("/Users/x/projects/18-09-04"), "")
        self.assertEqual(cc.project_name_from_cwd("/Users/x/users-xiaoyubot-cod"), "")
        self.assertEqual(cc.project_name_from_cwd("/Users/x/2026-09-01-boi-boi-ai-x"), "")

        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            # Kimi loop_event recovery + dict meta.model + inputOther usage
            kdir = root / ".kimi-code" / "sessions" / "k-loop" / "agents" / "main"
            kdir.mkdir(parents=True)
            wire = [
                {"type": "context.append_message", "time": "2026-12-10T10:00:00Z", "message": {"role": "user", "origin": {"kind": "user"}, "content": "<system>img</system>帮我修图"}},
                {"type": "context.append_loop_event", "agentId": "main", "time": "2026-12-10T10:00:05Z", "event": {"type": "content.part", "turnId": "0", "step": 1, "part": {"type": "text", "text": "好的，"}}},
                {"type": "context.append_loop_event", "agentId": "main", "time": "2026-12-10T10:00:06Z", "event": {"type": "content.part", "turnId": "0", "step": 1, "part": {"type": "text", "text": "已经修好了。"}}},
                {"type": "context.append_loop_event", "agentId": "main", "time": "2026-12-10T10:00:07Z", "event": {"type": "step.end", "turnId": "0", "step": 1, "messageId": "km-1", "usage": {"inputOther": 100, "inputCacheRead": 50, "output": 20}}},
            ]
            (kdir / "wire.jsonl").write_text("\n".join(json.dumps(x) for x in wire), encoding="utf-8")
            # Pi Agent whitespace-only assistant replies dropped
            pdir = root / ".pi" / "agent" / "sessions"
            pdir.mkdir(parents=True)
            (pdir / "p1.jsonl").write_text(
                json.dumps({"type": "message", "timestamp": "2026-08-05T10:00:00Z", "message": {"role": "user", "content": "你好"}}) + "\n"
                + json.dumps({"type": "message", "timestamp": "2026-08-05T10:00:05Z", "message": {"role": "assistant", "content": "   \n  "}}) + "\n",
                encoding="utf-8",
            )
            with mock.patch.object(pathlib.Path, "home", return_value=root):
                ks, _ = cc.collect_kimi_code(2026)
                ps, _ = cc.collect_pi_style_jsonl("pi-agent", "Pi Agent", [pdir], 2026)
            self.assertEqual([m.text for m in ks[0].messages], ["帮我修图", "好的，已经修好了。"])
            self.assertEqual(ks[0].messages[1].tokens_in, 150)
            self.assertEqual(len(ps[0].messages), 1)

    def test_no_four_letter_persona_and_mixtape_month_slicing(self):
        # 1. Four-letter MBTI personality is completely retired
        self.assertFalse(hasattr(cc, "compute_personality"))
        self.assertFalse(hasattr(cc, "PERSONALITY_CATALOG"))

        # 2. Cross-month longest session slices turns strictly to each month; mixtape sorts by turns desc
        tz = dt.timezone(dt.timedelta(hours=8))
        cross_msgs = (
            [cc.MessageRec(dt.datetime(2026, 11, 28, 10, i, tzinfo=tz).timestamp(), "user", f"nov q {i}") for i in range(3)]
            + [cc.MessageRec(dt.datetime(2026, 12, 2, 10, i, tzinfo=tz).timestamp(), "user", f"dec q {i}") for i in range(6)]
        )
        noisy_asst = (
            [cc.MessageRec(dt.datetime(2026, 12, 5, 10, 0, tzinfo=tz).timestamp(), "user", "短提问")]
            + [cc.MessageRec(dt.datetime(2026, 12, 5, 10, i, tzinfo=tz).timestamp(), "assistant", f"reply {i}") for i in range(1, 25)]
        )
        sessions = [
            cc.SessionRec("antigravity", "Antigravity", "s-cross", title="跨月项目", project="projA", project_key="/p/a", messages=cross_msgs),
            cc.SessionRec("codex", "Codex", "s-noisy", title="工具刷屏会话", project="projB", project_key="/p/b", messages=noisy_asst),
        ]
        metrics = cc.aggregate_year(sessions, "2026", tz, [], user_name="小宇")
        # November longest session has 3 turns (NOT 9!), December has 6 turns
        self.assertEqual(metrics["months"][10]["longest_session"]["turns"], 3)
        self.assertEqual(metrics["months"][11]["longest_session"]["turns"], 6)
        # Mixtape strictly descending by turns (9 before 1, even though s-noisy has 25 messages!)
        turns_order = [x["turns"] for x in metrics["mixtape_top10"]]
        self.assertEqual(turns_order, sorted(turns_order, reverse=True))
        self.assertEqual(turns_order[0], 9)
        # User's own name excluded from keywords
        kws, _ = cc.extract_keywords_and_catchphrases(["小宇帮我画图", "小宇继续画图", "小宇看看画图"], exclude_words={"小宇"})
        self.assertNotIn("小宇", [k["word"] for k in kws])

    def test_word_duel_book_sum_heatmap_n8_and_exporter_security(self):
        # 1. word-duel: Three-Body parts sum to total (0.7 + 7.5 == 8.2) & u_pct + a_pct == 100.0%
        data = TestV3Data.series([TestV3Data.msg("2026-07-01T12:00")])
        data["totals"]["user_chars"] = 594_406
        data["totals"]["assistant_chars"] = 6_650_822
        data["totals"]["total_chars"] = 594_406 + 6_650_822
        card = rw.word_duel_card(data)
        self.assertIn("你写 0.7 套 · AI 回 7.5 套", card)
        self.assertNotIn("· 占 ", card)

        # 2. Heatmap n=8 always colors max day with top supernova peak tier
        hm = TestV3Data.series([TestV3Data.msg("2026-07-01T12:00")])
        hm["daily_heatmap"] = {f"2026-07-{d:02d}": d * 10 for d in range(1, 9)}
        self.assertIn(f'fill="{rw.HEATMAP_PALETTE[-1]}"', rw.render_heatmap_svg(hm))

        # 3. Exporter rejects symlink destination and validates Sub-filtered gradient PNG & missing IEND
        def chunk(name, content):
            return struct.pack(">I", len(content)) + name + content + struct.pack(">I", zlib.crc32(name + content))

        # Sub-filtered horizontal gradient: first pixel (10,20,30), every next delta (+1,+1,+1) -> constant filter bytes!
        sub_row = bytes([1, 10, 20, 30, 1, 1, 1, 1, 1, 1, 1, 1, 1])
        grad_png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 2, 8, 2, 0, 0, 0))
                    + chunk(b"IDAT", zlib.compress(sub_row * 2)) + chunk(b"IEND", b""))
        no_iend_png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 2, 8, 2, 0, 0, 0))
                       + chunk(b"IDAT", zlib.compress(sub_row * 2)))
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            gp = root / "grad.png"
            gp.write_bytes(grad_png)
            self.assertTrue(ec.has_picture(gp))
            nip = root / "no_iend.png"
            nip.write_bytes(no_iend_png)
            self.assertFalse(ec.has_picture(nip))
            # Symlink target must be refused (skip only if OS denies symlink privilege, e.g. unprivileged Windows)
            outside = root / "secret.txt"
            outside.write_text("keep me", encoding="utf-8")
            cards_dir = root / "cards"
            cards_dir.mkdir()
            link_png = cards_dir / "01-cover.png"
            try:
                link_png.symlink_to(outside)
            except OSError:
                link_png = None
            if link_png is not None:
                dummy_html = root / "index.html"
                dummy_html.write_text("<html></html>", encoding="utf-8")
                self.assertFalse(ec.export_card("chrome", dummy_html, "cover", link_png, (1080, 1440)))
                self.assertEqual(outside.read_text(encoding="utf-8"), "keep me")


class TestV67CollectorShareCard(unittest.TestCase):
    def test_share_card_placement_pack_assets_and_ban_badges(self):
        # 2026 report: share-card is strictly second-to-last (right before ada-stinger)
        msgs = [
            TestV3Data.msg("2026-07-05T11:00", "user", "能不能帮我画一张图片"),
            TestV3Data.msg("2026-07-05T11:01", "assistant", "好的，马上帮你生成高清图片。" * 40),
            TestV3Data.msg("2026-07-06T11:05", "user", "能不能再优化一下图片质感"),
            TestV3Data.msg("2026-07-06T11:06", "assistant", "已优化完成。" * 40),
        ]
        metrics = TestV3Data.series(msgs, "2026", name="小宇")
        metrics["top_models"] = [{"model": "gemini-4-neon-xhigh", "count": 42, "share": 0.65}]
        metrics["totals"]["models_used"] = 5
        metrics["totals"]["delegated_sessions"] = 48
        ed = rw.build_default_editorial(metrics)
        doc_vid = rw.render_html(metrics, ed, include_video=True)
        doc_novid = rw.render_html(metrics, ed, include_video=False)

        idx = ec.CardIndex()
        idx.feed(doc_vid)
        self.assertEqual(idx.ids[-1], "share-card")
        self.assertNotIn("closing", idx.ids)
        self.assertIn("share-card", ec.DEFAULT_CARDS)
        self.assertIn("share-card", ec.select_cards("core", idx.ids))

        # Static HTML defaults to data-pack="opened" for instant PNG export & Panorama
        sec = TestV6Story.sections(doc_vid)["share-card"]
        self.assertIn('data-pack="opened"', sec)
        self.assertIn('class="collector-card card-plate-mode"', sec)
        self.assertIn('data-card-id="', sec)
        self.assertIn('class="cc-export-spec"', sec)
        self.assertIn('class="pack-dial"', sec)
        self.assertIn('data-pack-video="card_pack_open"', sec)
        # Never used Claude -> must NOT falsely brag "Claude 0 封号 · 稳如老狗"
        self.assertNotIn("稳如老狗", sec)
        self.assertIn("Codex", sec)
        # v8 normalizes effort suffixes cleanly via public_model_name()
        self.assertIn("Gemini 4 Neon", sec)
        self.assertNotIn("gemini-4-neon-xhigh", sec)
        self.assertNotIn('data-pack-video="card_pack_open"', TestV6Story.sections(doc_novid)["share-card"])

        # Dynamic Claude ban note ONLY appears when Claude was actually used or bans reported (zero pill chips!)
        metrics["claude_bans"] = {"detected_incidents": 0, "confirmed_error_logs": 0, "chat_mentions": 0, "manual_override": None, "claude_used": True, "claude_messages": 12, "incidents": []}
        c_safe = rw.share_card(metrics, ed)
        self.assertIn("cc-ban-note", c_safe)
        self.assertIn("稳如老狗", c_safe)
        self.assertNotIn("cc-stamp", c_safe)

        metrics["claude_bans"] = {"detected_incidents": 2, "confirmed_error_logs": 2, "chat_mentions": 0, "manual_override": None, "claude_used": True, "claude_messages": 2, "incidents": []}
        c_warn = rw.share_card(metrics, ed)
        self.assertIn("Claude 封号 ×2", c_warn)

        metrics["claude_bans"]["manual_override"] = 5
        c_danger = rw.share_card(metrics, ed)
        self.assertIn("Claude 封号 ×5", c_danger)
        self.assertIn("越封越勇", c_danger)

        # Non-2026 report: share-card draws only from timeless editions and closes the report
        m25 = TestV3Data.series([TestV3Data.msg("2025-05-01T10:00")], "2025")
        doc25 = rw.render_html(m25, rw.build_default_editorial(m25), include_video=False)
        idx25 = ec.CardIndex()
        idx25.feed(doc25)
        self.assertEqual(idx25.ids[-1], "share-card")
        self.assertNotIn("closing", idx25.ids)
        cid25 = re.search(r'data-card-id="([^"]+)"', doc25).group(1)
        self.assertTrue(next(c for c in rw.CARD_CATALOG if c["id"] == cid25)["timeless"])

        # Empty report renders gracefully without errors
        empty = TestV3Data.series([], "2026")
        doc_empty = rw.render_html(empty, rw.build_default_editorial(empty), include_video=False)
        self.assertIn("待揭晓", TestV6Story.sections(doc_empty)["share-card"])

    def test_v70_blindbox_16_card_catalog_probabilities_and_swat_game(self):
        # 16 cards in catalog, all plates present on disk, exact 100.0% sum, BLG & Cologne Major at 0.5%
        self.assertEqual(len(rw.CARD_CATALOG), 16)
        self.assertAlmostEqual(sum(c["prob"] for c in rw.CARD_CATALOG), 100.0, places=6)
        by_id = {c["id"]: c for c in rw.CARD_CATALOG}
        self.assertEqual(by_id["15-blg-s16-worlds"]["prob"], 0.5)
        self.assertEqual(by_id["16-cologne-major"]["prob"], 0.5)
        self.assertEqual(by_id["14-math-722"]["prob"], 7.0)
        for c in rw.CARD_CATALOG:
            self.assertTrue((rw.ASSETS / c["plate"]).is_file(), f"Missing plate {c['plate']}")

        msgs = [TestV3Data.msg("2026-08-15T14:00", "user", "能不能帮我看看图片排版")]
        metrics = TestV3Data.series(msgs, "2026", name="小宇")
        ed = rw.build_default_editorial(metrics)

        # Deterministic card selection by ID/keyword & single-plate embedding (Scheme B) + 3D Blender card back
        self.assertTrue((rw.ASSETS / "cards" / "card_back.webp").is_file(), "Missing Blender 3D card_back.webp")
        doc_blg = rw.render_html(metrics, ed, include_video=False, card_choice="blg")
        self.assertIn('data-card-id="15-blg-s16-worlds"', doc_blg)
        self.assertIn('data-rarity="UR"', doc_blg)
        self.assertIn('data-prob="0.5%"', doc_blg)
        self.assertIn('.cc-plate{background-image:url("data:image/webp;base64,', doc_blg)
        self.assertIn('.cc-back-plate{background-image:url("data:image/webp;base64,', doc_blg)
        self.assertIn('data-card-flip', doc_blg)
        self.assertIn('class="cc-face cc-back"', doc_blg)
        self.assertIn('NO. 15 / 16 · UR · 0.5%', doc_blg)
        # v8 moved swat arcade into on-demand #swat-modal triggered from share-card
        self.assertIn('id="swat-modal"', doc_blg)
        self.assertIn('data-open-swat', doc_blg)
        self.assertIn('data-swat-arena', doc_blg)
        self.assertIn('#brand-openai', doc_blg)
        self.assertIn('#brand-claude', doc_blg)

        # --no-game omits bonus arcade modal & trigger cleanly
        doc_nogame = rw.render_html(metrics, ed, include_video=False, include_game=False, card_choice="math")
        self.assertNotIn('id="swat-modal"', doc_nogame)
        self.assertNotIn('data-open-swat', TestV6Story.sections(doc_nogame)["share-card"])
        self.assertIn('data-card-id="14-math-722"', doc_nogame)

        # --no-mascot excludes fan-art whale card from automatic blind-box draws
        for seed in range(40):
            drawn = rw.draw_collector_card(metrics, "auto", seed=f"nomascot-{seed}", include_mascot=False)
            self.assertNotEqual(drawn["id"], "10-blue-whale-girl")

        with self.assertRaises(ValueError):
            rw.draw_collector_card(metrics, card_choice="nonexistent-card-id")

    def test_v68_studio_brand_colophon_opt_out_and_custom_qr(self):
        msgs = [TestV3Data.msg("2026-08-15T14:00", "user", "请帮我看看年度报告排版")]
        metrics = TestV3Data.series(msgs, "2026", name="小宇")
        ed = rw.build_default_editorial(metrics)

        # Default brand_mode="yushu": intro credit + minimal in-card colophon & PNG QR + download/share + epilogue modal
        doc_on = rw.render_html(metrics, ed, include_video=False)
        self.assertIn("宇数工作室 出品", doc_on)
        self.assertIn("同款扫码获得", doc_on)
        self.assertIn('cc-qr-slot brand-qr', doc_on)
        self.assertNotIn('class="brand-strip', doc_on)
        self.assertNotIn("回复「AI年报」", TestV6Story.sections(doc_on)["share-card"])
        self.assertIn('data-card-download', TestV6Story.sections(doc_on)["share-card"])
        self.assertIn('data-card-share', TestV6Story.sections(doc_on)["share-card"])
        self.assertIn('class="brand-qr', doc_on)
        self.assertIn('.brand-qr{background-image:url("data:image/png;base64,', doc_on)
        self.assertIn('id="studio-modal"', doc_on)
        self.assertIn('data-open-studio', doc_on)
        self.assertIn("小宇Boi", doc_on)
        self.assertFalse(re.search(r'<(?:script|img|link)\b[^>]+(?:src|href)="https?://', doc_on))

        # Opt-out brand_mode="off": completely clean white-label output (download/share buttons still work)
        doc_off = rw.render_html(metrics, ed, include_video=False, brand_mode="off")
        self.assertNotIn("宇数工作室", doc_off)
        self.assertNotIn('cc-qr-slot', TestV6Story.sections(doc_off)["share-card"])
        self.assertNotIn('id="studio-modal"', doc_off)
        self.assertNotIn('class="studio-trigger', doc_off)
        self.assertNotIn('.brand-qr{background-image:', doc_off)
        self.assertIn('data-card-download', TestV6Story.sections(doc_off)["share-card"])

        # Custom --brand-qr override embeds provided PNG once
        with tempfile.TemporaryDirectory() as tmp:
            fake_png = pathlib.Path(tmp) / "custom_qr.png"
            raw = b"\x89PNG\r\n\x1a\nCUSTOM_QR_BYTES"
            fake_png.write_bytes(raw)
            doc_custom = rw.render_html(metrics, ed, include_video=False, brand_qr=str(fake_png))
            encoded = base64.b64encode(raw).decode("ascii")
            self.assertEqual(doc_custom.count(encoded), 1)
            self.assertIn(f'data:image/png;base64,{encoded}', doc_custom)

    def test_v611_redaction_no_false_positives_and_hardened_secrets(self):
        # Normal developer prompts mentioning password/口令 must NOT be mangled
        benign = "Please fix password reset flow, check password_hash and password validation, 口令 skill 没问题"
        self.assertEqual(cc.redact_text(benign, redact_pii=False), benign)
        self.assertEqual(cc.redact_text(benign, redact_pii=True), benign)

        # Real secrets (PKCS#8, github_pat_, lowercase bearer, Stripe, app_secret, Aliyun, Zhipu, URL creds)
        secrets_raw = (
            "-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcw\n-----END PRIVATE KEY-----\n"
            "pat=github_pat_11ABCDEFGH0123456789_abcdefghijk "
            "bearer AbCdEf1234567890_token "
            "sk_live_1234567890abcdefghij "
            "app_secret: myVerySecretValue123 "
            "LTAI5tAbCdEfGhIjKlMnOpQr "
            "0123456789abcdef0123456789abcdef.AbCdEf1234567890 "
            "postgres://admin:S3cr3t+Pass@db.internal:5432/app "
            '{"password": "my+Pass12345"}'
        )
        safe = cc.redact_text(secrets_raw, redact_pii=False)
        for leak in (
            "MIIEvQIBADAN", "github_pat_11ABC", "AbCdEf1234567890_token",
            "sk_live_123456", "myVerySecretValue123", "LTAI5tAbCdEf",
            "0123456789abcdef0123456789abcdef", "S3cr3t+Pass", "my+Pass12345",
        ):
            self.assertNotIn(leak, safe)

        # PII trailing punctuation, Windows space username, Chinese ID, WeChat ID
        pii_raw = r"Contact alice@example.org. Server 203.0.113.4. File C:\Users\Alice Wang\Notes\a.txt ID 11010119900307123X wxid_demo98765"
        safe_pii = cc.redact_text(pii_raw, redact_pii=True)
        for leak in ("alice@example.org", "203.0.113.4", "Alice Wang", "11010119900307123X", "wxid_demo98765"):
            self.assertNotIn(leak, safe_pii)
        self.assertIn("[EMAIL].", safe_pii)
        self.assertIn("[IP].", safe_pii)

    def test_v611_collector_timestamps_surrogates_bom_takeout_and_ban_clause(self):
        # Nanosecond epoch & NaN & 7-digit ISO fractional offset
        self.assertIsNotNone(cc.parse_timestamp(1770000000_000_000_000))
        self.assertIsNone(cc.parse_timestamp(float("nan")))
        ts_iso = cc.parse_timestamp("2026-01-01T00:30:00.1234567+08:00")
        self.assertIsNotNone(ts_iso)
        self.assertEqual(dt.datetime.fromtimestamp(ts_iso, tz=dt.timezone.utc).year, 2025)

        # Cross-clause mention ("Claude ... 微信被封") must NOT trigger Claude ban
        sess = cc.SessionRec("codex", "Codex", "s-ban", messages=[
            cc.MessageRec(cc.parse_timestamp("2026-06-15T10:00:00+08:00"), "user",
                          "我在 Claude 上写代码，结果我的微信账号被封禁了", 22),
        ])
        bans = cc.detect_claude_bans([sess], 2026, dt.timezone(dt.timedelta(hours=8)))
        self.assertEqual(bans["detected_incidents"], 0)

        # Lone UTF-16 surrogate & UTF-8 BOM JSON import & --as-of Z must not crash
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            root = pathlib.Path(tmp)
            bom_json = root / "export.json"
            payload = [{"id": "c1", "messages": [
                {"role": "user", "timestamp": "2026-05-01T10:00:00Z", "content": "hello \ud800 world"},
                {"role": "assistant", "timestamp": "2026-05-01T10:01:00Z", "content": "ok"},
            ]}]
            bom_json.write_bytes(b"\xef\xbb\xbf" + json.dumps(payload, ensure_ascii=True).encode("utf-8"))
            out_dir = root / "out"
            rc = cc.main(["--sources", "none", "--year", "2026", "--tz", "UTC",
                          "--import", str(bom_json), "--as-of", "2026-12-31T23:59:59Z", "--out", str(out_dir)])
            self.assertEqual(rc, 0)
            data = json.loads((out_dir / "raw-metrics.json").read_text(encoding="utf-8"))
            self.assertEqual(data["totals"]["total_messages"], 2)

        # Localized Traditional Chinese Google Takeout ZIP
        with tempfile.TemporaryDirectory() as tmp:
            zpath = pathlib.Path(tmp) / "takeout.zip"
            items = [{
                "header": "Gemini Apps",
                "title": "已提示：測試繁體 Takeout",
                "time": "2026-04-10T12:00:00.000Z",
                "safeHtmlItem": [{"html": "<p>回覆內容</p>"}],
            }]
            with zipfile.ZipFile(zpath, "w") as zf:
                zf.writestr("Takeout/我的活動/Gemini Apps/我的活動.json", json.dumps(items, ensure_ascii=False))
            recs = cc.collect_imported_path(zpath)
            self.assertGreaterEqual(sum(len(s.messages) for s in recs), 1)

    def test_v611_renderer_strict_errors_bom_editorial_and_glyph_fallback(self):
        msgs = [TestV3Data.msg("2026-08-15T14:00", "user", "测试一下")]
        metrics = TestV3Data.series(msgs, "2026", name="陈鑫淼")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            mpath = root / "raw-metrics.json"
            mpath.write_text(json.dumps(metrics, ensure_ascii=False), encoding="utf-8")

            # Missing --editorial and missing --brand-qr must fail explicitly
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(rw.main(["--metrics", str(mpath), "--editorial", str(root / "missing.json")]), 1)
                self.assertEqual(rw.main(["--metrics", str(mpath), "--brand-qr", str(root / "missing.png")]), 1)

            # UTF-8 BOM editorial with flexible month keys ('2026-08', '²') works without crashing
            ed_path = root / "editorial.json"
            ed_obj = {"months": {"2026-08": {"headline": "八月衝刺"}, "²": {"headline": "bad"}, "01": {"headline": "编造空白月"}}}
            ed_path.write_bytes(b"\xef\xbb\xbf" + json.dumps(ed_obj, ensure_ascii=False).encode("utf-8"))
            with contextlib.redirect_stdout(io.StringIO()) as out_buf:
                self.assertEqual(rw.main(["--metrics", str(mpath), "--editorial", str(ed_path), "--no-video"]), 0)
            res = json.loads(out_buf.getvalue())
            self.assertIn("08", res.get("editorial_applied_months", []))
            doc = (root / "index.html").read_text(encoding="utf-8")
            md = (root / "wrapped-summary.md").read_text(encoding="utf-8")
            self.assertIn('sans-fallback', doc)
            self.assertIn('@陈鑫淼', doc)
            self.assertIn('data-year="2026"', doc)
            self.assertNotIn("编造空白月", md)

            # Studio modal does not double-escape ampersands
            modal = rw.studio_modal({
                "id": "t", "studio_zh": "A & B", "studio_en": "A & B",
                "account": "X&Y", "keyword": "K", "url": "https://example.com/?a=1&b=2",
                "qr_asset": "brand/yushu_qr.png",
            })
            self.assertNotIn("&amp;amp;", modal)

    def test_v611_frontend_css_js_exporter_and_ps1_hardening(self):
        css = (rw.ASSETS / "report.css").read_text(encoding="utf-8")
        js = (rw.ASSETS / "report.js").read_text(encoding="utf-8")
        ps1 = (pathlib.Path(__file__).resolve().parents[1] / "install.ps1").read_text(encoding="utf-8")
        self.assertIn("--sans:", css)
        self.assertNotIn("@media (scripting:enabled)", css)
        self.assertIn("closeDialog", js)
        self.assertIn("card-preview-modal", js)
        # PowerShell 5.1 bug guard: must not combine -LiteralPath with -Include on Get-ChildItem
        self.assertNotRegex(ps1, r"Get-ChildItem[^\n]*-LiteralPath[^\n]*-Include")

        # Exporter preset differentiation keeps default card clean and suffixes non-card presets
        with tempfile.TemporaryDirectory() as tmp:
            source = pathlib.Path(tmp) / "index.html"
            source.write_text('<section id="cover" class="slide"></section>', encoding="utf-8")
            seen_names = []
            def fake_export(_b, _h, _cid, out_png, *_a, **_kw):
                seen_names.append(out_png.name)
                return True
            with mock.patch.object(ec, "find_browsers", return_value=["/fake/chrome"]), \
                    mock.patch.object(ec, "export_card", side_effect=fake_export), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(ec.main(["--html", str(source), "--cards", "cover", "--preset", "card"]), 0)
                self.assertEqual(ec.main(["--html", str(source), "--cards", "cover", "--preset", "story"]), 0)
            self.assertEqual(seen_names, ["01-cover.png", "01-cover-story.png"])


class TestV80T3InspiredAndCompression(unittest.TestCase):
    def test_public_model_name_and_offline_api_spend(self):
        # Effort/reasoning suffixes stripped cleanly so variants unify
        self.assertEqual(cc.public_model_name("gemini-4-neon-xhigh"), "Gemini 4 Neon")
        self.assertEqual(cc.public_model_name("Gemini 4 Neon (High)"), "Gemini 4 Neon")
        self.assertEqual(cc.public_model_name("gpt-6.3-astra-medium"), "GPT-6.3 Astra")
        self.assertEqual(cc.public_model_name("claude-opus-4-6-max"), "Claude Opus 4.6")
        self.assertEqual(cc.public_model_name("deepseek-v4-pro"), "DeepSeek V4")

        # Equivalent API spend with cached read/write discount: (model, t_in, t_cr, t_cw, t_out)
        usd_std = cc.estimate_turn_usd("gpt-6.3-astra", 1_000_000, 0, 0, 100_000)
        usd_cached = cc.estimate_turn_usd("gpt-6.3-astra", 1_000_000, 900_000, 0, 100_000)
        self.assertGreater(usd_std, usd_cached)
        self.assertGreater(usd_cached, 0)
        self.assertEqual(cc.estimate_turn_usd("", 1000, 0, 0, 1000), 0.0)

    def test_quiet_window_family_timeline_launches_and_orchestration(self):
        tz = dt.timezone(dt.timedelta(hours=8))
        # Quiet window: active 09:00..23:59, silent 01:00..08:00
        hourly = [4, 0, 0, 0, 0, 0, 0, 0, 1, 15, 22, 30, 28, 25, 30, 35, 32, 28, 20, 18, 25, 30, 22, 12]
        qw = cc._compute_quiet_window(hourly)
        self.assertIsNotNone(qw)
        self.assertEqual((qw["from"], qw["to"]), (1, 9))
        self.assertEqual(qw["length"], 8)

        # Full v8 aggregation exercising families, spend, launches, orchestration, city, thread ribbon & behavior title
        sessions = []
        # 1. Early adopter launch hits (GPT-6.2 Astra released 2026-11-17T18:00Z)
        # Plus multi-day longest thread across 3 days (12 user turns)
        long_msgs = []
        base_l = dt.datetime(2026, 11, 17, 20, 30, tzinfo=dt.timezone.utc).timestamp()  # 2.5h after GPT-6.2 Astra launch!
        for d in range(3):
            for k in range(4):
                ts = base_l + d * 86400 + k * 600
                long_msgs.append(cc.MessageRec(ts, "user", f"重构架构第 {d}-{k} 步", model="gpt-6.2-astra"))
                long_msgs.append(cc.MessageRec(ts + 120, "assistant", "已完成架构重构与测试。" * 10,
                                               model="gpt-6.2-astra", tokens_in=50_000, tokens_out=12_000, tokens_cache_read=30_000))
        sessions.append(cc.SessionRec("codex", "Codex", "s-long", title="架构重构主线", project="WrappedV8", messages=long_msgs))

        # 2. Late-November shift to Gemini (higher spend, fewer prompts -> contrast headline!)
        nov_msgs = []
        nov_base = dt.datetime(2026, 11, 26, 10, 0, tzinfo=tz).timestamp()
        for k in range(6):
            ts = nov_base + k * 900
            nov_msgs.append(cc.MessageRec(ts, "user", f"Gemini 深度设计 {k}", model="gemini-4-neon-xhigh"))
            nov_msgs.append(cc.MessageRec(ts + 180, "assistant", "详细设计方案如下。" * 15,
                                          model="gemini-4-neon-xhigh", tokens_in=4_000_000, tokens_out=400_000, tokens_cache_read=1_000_000))
        sessions.append(cc.SessionRec("antigravity", "Antigravity", "s-nov", title="视觉系统设计", project="WrappedV8", messages=nov_msgs))

        # 3. Super workday (>24h combined agent runtime on 2026-12-20) + Away work + Cross-model handoffs via t3_extra
        dec_base = dt.datetime(2026, 12, 20, 10, 0, tzinfo=tz).timestamp()
        provider_turns = []
        for agent_i in range(12):
            # 12 concurrent agents running 2.5h each (<=3h realism cap) = 30.0h > 24h in one calendar day!
            provider_turns.append({
                "thread_id": f"t3-th-{agent_i}",
                "native_ids": [],
                "title": f"并行任务 {agent_i}",
                "started_at": dec_base + 1800,
                "ended_at": dec_base + 1800 + 9000,
                "model": "gpt-6.3-astra",
                "usage_status": "",
                "local_command": False,
            })
        # Human prompts: 4 quick bursts at 10:00, then a 5h break until 15:05 while agents keep working!
        dec_msgs = []
        for k in range(4):
            dec_msgs.append(cc.MessageRec(dec_base + k * 60, "user", f"启动六个子代理并行干活 {k}", model="gpt-6.3-astra"))
            dec_msgs.append(cc.MessageRec(dec_base + k * 60 + 20, "assistant", "已派发。", model="gpt-6.3-astra", tokens_in=100_000, tokens_out=20_000))
        for k in range(2):
            dec_msgs.append(cc.MessageRec(dec_base + 5 * 3600 + 300 + k * 60, "user", f"回来验收成果 {k}", model="gpt-6.3-astra"))
            dec_msgs.append(cc.MessageRec(dec_base + 5 * 3600 + 330 + k * 60, "assistant", "全部完成。", model="gpt-6.3-astra", tokens_in=100_000, tokens_out=20_000))
        sessions.append(cc.SessionRec("codex", "Codex", "s-dec", title="并发冲刺", project="WrappedV8", messages=dec_msgs))
        t3_extra = {
            "provider_turns": provider_turns,
            "handoffs": [
                {"thread_id": "t3-th-0", "ended_at": dec_base + 7200, "from_model": "gemini-4-neon-xhigh", "to_model": "gpt-6.3-astra"}
                for _ in range(12)
            ],
            "phone_prompts": 15,
        }
        metrics = cc.aggregate_year(sessions, "2026", tz, [], user_name="Tester", t3_extra=t3_extra)
        self.assertGreaterEqual(metrics["spend"]["total_usd"], 10.0)
        self.assertEqual(metrics["spend"]["contrast"]["prompt_family"], "openai")
        self.assertEqual(metrics["spend"]["contrast"]["spend_family"], "gemini")
        self.assertIsNotNone(metrics["family_timeline"])
        self.assertGreaterEqual(len(metrics["family_timeline"]["periods"]), 3)
        self.assertGreaterEqual(metrics["family_timeline"]["switches"], 1)
        self.assertTrue(any("GPT-6.2 Astra" in x["model"] and x["wait_hours"] < 4.0 for x in metrics["model_launches"]))
        self.assertGreaterEqual(metrics["orchestration"]["peak_concurrent"]["count"], 6)
        self.assertIsNotNone(metrics["orchestration"]["super_workday"])
        self.assertGreater(metrics["orchestration"]["super_workday"]["agent_hours"], 24.0)
        self.assertIsNotNone(metrics["orchestration"]["away_work"])
        self.assertGreater(metrics["orchestration"]["away_work"]["away_hours"], 2.0)
        self.assertEqual(metrics["orchestration"]["handoffs"][0]["from"], "Gemini 4 Neon")
        self.assertEqual(metrics["orchestration"]["handoffs"][0]["to"], "GPT-6.3 Astra")
        self.assertEqual(metrics["orchestration"]["handoffs"][0]["tasks"], 12)
        self.assertEqual(len(metrics["longest_session_days"]), 3)
        self.assertTrue(metrics["behavior_title"].get("zh"))

        ed = rw.build_default_editorial(metrics)
        html_doc = rw.render_html(metrics, ed, include_video=False)
        cards = TestV6Story.sections(html_doc)
        for sid in ("families", "spend", "orchestration", "heatmap", "mixtape", "before-active", "share-card"):
            self.assertIn(sid, cards, f"Missing v8 slide {sid}")
        self.assertNotIn("persona", cards)
        self.assertNotIn("closing", cards)
        self.assertNotIn("launches", cards)
        self.assertFalse(hasattr(rw, "launches_card"))
        self.assertIn('class="day-compare rise"', cards["orchestration"])
        self.assertIn('class="crew-row', cards["orchestration"])
        self.assertIn('class="bill-hero rise"', cards["spend"])
        self.assertIn("年度账单", cards["spend"])
        self.assertIn('class="wave-canvas"', cards["heatmap"])
        self.assertIn('class="mt-hero rise"', cards["mixtape"])
        self.assertIn('class="mt-bars"', cards["mixtape"])
        self.assertNotIn('tape-canvas', cards["mixtape"])
        self.assertNotIn("DBPM", html_doc)
        self.assertNotIn("soul_code", html_doc)
        self.assertIn('class="quiet-band"', cards["clock"])
        self.assertNotIn("Air Traffic Controller", html_doc)
        self.assertNotIn("Your year as a city", html_doc)
        self.assertNotIn("cash-svg", html_doc)
        self.assertNotIn("年度算力小票", html_doc)

        md_doc = rw.render_markdown(metrics, ed)
        self.assertIn("等效 API 算力账单", md_doc)
        self.assertIn("## Agent 编排与深度画像", md_doc)
        self.assertIn("抢鲜试新最快", md_doc)

    def test_t3_v8_scheduled_import_mobile_turns_and_subagent_handoffs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            db = root / ".t3" / "userdata" / "statev2.sqlite"
            db.parent.mkdir(parents=True)
            conn = sqlite3.connect(str(db))
            conn.execute("CREATE TABLE orchestration_v2_projection_provider_threads (provider_thread_id TEXT, thread_id TEXT, driver TEXT, payload_json TEXT)")
            conn.execute("CREATE TABLE orchestration_v2_projection_threads (thread_id TEXT, title TEXT, default_provider TEXT, payload_json TEXT)")
            conn.execute("CREATE TABLE orchestration_v2_projection_runs (run_id TEXT, thread_id TEXT, provider TEXT, payload_json TEXT)")
            conn.execute("CREATE TABLE orchestration_v2_projection_messages (message_id TEXT, thread_id TEXT, run_id TEXT, role TEXT, text TEXT, created_at TEXT, payload_json TEXT)")
            conn.execute("CREATE TABLE orchestration_v2_projection_provider_turns (turn_id TEXT, thread_id TEXT, provider_thread_id TEXT, state TEXT, started_at TEXT, completed_at TEXT, payload_json TEXT)")
            conn.execute("CREATE TABLE orchestration_v2_projection_subagents (subagent_id TEXT, thread_id TEXT, run_id TEXT, driver TEXT, origin TEXT, completed_at TEXT, payload_json TEXT)")
            conn.execute("INSERT INTO orchestration_v2_projection_provider_threads VALUES ('pt-p','th-p','antigravity',?)", (json.dumps({"nativeThreadRef": {"nativeId": "nat-p"}}),))
            conn.execute("INSERT INTO orchestration_v2_projection_threads VALUES ('th-p','主线程','antigravity',?)", (json.dumps({"modelSelection": {"model": "gemini-4-neon-xhigh"}}),))
            conn.execute("INSERT INTO orchestration_v2_projection_threads VALUES ('import:old','导入历史','codex',?)", (json.dumps({}),))
            conn.execute("INSERT INTO orchestration_v2_projection_runs VALUES ('r1','th-p','antigravity',?)", (json.dumps({"modelSelection": {"model": "gemini-4-neon-xhigh"}}),))
            # Mobile human message + scheduledTaskId automated message
            conn.execute("INSERT INTO orchestration_v2_projection_messages VALUES ('m1','th-p','r1','user','手机发来的真实消息','2026-12-01T10:00:00Z',?)",
                         (json.dumps({"createdBy": "user", "creationSource": "mobile"}),))
            conn.execute("INSERT INTO orchestration_v2_projection_messages VALUES ('m2','th-p','r2','user','自动定时任务推送','2026-12-01T11:00:00Z',?)",
                         (json.dumps({"createdBy": "user", "scheduledTaskId": "sched-99"}),))
            conn.execute("INSERT INTO orchestration_v2_projection_provider_turns VALUES ('turn-1','th-p','pt-p','completed','2026-12-01T10:00:00Z','2026-12-01T10:05:00Z',?)",
                         (json.dumps({"turnTokenUsage": {"usageStatus": "complete", "models": ["gemini-4-neon-xhigh"], "inputTokens": 12000, "outputTokens": 3000, "cachedInputTokens": 4000}}),))
            conn.execute("INSERT INTO orchestration_v2_projection_subagents VALUES ('sub-1','th-p','r1','codex','app_owned','2026-12-01T10:03:00Z',?)",
                         (json.dumps({"model": "gpt-6.3-astra"}),))
            conn.commit()
            conn.close()
            with mock.patch.object(pathlib.Path, "home", return_value=root):
                ctx = cc.collect_t3_context()
            self.assertEqual(ctx["phone_prompts"], 1)
            self.assertEqual(len(ctx["agent_msg_fps"].get("nat-p", set())), 1)  # scheduledTaskId stripped!
            self.assertEqual(len(ctx["provider_turns"]), 1)
            self.assertEqual(ctx["provider_turns"][0]["cached_input_tokens"], 4000)
            self.assertEqual(len(ctx["handoffs"]), 1)
            self.assertEqual(ctx["handoffs"][0]["from_model"], "gemini-4-neon-xhigh")
            self.assertEqual(ctx["handoffs"][0]["to_model"], "gpt-6.3-astra")

    def test_v83_scratch_project_filtering_spoken_topics_and_md_link_clean(self):
        # 1. Reject ephemeral scratch paths, post-date-strip HH-MM-SS timestamps, URL slugs, UUIDs & CJK-stripped stutter slugs
        for bad in (
            "/Users/x/WorkBuddy AI/2026-10-20-17-35-00",
            "/Users/x/projects/2026-10-20-17-35-00",
            "/Users/x/Documents/Codex/2026-10-09/b-up-boi-ai-ai-ai-2",
            "/Users/x/projects/b-up-boi-ai-ai-ai-2",
            "/Users/x/projects/https-app-notion-com-p-xiaoyuboi",
            "/Users/x/.t3/scratch/2026-12-18-2026-12-18-00-30-a862af0f",
            "/Users/x/projects/40282ebc-6fe1-421f-a454-a837492b363e",
            "/Users/x/projects/app-promo-film-app-app",
        ):
            self.assertEqual(cc.project_name_from_cwd(bad), "", f"Should filter noisy cwd: {bad}")
        for good, expected in (
            ("/Users/x/Projects/ai-wrapped-skill", "ai-wrapped-skill"),
            ("/Users/x/Projects/MacOverseas", "MacOverseas"),
            ("/Users/demo/Projects/token-receipt", "token-receipt"),
        ):
            self.assertEqual(cc.project_name_from_cwd(good), expected)

        # 2. Spoken keywords lead monthly topics & acronyms prettify ("gta" -> "GTA"), Markdown links stripped from session highlight
        tz = dt.timezone(dt.timedelta(hours=8))
        msgs = [
            cc.MessageRec(dt.datetime(2026, 10, 8, 14, i, tzinfo=tz).timestamp(), "user", "帮我做 gta 游戏网站")
            for i in range(6)
        ]
        s = cc.SessionRec("codex", "Codex", "s-oct", title="[https://github.com/Lakr233/vphone-cli](https://github.com/Lakr233/vphone-cli)", project="demo-repo", project_key="/p/demo-repo", messages=msgs)
        m = cc.aggregate_year([s], "2026", tz, [])
        ed = rw.build_default_editorial(m)
        oct_ed = ed["months"]["10"]
        self.assertIn("GTA", oct_ed["topics"])
        self.assertEqual(oct_ed["headline"], f"这个月，你常提到「{oct_ed['topics'][0]}」")
        self.assertNotIn("](https://", oct_ed["highlight"])
        self.assertIn("github.com/Lakr233/vphone-cli", oct_ed["highlight"])

        # 3. Tear-seam golden glow (.pack-mouth) must fade out immediately when pack enters 'opening' state
        css_text = (rw.ASSETS / "report.css").read_text(encoding="utf-8")
        self.assertIn('.share-card[data-pack="opening"] :is(.pack-tear-trigger, .pack-dial, .pack-orbit, .pack-shadow, .pack-mouth)', css_text)

    def test_v85_families_mono_svg_motion_and_legend_interaction(self):
        # 1. Verify assets/family-mono-icons.json covers all 8 families with pure monochrome currentColor SVGs
        icons_path = rw.ASSETS / "family-mono-icons.json"
        self.assertTrue(icons_path.is_file(), "Missing family-mono-icons.json")
        icons = json.loads(icons_path.read_text(encoding="utf-8"))
        self.assertEqual(set(icons.keys()), set(rw.FAMILY_COLORS.keys()))
        hex_re = re.compile(r"#[0-9a-fA-F]{3,8}\b")
        for fam, svg in icons.items():
            self.assertIn('viewBox="0 0 24 24"', svg, fam)
            self.assertIn("currentColor", svg, fam)
            self.assertIsNone(hex_re.search(svg), f"Multi-color hex found in {fam}: {svg}")
            for banned in ("url(#", "linearGradient", "radialGradient", "<image", "rgb(", "hsl("):
                self.assertNotIn(banned, svg, f"Disallowed token {banned} in {fam}")

        # 2. 6-month view: mono seals, adaptive thresholds (thin < 0.095 omitted, mid logo-only, dominant >= 0.24 logo+pct)
        fams = ["openai", "gemini", "claude", "deepseek", "kimi", "minimax"]
        periods_6 = [
            {"start": f"2026-{m:02d}-01", "total": 120, "leader": "openai" if m < 10 else "gemini",
             "shares": {"openai": 0.42 if m < 10 else 0.16, "gemini": 0.18 if m < 10 else 0.46,
                        "claude": 0.14, "deepseek": 0.12, "kimi": 0.10, "minimax": 0.04}}
            for m in range(7, 13)
        ]
        metrics_6 = {
            "family_timeline": {"unit": "month", "switches": 1, "leaders": ["openai", "gemini"],
                                "families_present": fams, "periods": periods_6},
            "model_reign": {"ranking": [{"model": "GPT-6.2 Astra", "days": 68}, {"model": "Gemini 4 Neon", "days": 51}]},
        }
        card_6 = rw.families_card(metrics_6)
        defs_m = re.search(r'<style class="fam-mono-defs">(.*?)</style>', card_6, re.S)
        self.assertIsNotNone(defs_m, "Missing inline monochrome CSS icon rules")
        self.assertNotIn("url(%23", defs_m.group(1))
        self.assertNotIn("<use ", card_6, "Should use GPU-cached CSS SVG textures instead of heavy <svg><use> Shadow DOM")
        for fam in fams:
            self.assertIn(f'.fam-ico-{fam}{{background-image:url("data:image/svg+xml,', defs_m.group(1))
            self.assertIn(f'fam-ico-{fam}" data-mono-family="{fam}"', card_6)
            self.assertIn(f'class="fam-key" data-family="{fam}"', card_6)
        # Stagger motion custom properties & interactive segment attributes
        self.assertIn("--col-step:56ms", card_6)
        for col in range(6):
            self.assertIn(f'class="fam-col" style="--col:{col}"', card_6)
        self.assertIn("--seg:0;", card_6)
        self.assertIn('data-family="gemini"', card_6)
        self.assertIn('data-pct="46"', card_6)
        self.assertIn('data-period="10月"', card_6)
        self.assertIn('aria-pressed="false"', card_6)
        self.assertIn('class="fam-tip"', card_6)
        # CountUp counters on switches & bottom Ecosystem pulse days
        self.assertIn('data-final="1"', card_6)
        self.assertIn('data-final="68"', card_6)
        self.assertIn('data-final="51"', card_6)
        # Dominant lead (>= 0.24 & <= 9 cols) gets logo + pct; thin (< 0.095, minimax 4%) gets NO .fam-mark
        self.assertIn('class="fam-seg is-lg has-pct"', card_6)
        self.assertIn('<b class="fam-pct">46%</b>', card_6)
        minimax_segs = re.findall(r'<i class="fam-seg[^"]*"[^>]*data-family="minimax"[^>]*>.*?</i>', card_6, re.S)
        self.assertEqual(len(minimax_segs), 6)
        for seg in minimax_segs:
            self.assertIn("is-thin", seg)
            self.assertNotIn("fam-mark", seg)
        # Medium non-lead (claude 14%) gets .fam-mark without .fam-pct
        claude_segs = re.findall(r'<i class="fam-seg[^"]*"[^>]*data-family="claude"[^>]*>.*?</i>', card_6, re.S)
        self.assertTrue(claude_segs and all("fam-mark" in s and "fam-pct" not in s for s in claude_segs))

        # 3. 12-month dense view: mono Logo only (zero .fam-pct clutter on narrow 12-col stacks)
        periods_12 = [
            {"start": f"2026-{m:02d}-01", "total": 100, "leader": "claude",
             "shares": {"claude": 0.45, "openai": 0.30, "gemini": 0.15, "qwen": 0.06, "other": 0.04}}
            for m in range(1, 13)
        ]
        metrics_12 = {
            "family_timeline": {"unit": "month", "switches": 0, "leaders": ["claude"],
                                "families_present": ["claude", "openai", "gemini", "qwen", "other"], "periods": periods_12},
            "model_reign": {"ranking": []},
        }
        card_12 = rw.families_card(metrics_12)
        self.assertIn('class="fam-chart is-dense" style="--col-step:32ms"', card_12)
        self.assertIn('class="fam-col" style="--col:11"', card_12)
        self.assertNotIn("fam-pct", card_12)
        self.assertIn('.fam-ico-qwen{background-image:', card_12)
        self.assertIn('.fam-ico-other{background-image:', card_12)

        # 3b. >6 families (all 8 families across periods while families_present only carries Top 6):
        # all 8 symbols, legend buttons, and segments must render (other placed last) with flex-grow sum >= 1
        top6 = ["openai", "claude", "gemini", "deepseek", "kimi", "qwen"]
        periods_8 = [
            {"start": "2026-07-01", "total": 100, "leader": "openai",
             "shares": {"openai": 0.30, "claude": 0.25, "gemini": 0.20, "deepseek": 0.15, "kimi": 0.10}},
            {"start": "2026-08-01", "total": 100, "leader": "minimax",
             "shares": {"minimax": 0.36, "other": 0.24, "qwen": 0.20, "openai": 0.20}},
            {"start": "2026-09-01", "total": 100, "leader": "claude",
             "shares": {"claude": 0.40, "qwen": 0.25, "minimax": 0.20, "other": 0.14, "kimi": 0.01}},
        ]
        metrics_8 = {
            "family_timeline": {"unit": "month", "switches": 2, "leaders": ["openai", "minimax", "claude"],
                                "families_present": top6, "periods": periods_8},
            "model_reign": {"ranking": []},
        }
        card_8 = rw.families_card(metrics_8)
        legend_order = re.findall(r'class="fam-key" data-family="([^"]+)"', card_8)
        self.assertEqual(len(legend_order), 8)
        self.assertEqual(set(legend_order), set(rw.FAMILY_COLORS.keys()))
        self.assertEqual(legend_order[-1], "other")
        for fam in rw.FAMILY_COLORS:
            self.assertIn(f'.fam-ico-{fam}{{background-image:', card_8)
            self.assertIn(f'data-family="{fam}"', card_8)
        # Ensure each non-empty column fills 100% stack height (flex-grow sum >= 1.0 even when 1% sliver filtered)
        for stack_html in re.findall(r'<div class="fam-stack">(.*?)</div>', card_8, re.S):
            grows = [float(x) for x in re.findall(r'style="flex:([0-9.]+)\s+0\s+0;', stack_html)]
            self.assertGreaterEqual(sum(grows), 1.0)

        # 4. Lean compositor-only column wave choreography (no per-segment drop-shadow/::after layer explosion),
        # static export & reduced-motion guardrails + JS legend spotlight & drag pass-through
        css_text = (rw.ASSETS / "report.css").read_text(encoding="utf-8")
        js_text = (rw.ASSETS / "report.js").read_text(encoding="utf-8")
        for token in (
            "@keyframes famColRise",
            ".families.entering .fam-stack",
            "contain: layout paint",
            ".export .fam-tip { display: none !important }",
            ".export :is(.rise,.filament,.pulse,.tower,.blink,.bar,.skyline,.fam-stack,.mt-bar,.mt-meter i)",
        ):
            self.assertIn(token, css_text)
        # Perf regression guard: avoid per-segment pseudo-element/filter layer storms on families entrance
        self.assertNotIn(".families.entering .fam-stack i::after", css_text)
        self.assertNotIn("famSheen", css_text)
        self.assertNotIn("famMarkPop", css_text)
        for token in ("famSlide.dataset.famFocus", "interactive.matches('.fam-seg')", "resetFamiliesTransient", "if (lockedFam === f)"):
            self.assertIn(token, js_text)

    def test_v87_mixtape_intuitive_hero_daily_bars_and_runners(self):
        """v8.7: Longest chats replaces cryptic cassette canvas with #01 Hero + labeled daily bars + #02-#05 scaled meters."""
        metrics = {
            "target_year_int": 2026,
            "longest_session": {
                "date": "2026-12-10", "time": "10:05", "month": 12,
                "turns": 111, "messages": 405, "duration_min": 1121.6,
                "app": "Antigravity", "title": "明日方舟 MAA 大模型低耗托管方案设计",
            },
            "longest_session_days": [
                {"day": "2026-12-10", "prompts": 36},
                {"day": "2026-12-11", "prompts": 14},
                {"day": "2026-12-15", "prompts": 25},
                {"day": "2026-12-16", "prompts": 29},
                {"day": "2026-12-17", "prompts": 5},
                {"day": "2026-12-25", "prompts": 2},
            ],
            "mixtape_top10": [
                {"rank": 1, "title": "明日方舟 MAA 大模型低耗托管方案设计", "app": "Antigravity", "date": "2026-12-10", "turns": 111, "messages": 405},
                {"rank": 2, "title": "AI 聊天年度回顾 Skill", "app": "Antigravity", "date": "2026-12-23", "turns": 106, "messages": 195},
                {"rank": 3, "title": "MacGPS 虚拟定位项目交接", "app": "Antigravity", "date": "2026-11-26", "turns": 83, "messages": 203},
                {"rank": 4, "title": "GitHub Star 总数合集", "app": "Antigravity", "date": "2026-12-18", "turns": 81, "messages": 165},
                {"rank": 5, "title": "济南游戏群成员地图", "app": "Antigravity", "date": "2026-12-14", "turns": 73, "messages": 136},
            ],
        }
        html_card = rw.mixtape_card(metrics)
        self.assertNotIn("tape-canvas", html_card)
        self.assertNotIn("SIDE A", html_card)
        self.assertIn("18.7 小时", html_card)
        self.assertIn("18.7h", html_card)
        self.assertIn("峰值 12/10 · 36 轮", html_card)
        self.assertIn("Peak 12/10 · 36 turns", html_card)
        # Hero title appears once (no #01 duplicate in runners list)
        self.assertEqual(html_card.count("明日方舟 MAA 大模型低耗托管方案设计"), 1)
        # 6 daily labeled bars with 12/10 marked as peak
        self.assertEqual(len(re.findall(r'class="mt-col(?:\s+is-peak)?"', html_card)), 6)
        self.assertIn('class="mt-col is-peak" style="--i:0" data-day="12/10" data-prompts="36"', html_card)
        # Runners start at 02..05 with proportional bars
        ranks = re.findall(r'<span class="mt-rank">(\d+)</span>', html_card)
        self.assertEqual(ranks, ["02", "03", "04", "05"])
        self.assertEqual(len(re.findall(r'class="mt-meter"', html_card)), 4)

        # Dense (>9 active days) switches to compact bar mode + date range footer
        dense_metrics = dict(metrics)
        dense_metrics["longest_session_days"] = [
            {"day": f"2026-12-{d:02d}", "prompts": d + 2} for d in range(1, 13)
        ]
        dense_html = rw.mixtape_card(dense_metrics)
        self.assertIn('class="mt-bars is-dense"', dense_html)
        self.assertIn('class="mt-range"', dense_html)

        # Single-day session omits daily bar chart and shows up to 5 runners
        single_metrics = dict(metrics)
        single_metrics["longest_session_days"] = [{"day": "2026-12-10", "prompts": 111}]
        single_metrics["mixtape_top10"] = metrics["mixtape_top10"] + [
            {"rank": 6, "title": "第六条长聊测试", "app": "Codex", "date": "2026-12-19", "turns": 60, "messages": 110},
        ]
        single_html = rw.mixtape_card(single_metrics)
        self.assertNotIn('class="mt-days"', single_html)
        self.assertEqual(re.findall(r'<span class="mt-rank">(\d+)</span>', single_html), ["02", "03", "04", "05", "06"])

        # Verify legacy paintCassetteDeck removed and interactive mixtape bar controller wired
        js_text = (rw.ASSETS / "report.js").read_text(encoding="utf-8")
        self.assertNotIn("paintCassetteDeck", js_text)
        for token in ("refreshMixtapeUI", "resetMixtapeTransient", "mixtapeSlide.querySelectorAll('.mt-col')"):
            self.assertIn(token, js_text)

    def test_v87_plugin_manifest_and_installer_consistency(self):
        """Regression guard: plugin & marketplace manifests align on v8.7.0 and valid ./ skill paths."""
        repo_root = pathlib.Path(__file__).resolve().parent.parent
        root_manifest = json.loads((repo_root / "plugin.json").read_text(encoding="utf-8"))
        claude_manifest = json.loads((repo_root / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        marketplace = json.loads((repo_root / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))

        self.assertEqual(root_manifest["version"], "8.7.0")
        self.assertEqual(claude_manifest["version"], "8.7.0")
        self.assertTrue(marketplace.get("description", "").strip())
        self.assertTrue(marketplace.get("plugins"))
        for entry in marketplace["plugins"]:
            self.assertEqual(entry["version"], "8.7.0")

        for name, manifest in (("plugin.json", root_manifest), (".claude-plugin/plugin.json", claude_manifest)):
            skills = manifest.get("skills", [])
            self.assertTrue(skills, f"{name} missing skills list")
            for sp in skills:
                self.assertTrue(sp.startswith("./"), f"{name} skill path must start with './': {sp}")
                self.assertNotIn("..", sp, f"{name} skill path must not contain '..': {sp}")
                self.assertTrue((repo_root / sp / "SKILL.md").is_file(), f"{name} skill path missing SKILL.md: {sp}")
            desc = manifest.get("description", "")
            for stale in ("14–20 slide", ">24h workday clock", "model launch speed", "3D isometric activity city", "serpentine thread ribbon"):
                self.assertNotIn(stale, desc, f"{name} description still references retired feature: {stale}")

        # Windows PowerShell installer stays pure ASCII without UTF-8 BOM and enforces strict binding & realpath checks
        ps1_bytes = (repo_root / "install.ps1").read_bytes()
        self.assertFalse(ps1_bytes.startswith(b"\xef\xbb\xbf"), "install.ps1 must not have UTF-8 BOM")
        self.assertTrue(all(b < 128 for b in ps1_bytes), "install.ps1 must be pure ASCII for PowerShell 5.1 safety")
        ps1_text = ps1_bytes.decode("ascii")
        for token in ("[CmdletBinding()]", '[Alias("Symlink")]', '[Alias("h")]', "GetFinalPathNameByHandleW", "export_cards.py"):
            self.assertIn(token, ps1_text)

        # Chronicle reference has no dead links or retired standalone starship slide anchors
        chronicle_doc = (repo_root / "skills" / "ai-wrapped" / "references" / "chronicle-2026.md").read_text(encoding="utf-8")
        self.assertNotIn("deepseek_whale_girl.webp", chronicle_doc)
        self.assertNotIn("#starship", chronicle_doc)
        self.assertNotIn("starship-log", chronicle_doc)

    def test_github_star_guidance_offline_and_whitelabel(self):
        repo_url = rw.DEFAULT_BRAND["repo_url"]
        msgs = [TestV3Data.msg("2026-08-15T14:00", "user", "帮我复盘今年的项目")]
        metrics = TestV3Data.series(msgs, "2026", name="小宇")
        ed = rw.build_default_editorial(metrics)

        # Default brand includes Star CTA on share-card, studio-modal, share caption URL, and Markdown footer
        doc_on = rw.render_html(metrics, ed, include_video=False)
        share_sec_on = TestV6Story.sections(doc_on)["share-card"]
        self.assertIn(f'data-open-url="{repo_url}"', share_sec_on)
        self.assertIn(f'data-share-url="{repo_url}"', share_sec_on)
        self.assertIn("去 GitHub 点颗 Star 收藏", doc_on)
        self.assertNotRegex(doc_on, r'(?:src|href)="(?:https?:)?//|@import\s|url\(["\']?https?:')
        md_on = rw.render_markdown(metrics, ed)
        self.assertIn(repo_url, md_on)
        self.assertIn("Star", md_on)

        # White-label brand_mode="off" strips every Star CTA, share URL, studio modal, and Markdown footer
        doc_off = rw.render_html(metrics, ed, include_video=False, brand_mode="off")
        share_sec_off = TestV6Story.sections(doc_off)["share-card"]
        self.assertNotIn("data-open-url", share_sec_off)
        self.assertNotIn("data-share-url", share_sec_off)
        self.assertNotIn(repo_url, doc_off)
        md_off = rw.render_markdown(metrics, ed, brand_mode="off")
        self.assertNotIn(repo_url, md_off)

        # Repo-level guidance touchpoints remain wired and strictly forbid auto-starring
        repo_root = pathlib.Path(__file__).resolve().parents[1]
        agents_doc = (repo_root / "AGENTS.md").read_text(encoding="utf-8")
        skill_doc = (repo_root / "skills" / "ai-wrapped" / "SKILL.md").read_text(encoding="utf-8")
        readme_zh = (repo_root / "README.md").read_text(encoding="utf-8")
        readme_en = (repo_root / "README.en.md").read_text(encoding="utf-8")
        landing = (repo_root / "docs" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Never** auto-star", agents_doc)
        self.assertIn("严禁**私自调用 `gh`", skill_doc)
        self.assertIn("img.shields.io/github/stars/yushu-ing/ai-wrapped", readme_zh)
        self.assertIn("img.shields.io/github/stars/yushu-ing/ai-wrapped", readme_en)
        self.assertIn("toast-star", landing)
        self.assertIn("data-star-count", landing)
        self.assertIn("renderToast()", landing)
        report_js = (rw.ASSETS / "report.js").read_text(encoding="utf-8")
        self.assertIn("window.open(url, '_blank', 'noopener,noreferrer')", report_js)
        self.assertIn("activeFlash", report_js)

    def test_spoiler_free_delivery_guardrails(self):
        msgs = [TestV3Data.msg("2026-08-15T14:00", "user", "帮我复盘今年的项目")]
        metrics = TestV3Data.series(msgs, "2026", name="小宇")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            mpath = root / "raw-metrics.json"
            mpath.write_text(json.dumps(metrics, ensure_ascii=False), encoding="utf-8")

            # Default blind-box render seals drawn_card from stdout and emits recency delivery guardrail
            buf_auto = io.StringIO()
            with contextlib.redirect_stdout(buf_auto):
                self.assertEqual(rw.main(["--metrics", str(mpath), "--no-video"]), 0)
            res_auto = json.loads(buf_auto.getvalue())
            self.assertEqual(res_auto.get("blind_box"), "sealed")
            self.assertNotIn("drawn_card", res_auto)
            rule = res_auto.get("agent_delivery_rule", "")
            self.assertIn("Do NOT run export_cards.py", rule)
            self.assertIn("do NOT embed card images", rule)
            self.assertIn("editorial.json", rule)

            # Explicit --card still returns drawn_card for developer/preview usage
            buf_explicit = io.StringIO()
            with contextlib.redirect_stdout(buf_explicit):
                self.assertEqual(rw.main(["--metrics", str(mpath), "--no-video", "--card", "gpt"]), 0)
            res_explicit = json.loads(buf_explicit.getvalue())
            self.assertNotIn("blind_box", res_explicit)
            self.assertEqual(res_explicit.get("drawn_card", {}).get("id"), "01-gpt-openai")

            # Successful PNG export reminds agents not to embed card images inline in chat
            html_path = root / "index.html"
            buf_export = io.StringIO()
            with mock.patch.object(ec, "find_browsers", return_value=["/fake/chrome"]), \
                    mock.patch.object(ec, "export_card", return_value=True), \
                    contextlib.redirect_stdout(buf_export):
                self.assertEqual(ec.main(["--html", str(html_path), "--cards", "opening"]), 0)
            res_export = json.loads(buf_export.getvalue())
            self.assertIn("do NOT embed exported card images inline in chat", res_export.get("agent_delivery_rule", ""))

        # Docs strictly separate export_cards.py from Step 4 and ban spoilers/thumbnails/internal files
        repo_root = pathlib.Path(__file__).resolve().parents[1]
        skill_doc = (repo_root / "skills" / "ai-wrapped" / "SKILL.md").read_text(encoding="utf-8")
        agents_doc = (repo_root / "AGENTS.md").read_text(encoding="utf-8")
        readme_zh = (repo_root / "README.md").read_text(encoding="utf-8")
        readme_en = (repo_root / "README.en.md").read_text(encoding="utf-8")

        step4_block = skill_doc.split("## 4. 生成报告与零剧透交付", 1)[1].split("## 5. 按需批量导出 PNG", 1)[0]
        step4_code = re.search(r"```bash\n(.*?)```", step4_block, re.S)
        self.assertIsNotNone(step4_code)
        self.assertNotIn("export_cards.py", step4_code.group(1))
        self.assertIn("零剧透交付规范", step4_block)
        self.assertIn("严禁剧透报告内容", step4_block)
        self.assertIn("严禁自动导图与贴图", step4_block)
        self.assertIn("默认跳过本节", skill_doc)
        self.assertIn("NEVER spoil", agents_doc)
        self.assertIn("Do NOT run `<SKILL_DIR>/scripts/export_cards.py` by default", agents_doc)
        self.assertIn("零剧透交付", readme_zh)
        self.assertIn("Spoiler-Free", readme_en)


if __name__ == "__main__":
    unittest.main()

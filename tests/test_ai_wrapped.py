#!/usr/bin/env python3
"""Automated unit & end-to-end tests for ai-wrapped skill."""

from __future__ import annotations

import base64
import contextlib
import datetime as dt
import io
import json
import pathlib
import re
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
        self.assertEqual(len(metrics["personality"]["code"]), 4)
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
        self.assertIn("intro-theater", html_doc)
        self.assertIn("flip-card", html_doc)
        self.assertIn('class="matrix rise"', html_doc)
        self.assertIn('class="skyline"', html_doc)
        self.assertIn("星海蓝", html_doc)
        self.assertIn('class="flip-toggle rise"', html_doc)
        self.assertIn("森林绿", html_doc)
        self.assertIn("晚霞红", html_doc)
        self.assertIn("data-count=", html_doc)
        self.assertIn("较上个活跃月", html_doc)
        self.assertIn("聊到忘了时间", html_doc)
        self.assertEqual(html_doc.count('class="tower"'), 12)
        self.assertEqual(html_doc.count('class="disc"'), 4)
        self.assertEqual(html_doc.count('class="trait rise"'), 4)
        self.assertEqual(html_doc.count("data:image/jpeg;base64,"), 5 + len(rw.NEWS_PHOTOS))
        self.assertTrue("requestAnimationFrame" in html_doc and "IntersectionObserver" in html_doc)
        self.assertFalse("setInterval(" in html_doc or "https://fonts." in html_doc)
        self.assertFalse(re.search(r'<(?:script|img|link)\b[^>]+(?:src|href)="https?://', html_doc))
        index = ec.CardIndex()
        index.feed(html_doc)
        self.assertEqual(len(index.ids), 28)
        self.assertEqual(index.ids[9:21], [f"month-{n:02}" for n in range(1, 13)])
        self.assertEqual(index.ids[-7:], ["starship", "mixtape", "persona", "models", "crowns", "finale", "ada-stinger"])
        self.assertIn("story-mode", html_doc)
        self.assertEqual(html_doc.count('class="slide reader-page quiet"'), 7)
        self.assertEqual(html_doc.count('class="news-strip rise"'), 5)
        self.assertEqual(md_doc.count('月科技新闻**'), 12)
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
        tallies = re.findall(r'class="tower".*?<title>(.*?)</title>', rw.night_city(metrics))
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
        self.assertEqual(re.findall(r'>([A-Z]{3})</text>', chart), rw.MONTH_NAMES_SHORT)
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
        self.assertNotIn(data["personality"]["code"], rw.personality_card(data, ed))
        self.assertNotIn(data["personality"]["code"], rw.render_markdown(data, ed))
        self.assertNotIn("0 个日子", ed["year_end_letter"])
        doc = rw.render_html(data, ed)
        self.assertEqual(doc.count("本月暂无本机记录"), 12)
        self.assertNotIn('class="jump-active ', doc)
        self.assertNotIn('id="models"', doc)
        self.assertNotIn('id="crowns"', doc)
        self.assertEqual(doc.count('class="slide reader-page quiet"'), 12)
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(rw, "ASSETS", pathlib.Path(folder)):
            self.assertEqual(rw.embedded_art(), "")

    def test_sensitive_fragments_and_unsafe_markup_stay_out_of_cards(self):
        secret = "x" * 16
        msg = "加上插图，api：" + secret
        self.assertNotIn(secret, cc.redact_text(msg))
        data = self.series([self.msg("2026-03-01T21:00", text=msg)], name="</title><script>alert(3)</script>")
        ed = rw.merge_editorial(rw.build_default_editorial(data), {
            "months": {"3": {"headline": '<img src=x onerror="bad">'}},
            "top_topics": ["Tea & coffee", "A < B"],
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
        self.assertEqual(art.count("data:image/jpeg;base64,"), 5)
        self.assertEqual(art.count("data:image/webp;base64,"), 3)

    def test_netease_palette_and_cinema_loops(self):
        styles = (rw.ASSETS / "report.css").read_text(encoding="utf-8")
        # Zero tea-stain brown / murky ochre hexes
        for bad in ("#24150d", "#713a21", "#775109", "#fae6cf"):
            self.assertNotIn(bad, styles.lower())
            self.assertFalse(any(bad in "".join(t).lower() for t in rw.MONTH_THEMES))
        # Deduplicated 4090 Cycles 60fps loops payload & opt-out
        loops_tag = rw.embedded_cinema_loops(True)
        self.assertIn('id="cinema-3d"', loops_tag)
        payload = json.loads(re.search(r">(\{.*\})<", loops_tag).group(1))
        self.assertEqual(set(payload.keys()), set(rw.CINEMA_LOOPS))
        self.assertEqual(rw.embedded_cinema_loops(False), "")
        data = TestV3Data.series([TestV3Data.msg("2026-10-12T23:30", text="做一个网易云风格年度报告")])
        ed = rw.build_default_editorial(data)
        doc_with = rw.render_html(data, ed, include_video=True)
        doc_without = rw.render_html(data, ed, include_video=False)
        self.assertIn('id="cinema-3d"', doc_with)
        self.assertEqual(doc_with.count('<video class="cinema-bg"'), 7)
        self.assertEqual(doc_with.count('aria-hidden="true"></video>'), 7)
        self.assertEqual(doc_with.count('data-loop="hero_horizon"'), 2)
        self.assertEqual(doc_with.count('data-loop="crystal_vinyl"'), 2)
        self.assertIn('data-loop="crystal_vinyl"', doc_with.split('</dialog>')[0])
        self.assertEqual(len(payload), 5)
        for key, encoded in payload.items():
            source = rw.ASSETS / "cinema3d" / (key + "_loop.mp4")
            self.assertEqual(base64.b64decode(encoded), source.read_bytes())
            self.assertEqual(doc_with.count(encoded), 1)
        self.assertIn('id="starship"', doc_without)
        self.assertIn(base64.b64encode((rw.ASSETS / "art/starship_catch.jpg").read_bytes()).decode(), doc_without)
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
            "manual_override": None, "incidents": [],
        })
        radar = rw.ban_radar(data)
        self.assertIn('data-final="0"', radar)
        self.assertIn('data-brand="claude"', radar)
        self.assertIn("仅据本机", radar)
        self.assertIn("本地检测到 0 次 Claude 封号", rw.render_markdown(data,rw.build_default_editorial(data)))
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


class TestV5Story(unittest.TestCase):
    @staticmethod
    def report(months=(7, 8, 9, 10, 11, 12), year="2026", edits=None):
        msgs = [TestV3Data.msg(f"{year}-{n:02}-01T13:00") for n in months]
        metrics = TestV3Data.series(msgs, year)
        ed = rw.merge_editorial(rw.build_default_editorial(metrics), edits)
        return rw.render_html(metrics, ed, include_video=False)

    @staticmethod
    def sections(doc):
        return dict(re.findall(r'<section id="([\w-]+)"(.*?)</section>', doc, re.S))

    def test_each_month_gets_its_own_issue_or_headline(self):
        doc = self.report()
        cards = self.sections(doc)
        self.assertEqual(list(cards)[9:21], [f"month-{i:02}" for i in range(1, 13)])
        self.assertNotIn("reader-page", cards)
        self.assertEqual(set(rw.ISSUES), {f"{i:02}" for i in range(1, 13)})
        for n in range(1, 13):
            key = f"{n:02}"
            page = cards[f"month-{key}"]
            self.assertEqual(page.count('data-lang="zh"'), 1)
            self.assertEqual(page.count('data-lang="en"'), 1)
            for lang in ("zh", "en"):
                article = rw.ISSUES[key][lang]
                self.assertEqual(len(article["paragraphs"]), 3)
                self.assertIn(rw.esc(article["title" if n < 7 else "brief"]), re.sub(r"<[^>]+>", "", page))
            self.assertIn("ai-dispatch.local", page)
            self.assertEqual('class="kpis rise"' in page, n >= 7)
            self.assertEqual('class="reader-body"' in page, n < 7)
            self.assertEqual('class="news-strip rise"' in page, n >= 7)
            self.assertIn(f'data-to="month-{key}"', cards["month-echo"])
        self.assertIn("全民「养龙虾」", cards["month-02"])
        self.assertIn("500 元", cards["month-02"])
        self.assertIn("The Lobster Rush", cards["month-02"])
        self.assertIn("Claude Opus 4.6", cards["month-02"])
        self.assertIn("GPT-Ada 邀请预览", cards["ada-stinger"])
        self.assertEqual(list(cards)[-2:], ["finale", "ada-stinger"])
        for i, page in enumerate(cards.values(), 1):
            self.assertIn(f">{i:02} / {len(cards):02}<", page)

    def test_news_photos_shared_across_languages_and_scoped_to_their_article(self):
        doc = self.report()
        pages = self.sections(doc)
        all_active = self.report(range(1, 13))
        other_year = self.report((), year="2024")
        custom = self.report(edits={"months": {"01": {"chronicle": False}, "02": {"chronicle": "本月自定义"}}})
        for month in range(1, 7):
            key = f"{month:02d}"
            data = (rw.ASSETS / "news" / f"news_{key}.jpg").read_bytes()
            self.assertTrue(data.startswith(b"\xff\xd8"))
            encoded = base64.b64encode(data).decode("ascii")
            self.assertEqual(doc.count(encoded), 1)
            self.assertEqual(all_active.count(encoded), 1)
            self.assertEqual(pages[f"month-{key}"].count(f'data-photo="{key}"'), 2)
            self.assertNotIn(encoded, other_year)
            self.assertEqual(encoded in custom, month > 2)
        self.assertNotIn('data-photo="', other_year)
        self.assertNotIn('class="news-hero"', pages["month-07"])
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(rw, 'ASSETS', pathlib.Path(tmp)):
            self.assertNotIn('class="news-hero"', rw.issue_card(2, "2026", rw.ISSUES["02"]))

    def test_first_active_shortcuts_and_navigation_across_gaps(self):
        doc = self.report((4, 8))
        cards = self.sections(doc)
        self.assertIn('jump-intro" data-to="month-04"', doc)
        self.assertIn('jump-cover" data-to="month-04"', cards["cover"])
        self.assertIn('jump-issue" data-to="month-04"', cards["month-03"])
        self.assertIn('jump-issue" data-to="month-08"', cards["month-05"])
        self.assertNotIn('jump-issue', cards["month-09"])
        self.assertNotIn('jump-cover', self.sections(self.report((1,)))["cover"])
        self.assertEqual(doc.count('class="active-month"'), 2)
        self.assertEqual(doc.count('class="quiet-month"'), 10)
        self.assertTrue(set(re.findall(r'data-to="([^"]+)"', doc)) <= cards.keys())

    def test_dated_editions_highlight_literal_phrases_in_either_format(self):
        dates = ("27–30", "05–19", "05–18", "21–23", "19–28", "08–30",
                 "08–28", "16", "03–29", "06–26", "14–20", "11–22")
        for month, day in enumerate(dates, 1):
            issue = rw.ISSUES[f"{month:02d}"]
            date = f"2026.{month:02d}.{day}"
            self.assertEqual(issue["date"], date)
            for layout in (rw.news_strip(month, issue), rw.issue_card(month, "2026", issue)):
                self.assertEqual(layout.count(f'<span class="press-date">{date}</span>'), 1)
                for lang in ("zh", "en"):
                    article = issue[lang]
                    # A model label or a topic containing punctuation must survive
                    # highlighting without changing the actual displayed text.
                    full = 'class="reader-body"' in layout
                    lines = (article["paragraphs"] if full else
                             [article["brief"], article.get("dispatch", "")])
                    expected = [word for word in article["focus"] if any(word in line for line in lines)]
                    self.assertIn(len(expected), (1, 2))
                    for phrase in expected:
                        self.assertIn(f'<mark class="hl">{rw.esc(phrase)}</mark>', layout)
                    plain = re.sub(r"<[^>]+>", "", layout)
                    for line in lines:
                        self.assertIn(rw.esc(line), plain)
        active = self.report(range(1, 13))
        self.assertEqual(active.count('<template id="edition-month-'), 12)
        # The fixture has no model tags. Supplemental issues do not add pages.
        self.assertEqual(len(self.sections(active)), 27)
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
        readers = self.sections(self.report(()))
        self.assertEqual(len(set(rw.POSTER_LAYOUTS)), 6)
        self.assertEqual(len(set(rw.READER_LAYOUTS)), 6)
        for month in range(1, 13):
            key = f"month-{month:02}"
            poster, reader = posters[key], readers[key]
            layout = rw.READER_LAYOUTS[(month-1) % 6]
            self.assertIn(f'data-layout="{rw.POSTER_LAYOUTS[(month-1) % 6]}"', poster)
            self.assertIn(f'data-layout="{layout}"', reader)
            self.assertIn(f'<template id="edition-{key}" data-layout="{layout}"', active)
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
        card = self.sections(doc)["month-07"]
        self.assertIn('<mark class="hl">&lt;原文&gt;</mark>', card)
        self.assertIn('<mark class="hl">A+B</mark>', card)
        self.assertIn('&lt;b&gt;7 July&lt;/b&gt;', card)
        self.assertNotIn('2026.07.08', doc)
        self.assertNotIn('edition-month-07', doc)
        self.assertNotIn('Grok 4.5', card)
        self.assertIn('class="press-date">2026.07</span>',
                      rw.news_strip(7, rw.month_news({"target_year_int": 2026}, 7, {"chronicle": "自定义"})))

    def test_turns_and_charts_encode_the_final_data_before_animation(self):
        data = TestV3Data.series([TestV3Data.msg("2026-07-01T02:00"),
                                  TestV3Data.msg("2026-07-31T23:00"),
                                  TestV3Data.msg("2026-07-31T23:05")])
        cards = self.sections(rw.render_html(data, rw.build_default_editorial(data), False))
        for key, style in {"heatmap": "push", "month-01": "page-flip",
                           "clock": "pixel-dissolve", "starship": "warp-zoom", "apps": "iris"}.items():
            self.assertIn(f'data-transition="{style}"', cards[key])
        self.assertIn('stroke-dashoffset="0.62500"', rw.orbit(.375, "test"))
        self.assertIn('width:37.5000%', rw.share_line(.375))
        day = rw.daily_sparkline(data, 7)
        self.assertEqual(day.count("<title>"), 31)
        self.assertIn("7 月 31 日 · 2 条", day)
        self.assertIn('class="crest" cx="413.00" cy="4.00"', day)
        self.assertEqual(rw.daily_sparkline(data, 6), "")
        self.assertEqual(cards["clock"].count('class="hour"'), 24)
        self.assertIn("23:00 · 2 条", cards["clock"])
        axes = [axis["pct"] for axis in data["personality"]["axes"]]
        self.assertIn(f'points="0,{-axes[0]} {axes[1]},0 0,{axes[2]} {-axes[3]},0"', cards["persona"])

    def test_custom_news_is_escaped_and_independent_of_year(self):
        report = self.report((7,), "2025", {"months": {
            "1": {"chronicle": {"zh": "<龙虾>", "en": "News & notes", "brand": "openclaw"}},
            "07": {"chronicle": "编辑手记"},
        }})
        cards = self.sections(report)
        self.assertNotIn("ada-stinger", cards)
        self.assertNotIn("GPT-6 Astra", report)
        self.assertIn("&lt;龙虾&gt;", cards["month-01"])
        self.assertIn("News &amp; notes", cards["month-01"])
        self.assertIn('data-brand="openclaw"', cards["month-01"])
        self.assertEqual(cards["month-07"].count("编辑手记"), 2)
        self.assertIn('class="news-strip rise"', cards["month-07"])
        self.assertIn("本月未检测到本地记录", cards["month-02"])
        quiet = self.sections(self.report(edits={"months": {"02": {"chronicle": False}, "7": {"chronicle": False}}}))
        self.assertNotIn("Lobster Rush", quiet["month-02"])
        self.assertNotIn("news-strip", quiet["month-07"])

    def test_real_assets_and_safe_fallbacks_for_brand_families(self):
        matches = {
            "gemini-4-neon-xhigh": "gemini", "openai/gpt-6-astra": "openai",
            "o1": "openai", "o3-mini": "openai", "o4-mini": "openai", "codex": "openai",
            "claude-code": "claude", "deepseek-v4-pro": "deepseek", "kimi-k2": "kimi",
            "kimi-code": "kimi-app", "qwen3": "qwen", "grok-4": "grok",
            "antigravity": "antigravity", "pi-agent": "pi", "opencode": "opencode",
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

    def test_display_subset_and_offline_policy(self):
        doc = self.report()
        self.assertIn('id="webgl-stage"', doc)
        self.assertIn('Content-Security-Policy', doc)
        self.assertIn("default-src 'none'", doc)
        self.assertEqual(doc.count("data:font/woff2;base64,"), 1)
        font = (rw.ASSETS / "fonts/wrapped-display.woff2").read_bytes()
        self.assertTrue(font.startswith(b"wOF2"))
        self.assertLess(len(font), 450 * 1024)
        self.assertIn("SIL OPEN FONT LICENSE", doc)
        self.assertNotRegex(doc, r'(?:src|href)="(?:https?:)?//|@import\s|url\(["\']?https?:')
        self.assertIn('向上 / 向左滑动切换', doc)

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
        for key in ("cover", "numbers", "apps", "clock", "heatmap", "month-12", "mixtape", "finale"):
            self.assertIn('class="counter"', cards[key], key)

    def test_export_uses_rendered_ids_and_local_language_suffix(self):
        ids = ["cover", "month-echo", "month-02", "month-07", "starship", "finale"]
        self.assertEqual(ec.select_cards("months", ids), ["month-02", "month-07"])
        self.assertEqual(ec.select_cards("core", ids), ["cover", "month-echo", "month-02", "starship", "finale"])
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


if __name__ == "__main__":
    unittest.main()

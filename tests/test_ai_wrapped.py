#!/usr/bin/env python3
"""Automated unit & end-to-end tests for ai-wrapped skill."""

from __future__ import annotations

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
        self.assertIn("年度硬核深聊索引", html_doc)
        self.assertEqual(html_doc.count('class="tower"'), 12)
        self.assertEqual(html_doc.count('class="disc"'), 4)
        self.assertEqual(html_doc.count('class="trait rise"'), 4)
        self.assertEqual(html_doc.count("data:image/jpeg;base64,"), 4)
        self.assertTrue("requestAnimationFrame" in html_doc and "IntersectionObserver" in html_doc)
        self.assertFalse("setInterval(" in html_doc or "https://fonts." in html_doc)
        self.assertFalse(re.search(r'<(?:script|img|link)\b[^>]+(?:src|href)="https?://', html_doc))
        index = ec.CardIndex()
        index.feed(html_doc)
        self.assertEqual(len(index.ids), 24)
        self.assertEqual(index.ids[9:21], ec.ALL_MONTH_CARDS)
        self.assertEqual(index.ids[-3:], ["mixtape", "persona", "finale"])
        self.assertIn("story-mode", html_doc)
        self.assertIn("OFFLINE", html_doc)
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
        self.assertIn("还有 <em>3</em> 条消息", rw.clock_card(metrics, rw.build_default_editorial(metrics)))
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
        self.assertEqual(rw.render_html(data, ed).count("本月未检测到本地记录 · 可导入网页端补全"), 12)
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
        self.assertIn("Math.pow(1-p, 5)", scripts)
        self.assertIn("Math.pow(1-t,3)", scripts)
        self.assertIn("content-visibility: auto", styles)
        self.assertIn("translate3d", scripts)
        for frame in ("draw", "record", "frame"):
            body = re.search(rf"\b{frame}\(\w+\) \{{(.*?)\n +\}}\n", scripts, re.S)
            self.assertIsNotNone(body, frame)
            self.assertNotRegex(body.group(), r"\.textContent\s*=|\.offset\w+|\.getBoundingClientRect\(")
        art = rw.embedded_art()
        self.assertNotIn(":root", art)
        self.assertEqual(art.count("data:image/jpeg;base64,"), 4)
        self.assertEqual(art.count("data:image/webp;base64,"), 3)

    def test_v4_netease_palette_and_cinema_loops(self):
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
        self.assertEqual(doc_with.count('<video class="cinema-bg"'), 5)  # intro + cover + apps + clock + finale
        self.assertEqual(doc_with.count('aria-hidden="true"></video>'), 5)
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


if __name__ == "__main__":
    unittest.main()

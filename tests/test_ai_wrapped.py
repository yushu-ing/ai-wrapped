#!/usr/bin/env python3
"""Automated unit & end-to-end tests for ai-wrapped skill."""

from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys
import tempfile
import unittest
import zipfile

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent.parent / "skills/ai-wrapped/scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import collect_chats as cc  # noqa: E402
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
    def test_12_month_pipeline_and_spotify_render(self) -> None:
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
        self.assertIn("torn-edge", html_doc)
        self.assertIn("story-mode", html_doc)
        self.assertIn("OFFLINE", html_doc)
        self.assertIn("## 12 个月逐月年终总结", md_doc)


if __name__ == "__main__":
    unittest.main()

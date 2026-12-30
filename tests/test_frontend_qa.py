#!/usr/bin/env python3
"""Phase 2 frontend QA regression tests (render_wrapped, export_cards, catalog, CSS/JS)."""

import ast
import contextlib
import io
import json
import os
import pathlib
import re
import struct
import sys
import tempfile
import unittest
import zlib
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "ai-wrapped" / "scripts"
ASSETS = ROOT / "skills" / "ai-wrapped" / "assets"
sys.path.insert(0, str(SCRIPTS))

import collect_chats as cc  # noqa: E402
import export_cards as ec  # noqa: E402
import render_wrapped as rw  # noqa: E402


def _make_valid_png(size=(1080, 1440)) -> bytes:
    w, h = size
    def chunk(name: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))
    row_a = b"\x00" + (b"\x10\x20\x30" * w)
    row_b = b"\x00" + (b"\x40\x50\x60" * w)
    raw = row_a + (row_b * (h - 1))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, level=1))
        + chunk(b"IEND", b"")
    )


class TestFrontendQARegressions(unittest.TestCase):
    def test_no_fstring_backslash_py39_compat(self):
        """Python 3.9-3.11 forbids backslashes inside f-string expression braces."""
        for script_path in (SCRIPTS / "render_wrapped.py", SCRIPTS / "export_cards.py"):
            source = script_path.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(script_path))
            # Python <3.12 enforces no backslashes inside f-strings natively in ast.parse()
            # (and CPython 3.9 ast.get_source_segment has a UTF-8 col_offset bug inside f-strings).
            if sys.version_info >= (3, 12):
                for node in ast.walk(tree):
                    if isinstance(node, ast.FormattedValue):
                        seg = ast.get_source_segment(source, node.value) or ""
                        self.assertNotIn(
                            "\\",
                            seg,
                            f"Backslash inside f-string expression in {script_path.name}:{node.lineno}: {seg}",
                        )

    def test_catalog_slot_geometry_and_boundaries(self):
        cards = json.loads((ASSETS / "cards" / "catalog.json").read_text(encoding="utf-8"))
        by_id = {c["id"]: c for c in cards}

        def get_slot(cid: str, key: str):
            return next(s for s in by_id[cid]["slots"] if s.get("key") == key)

        # 04-midnight-terminal: words_label & words_unit within <= 516
        wl04 = get_slot("04-midnight-terminal", "words_label")
        wu04 = get_slot("04-midnight-terminal", "words_unit")
        self.assertLessEqual(wl04["x"] + wl04["maxW"], 516.0)
        self.assertLessEqual(wu04["x"] + wu04["maxW"], 516.0)
        self.assertEqual(wl04["x"], wu04["x"])

        # 06/07/08/10/11/13: phrase vs word >= 14px separation
        for cid in (
            "06-ramageddon", "07-worldcup-2026", "08-shockwave-chair",
            "10-blue-whale-girl", "11-miami-sunset", "13-return-to-moon",
        ):
            ph = get_slot(cid, "phrase")
            wd = get_slot(cid, "word")
            self.assertLessEqual(ph["x"] + ph["maxW"], wd["x"] - 14.0, f"{cid} phrase/word too close")

        # 01-03/07/08/09/10/11: bottom-left user_year_pair vs right-aligned credit_title >= 12px gap
        for cid in (
            "01-gpt-openai", "02-claude-anthropic", "03-gemini-google",
            "07-worldcup-2026", "08-shockwave-chair",
            "09-naiwa-wanderer", "10-blue-whale-girl", "11-miami-sunset",
        ):
            uyp = get_slot(cid, "user_year_pair")
            ct = get_slot(cid, "credit_title")
            self.assertLessEqual(
                uyp["x"] + uyp["maxW"],
                ct["x"] - ct["maxW"] - 12.0,
                f"{cid} user_year_pair collides with credit_title",
            )

        # 09-naiwa-wanderer gap converged to 8
        self.assertEqual(get_slot("09-naiwa-wanderer", "user_year_pair")["gap"], 8.0)

        # 13-return-to-moon: words does not overlap word_label (y=455)
        w13 = get_slot("13-return-to-moon", "words")
        wl13 = get_slot("13-return-to-moon", "word_label")
        self.assertLessEqual(w13["y"] + w13["a"]["fs"] * 1.02, wl13["y"] - 18.0)

        # All 16 cards: no slot exceeds [12, 524] horizontally
        for c in cards:
            for s in c["slots"]:
                if s["kind"] == "qr":
                    left, right = s["x"], s["x"] + s["size"]
                else:
                    al = s.get("align", "left")
                    x, mw = s["x"], s["maxW"]
                    if al == "right":
                        left, right = x - mw, x
                    elif al == "center":
                        left, right = x - mw / 2, x + mw / 2
                    else:
                        left, right = x, x + mw
                self.assertGreaterEqual(left, 12.0, f"{c['id']} {s.get('key')} left OOB")
                self.assertLessEqual(right, 524.0, f"{c['id']} {s.get('key')} right OOB")

    def test_mixtape_untitled_empty_top10_and_no_double_escape(self):
        metrics = {
            "target_year_int": 2026,
            "longest_session": {
                "title": "   ",
                "app": "Codex",
                "turns": 7,
                "messages": 14,
                "date": "2026-08-12",
                "duration_min": 30,
                "daily_turns": [],
            },
            "mixtape_top10": [],
        }
        out = rw.mixtape_card(metrics)
        self.assertIn('data-en="Untitled chat">未命名对话</span>', out)
        self.assertNotIn("&lt;span", out)

        # URL-only title should emit bilingual privacy fallback via excerpt_html
        metrics_priv = {
            "target_year_int": 2026,
            "longest_session": {
                "title": "https://secret.internal.example/token=abc",
                "app": "Codex",
                "turns": 5,
                "messages": 10,
                "date": "2026-08-12",
                "duration_min": 15,
                "daily_turns": [],
            },
            "mixtape_top10": [],
        }
        out_priv = rw.mixtape_card(metrics_priv)
        self.assertIn("Private content omitted", out_priv)
        self.assertNotIn("&lt;span", out_priv)

    def test_orchestration_away_work_counter_alignment(self):
        metrics = {
            "totals": {"phone_prompts": 0},
            "orchestration": {
                "peak_concurrent": {"count": 6, "date": "2026-11-04", "time": "14:20", "spans": []},
                "away_work": {"away_hours": 5.5, "agent_hours": 14.2, "date": "2026-11-04", "start_time": "10:00", "end_time": "15:30", "max_lanes": 4},
                "handoffs_total": 48,
                "handoffs": [{"from": "Claude Code", "to": "Codex", "to_family": "openai", "tasks": 26}],
                "super_workday": {"date": "2026-11-04", "agent_hours": 39.6, "laps": 1.7, "thread_count": 11},
            },
        }
        out = rw.orchestration_card(metrics)
        self.assertIn('data-final="14.2h"', out)
        stats_m = re.search(r'<div class="orch-stats rise">(.*?)</div>\s*$', out, re.S)
        self.assertIsNotNone(stats_m)
        self.assertEqual(stats_m.group(1).count('class="counter"'), 3)
        css = (ASSETS / "report.css").read_text(encoding="utf-8")
        self.assertIn(".orch-stats b { display: block; font: 400 3.05em/1.15 var(--tall);", css)

    def test_families_card_legend_and_bars_consistent_beyond_8(self):
        fams_10 = ["openai", "claude", "gemini", "deepseek", "kimi", "qwen", "minimax", "mistral", "cohere", "other"]
        shares = {f: 0.10 for f in fams_10}
        metrics = {
            "family_timeline": {
                "unit": "month",
                "switches": 1,
                "leaders": ["openai", "claude"],
                "families_present": fams_10,
                "periods": [
                    {"start": "2026-07-01", "total": 100, "leader": "openai", "shares": shares},
                    {"start": "2026-08-01", "total": 100, "leader": "claude", "shares": shares},
                ],
            },
            "model_reign": {"ranking": []},
        }
        out = rw.families_card(metrics)
        legend_fams = re.findall(r'class="fam-key" data-family="([^"]+)"', out)
        seg_fams = set(re.findall(r'class="fam-seg[^"]*"[^>]*data-family="([^"]+)"', out))
        self.assertEqual(len(legend_fams), 8)
        self.assertEqual(legend_fams[-1], "other")
        self.assertTrue(seg_fams.issubset(set(legend_fams)), f"Unlisted families in bars: {seg_fams - set(legend_fams)}")
        # Folded other share should be 30% (mistral + cohere + other)
        self.assertIn('data-family="other" data-family-zh="其他" data-family-en="Other" data-pct="30"', out)

    def test_before_active_midyear_and_trailing_copy(self):
        # Active only in August -> empty months 1..7 and 9..12 (non-contiguous!)
        session = cc.SessionRec("codex", "Codex", "s1", title="August note", messages=[
            cc.MessageRec(1786795200.0, "user", "你好", model="gpt-6.2-astra"),  # 2026-08-15
        ])
        metrics = cc.aggregate_year([session], "2026", cc.dt.timezone.utc, [], user_name="Demo")
        ed = rw.build_default_editorial(metrics)
        quiet = [m["month"] for m in metrics["months"] if not m["active"]]
        card = rw.before_active_card(metrics, ed, quiet, 8)
        self.assertIn("1–7、9–12 月暂无本地记录", card)
        self.assertIn("Jan–Jul, Sep–Dec", card)
        self.assertIn("在你暂离的月份，世界仍在加速", card)
        self.assertNotIn("1–12 月暂无本地记录", card)
        self.assertNotIn("在你开聊前，世界已加速", card)

        # Leading-only empty months 1..6 -> keeps original "Before your first chat"
        card_lead = rw.before_active_card(metrics, ed, [1, 2, 3, 4, 5, 6], 7)
        self.assertIn("在你开聊前，世界已加速", card_lead)
        self.assertIn("1–6 月暂无本地记录", card_lead)

    def test_control_chars_stripped_in_html_and_markdown(self):
        dirty = "Demo\x00\x07\x1b[31mRED\x1b[0m\x7fUser"
        session = cc.SessionRec("codex", "Codex", "s1", title="Title\x00\x1b[32mGreen\x1b[0m", messages=[
            cc.MessageRec(1786795200.0, "user", "测试\x07控制\x00字符", model="gpt-6.2-astra"),
        ])
        metrics = cc.aggregate_year([session], "2026", cc.dt.timezone.utc, [], user_name=dirty)
        ed = rw.build_default_editorial(metrics)
        html_doc = rw.render_html(metrics, ed, include_video=False, card_choice="01-gpt-openai")
        md_doc = rw.render_markdown(metrics, ed)
        for doc in (html_doc, md_doc):
            self.assertNotIn("\x00", doc)
            self.assertNotIn("\x07", doc)
            self.assertNotIn("\x1b", doc)
            self.assertNotIn("\x7f", doc)
            self.assertIn("DemoREDUser", doc)

    def test_credits_version_and_notices(self):
        session = cc.SessionRec("codex", "Codex", "s1", title="Test", messages=[
            cc.MessageRec(1786795200.0, "user", "你好", model="gpt-6.2-astra"),
        ])
        metrics = cc.aggregate_year([session], "2026", cc.dt.timezone.utc, [], user_name="Demo")
        ed = rw.build_default_editorial(metrics)

        doc_starship = rw.render_html(metrics, ed, include_video=False, card_choice="12-starship-f16")
        self.assertIn("12-starship-f16.webp", doc_starship)
        self.assertIn("Space Exploration Technologies Corp.", doc_starship)
        self.assertIn("Six Caps", doc_starship)
        self.assertIn("Big Shoulders Display", doc_starship)
        self.assertIn("Ma Shan Zheng", doc_starship)

        doc_whale = rw.render_html(metrics, ed, include_video=False, card_choice="10-blue-whale-girl")
        self.assertIn("10-blue-whale-girl.webp", doc_whale)
        self.assertNotIn("four-frame running sprite", doc_whale)

        with tempfile.TemporaryDirectory() as folder:
            m_path = pathlib.Path(folder) / "metrics.json"
            m_path.write_text(json.dumps(metrics), encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = rw.main(["--metrics", str(m_path), "--out", folder, "--no-video"])
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(buf.getvalue())["version"], "8.7.0")

        help_buf = io.StringIO()
        with self.assertRaises(SystemExit), contextlib.redirect_stdout(help_buf):
            rw.main(["--help"])
        help_txt = help_buf.getvalue()
        self.assertIn("8.7.0", help_txt)
        self.assertNotIn("August push", help_txt)
        self.assertNotIn("mini-game slide", help_txt)

    def test_big_three_cards_and_primary_family_weighting(self):
        cards = json.loads((ASSETS / "cards" / "catalog.json").read_text(encoding="utf-8"))
        self.assertEqual(len(cards), 16)
        self.assertAlmostEqual(sum(float(c["prob"]) for c in cards), 100.0, places=5)
        self.assertEqual([c["id"] for c in cards[:3]], [
            "01-gpt-openai", "02-claude-anthropic", "03-gemini-google",
        ])
        for c in cards[:3]:
            self.assertTrue((ASSETS / c["plate"]).is_file(), f"Missing plate {c['plate']}")

        # Alias lookup via --card gpt / claude / gemini
        m_base = {"target_year_int": 2026}
        self.assertEqual(rw.draw_collector_card(m_base, "gpt")["id"], "01-gpt-openai")
        self.assertEqual(rw.draw_collector_card(m_base, "claude")["id"], "02-claude-anthropic")
        self.assertEqual(rw.draw_collector_card(m_base, "gemini")["id"], "03-gemini-google")

        # Weighted odds: primary Big-Three family gets 19%, other two get 2% each, total stays 100%
        for model, expected_fam, expected_id in (
            ("gpt-6.3-astra", "openai", "01-gpt-openai"),
            ("claude-opus-4-6", "claude", "02-claude-anthropic"),
            ("gemini-4-neon", "gemini", "03-gemini-google"),
        ):
            metrics = {"target_year_int": 2026, "top_models": [{"model": model, "count": 500}]}
            self.assertEqual(rw._primary_big_three_family(metrics), expected_fam)
            weights = rw._effective_card_weights(cards, expected_fam)
            self.assertAlmostEqual(sum(weights), 100.0, places=5)
            by_id = {c["id"]: w for c, w in zip(cards, weights)}
            self.assertAlmostEqual(by_id[expected_id], 19.0, places=5)
            for other_id in ("01-gpt-openai", "02-claude-anthropic", "03-gemini-google"):
                if other_id != expected_id:
                    self.assertAlmostEqual(by_id[other_id], 2.0, places=5)
            # Non-Big-Three cards retain exact catalog odds (e.g., UR 0.5%)
            self.assertAlmostEqual(by_id["15-blg-s16-worlds"], 0.5, places=5)

            draws = [rw.draw_collector_card(metrics, "auto", seed=f"big3-{expected_fam}-{i}")["id"] for i in range(400)]
            self.assertGreater(draws.count(expected_id), 45)
            for other_id in ("01-gpt-openai", "02-claude-anthropic", "03-gemini-google"):
                if other_id != expected_id:
                    self.assertGreater(draws.count(expected_id), draws.count(other_id) * 3)

        # Non-Big-Three primary (e.g. DeepSeek) preserves exact base 8 / 8 / 7 odds
        m_ds = {"target_year_int": 2026, "top_models": [{"model": "deepseek-v4", "count": 500}]}
        self.assertEqual(rw._primary_big_three_family(m_ds), "")
        w_ds = rw._effective_card_weights(cards, "")
        self.assertEqual(w_ds[:3], [8.0, 8.0, 7.0])

    def test_export_cards_macos_retry_stderr_json_and_linux_browsers(self):
        valid_png = _make_valid_png((1080, 1440))
        with tempfile.TemporaryDirectory() as folder:
            html_path = pathlib.Path(folder) / "index.html"
            html_path.write_text('<section id="opening" class="slide"></section><section id="share-card" class="slide"></section>', encoding="utf-8")
            out_png = pathlib.Path(folder) / "01-share-card.png"

            # 1. macOS retry succeeds on 2nd attempt with --disable-gpu
            seen_cmds = []
            def fake_run(cmd, **kwargs):
                seen_cmds.append(cmd)
                if len(seen_cmds) == 1:
                    return mock.Mock(returncode=2, stderr=b"CVDisplayLinkCreateWithCGDisplay failed (-6670)\n")
                for arg in cmd:
                    if arg.startswith("--screenshot="):
                        pathlib.Path(arg.split("=", 1)[1]).write_bytes(valid_png)
                return mock.Mock(returncode=0, stderr=b"")

            with mock.patch.object(ec.platform, "system", return_value="Darwin"), \
                    mock.patch.object(ec.subprocess, "run", side_effect=fake_run):
                ok = ec.export_card("chrome", html_path, "share-card", out_png, (1080, 1440))
            self.assertTrue(ok)
            self.assertEqual(len(seen_cmds), 2)
            self.assertIn("--disable-gpu", seen_cmds[1])
            self.assertTrue(out_png.is_file())

            # 2. All attempts failing records stderr tail into errors list
            errs = []
            with mock.patch.object(ec.platform, "system", return_value="Darwin"), \
                    mock.patch.object(ec.subprocess, "run", return_value=mock.Mock(returncode=2, stderr=b"fatal gpu crash\n")):
                ok2 = ec.export_card("chrome", html_path, "share-card", pathlib.Path(folder) / "fail.png", (1080, 1440), errors=errs)
            self.assertFalse(ok2)
            self.assertTrue(errs and "fatal gpu crash" in errs[0])

            # 3. Unknown --cards outputs structured JSON with failed list AND exits with SystemExit(2)
            out_buf, err_buf = io.StringIO(), io.StringIO()
            with mock.patch.object(ec, "find_browser", return_value="chrome"), \
                    contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
                with self.assertRaises(SystemExit) as cm:
                    ec.main(["--html", str(html_path), "--cards", "opening,does-not-exist"])
            self.assertEqual(cm.exception.code, 2)
            payload = json.loads(out_buf.getvalue())
            self.assertEqual(payload["status"], "error")
            self.assertEqual(payload["failed"], ["does-not-exist"])
            self.assertEqual(payload["available"], ["opening", "share-card"])

        # 4. Linux find_browsers includes snap/opt/edge-stable paths
        with mock.patch.object(ec.platform, "system", return_value="Linux"), \
                mock.patch.object(ec.shutil, "which", return_value=None), \
                mock.patch.object(ec.os.path, "isfile", side_effect=lambda p: p in ("/snap/bin/chromium", "/opt/google/chrome/chrome")), \
                mock.patch.object(ec.os, "access", return_value=True), \
                mock.patch.object(ec.os.path, "realpath", side_effect=lambda p: p):
            found = ec.find_browsers()
        self.assertIn("/opt/google/chrome/chrome", found)
        self.assertIn("/snap/bin/chromium", found)

        # 5. --theme is suppressed from --help while still accepted
        help_buf = io.StringIO()
        with self.assertRaises(SystemExit), contextlib.redirect_stdout(help_buf):
            ec.main(["--help"])
        self.assertNotIn("--theme", help_buf.getvalue())

    def test_css_and_js_regression_tokens(self):
        css = (ASSETS / "report.css").read_text(encoding="utf-8")
        js = (ASSETS / "report.js").read_text(encoding="utf-8")
        self.assertIn(".scroll-mode :is(.share-card,.slide:nth-child(odd):has(+ .share-card))", css)
        self.assertIn(".export .pulse-tip { display: none !important }", css)
        self.assertIn("#swat-modal .swat-head > div { min-width: 0; flex: 1 }", css)
        self.assertIn("calc(var(--fs, 18) * var(--fit, 1) / 540 * 100cqw)", css)
        self.assertIn("calc(var(--gap, 0) * var(--fit, 1) / 540 * 100cqw)", css)
        self.assertIn("(ev.clientX - r.left) * (st.W / (r.width || st.W))", js)
        self.assertIn("refreshHeatmapUI", js)
        self.assertIn("refreshCrewUI", js)
        self.assertIn("pendingJump", js)
        self.assertIn("truncateCanvasText", js)
        self.assertIn("(isEn ? '-en' : '')", js)


if __name__ == "__main__":
    unittest.main()

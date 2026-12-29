#!/usr/bin/env python3
"""Regression test suite for Phase 2 collector QA fixes (P0 / P1 / P2 / P3)."""

from __future__ import annotations

import ast
import contextlib
import datetime as dt
import io
import json
import os
import pathlib
import py_compile
import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "skills/ai-wrapped/scripts"
COLLECTOR_PATH = SCRIPTS_DIR / "collect_chats.py"
sys.path.insert(0, str(SCRIPTS_DIR))

import collect_chats as cc  # noqa: E402


class TestCollectorP0CompatAndSecurity(unittest.TestCase):
    def test_py39_ast_zero_fstring_backslashes_version_and_dqs0_sql(self) -> None:
        self.assertEqual(cc.SCRIPT_VERSION, "8.7.0")
        src = COLLECTOR_PATH.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(COLLECTOR_PATH))

        for node in ast.walk(tree):
            if isinstance(node, ast.JoinedStr):
                for val in node.values:
                    if isinstance(val, ast.FormattedValue):
                        # Python <3.12 ast.parse already forbids backslashes in f-string exprs;
                        # Python 3.12+ (PEP 701) allows them, so inspect exact FormattedValue source segment.
                        if sys.version_info >= (3, 12):
                            seg = ast.get_source_segment(src, val) or ""
                            self.assertNotIn(
                                "\\",
                                seg,
                                f"Python 3.9-3.11 SyntaxError: backslash in f-string expr at line {val.lineno}: {seg}",
                            )
            self.assertNotIn(
                type(node).__name__,
                ("Match", "TryStar", "TypeAlias"),
                f"Python 3.10+ syntax node {type(node).__name__} found at line {getattr(node, 'lineno', 0)}",
            )

        # Ensure SQLite DQS=0 compliance: single quotes for 'app_owned', no double-quoted SQL string literals
        self.assertIn("sub.origin = 'app_owned'", src)
        self.assertNotIn('sub.origin = "app_owned"', src)
        self.assertNotIn(r'sub.origin = \"app_owned\"', src)
        py_compile.compile(str(COLLECTOR_PATH), doraise=True)

    def test_t3_schema_drift_and_subtable_isolation_preserves_titles_with_warning(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            db = root / ".t3" / "userdata" / "statev2.sqlite"
            db.parent.mkdir(parents=True)

            # Case 1: runs table lacks 'provider' column (previously crashed subagents & zeroed entire T3 context)
            conn = sqlite3.connect(str(db))
            conn.execute("CREATE TABLE orchestration_v2_projection_threads (thread_id TEXT, title TEXT, payload_json TEXT)")
            conn.execute("CREATE TABLE orchestration_v2_projection_provider_threads (provider_thread_id TEXT, thread_id TEXT, payload_json TEXT)")
            conn.execute("CREATE TABLE orchestration_v2_projection_runs (run_id TEXT, payload_json TEXT)")
            conn.execute("CREATE TABLE orchestration_v2_projection_subagents (subagent_id TEXT, thread_id TEXT, run_id TEXT, driver TEXT, origin TEXT, completed_at TEXT, payload_json TEXT)")
            conn.execute("INSERT INTO orchestration_v2_projection_threads VALUES ('th-1','应保留的标题','{}')")
            conn.execute(
                "INSERT INTO orchestration_v2_projection_provider_threads VALUES ('pt-1','th-1',?)",
                (json.dumps({"nativeThreadRef": {"nativeId": "nat-keep-1"}}),),
            )
            conn.execute(
                "INSERT INTO orchestration_v2_projection_runs VALUES ('r1',?)",
                (json.dumps({"modelSelection": {"model": "gemini-4-neon"}}),),
            )
            conn.execute(
                "INSERT INTO orchestration_v2_projection_subagents VALUES ('sub-1','th-1','r1','codex','app_owned','2026-08-01T12:00:00Z',?)",
                (json.dumps({"model": "gpt-6.3-astra"}),),
            )
            conn.commit()
            conn.close()

            with mock.patch.object(pathlib.Path, "home", return_value=root):
                ctx = cc.collect_t3_context()
            self.assertTrue(ctx["available"])
            self.assertEqual(ctx["titles"].get("nat-keep-1"), "应保留的标题")
            self.assertEqual(len(ctx["handoffs"]), 1)
            self.assertEqual(ctx["handoffs"][0]["from_driver"], "")
            self.assertEqual(ctx["handoffs"][0]["from_model"], "gemini-4-neon")
            self.assertEqual(ctx["handoffs"][0]["to_model"], "gpt-6.3-astra")
            self.assertNotIn("warning", ctx)

            # Case 2: Simulate runtime SQL error inside subagents query while threads/messages work ->
            # must preserve titles AND attach explicit warning instead of returning empty!
            real_open = cc.open_sqlite_ro

            class FailingSubagentsCursor:
                def __init__(self, inner: sqlite3.Cursor) -> None:
                    self._inner = inner

                def execute(self, sql: str, *args, **kwargs):
                    if "FROM orchestration_v2_projection_subagents" in sql:
                        raise sqlite3.OperationalError("simulated subagents schema drift")
                    return self._inner.execute(sql, *args, **kwargs)

            class WrappedConn:
                def __init__(self, inner: sqlite3.Connection) -> None:
                    self._inner = inner

                def cursor(self):
                    return FailingSubagentsCursor(self._inner.cursor())

                def close(self) -> None:
                    self._inner.close()

            def patched_open(path, meta=None):
                con = real_open(path, meta)
                return WrappedConn(con) if con else None

            with mock.patch.object(pathlib.Path, "home", return_value=root), \
                    mock.patch.object(cc, "open_sqlite_ro", side_effect=patched_open):
                ctx2 = cc.collect_t3_context()
            self.assertTrue(ctx2["available"])
            self.assertEqual(ctx2["titles"].get("nat-keep-1"), "应保留的标题")
            self.assertIn("warning", ctx2)
            self.assertIn("subagents", ctx2["warning"])

            # End-to-end main() with Codex session + drifted T3 DB: title enriched AND warning surfaced once
            sdir = root / ".codex" / "sessions" / "2026" / "08" / "01"
            sdir.mkdir(parents=True)
            codex_rows = [
                {"type": "session_meta", "payload": {"id": "nat-keep-1", "cwd": str(root / "proj-a")}},
                {"type": "response_item", "timestamp": "2026-08-01T10:00:00Z", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "测试 T3 标题保留"}]}},
                {"type": "response_item", "timestamp": "2026-08-01T10:00:05Z", "payload": {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "收到。"}]}},
            ]
            (sdir / "s.jsonl").write_text("\n".join(json.dumps(r) for r in codex_rows), encoding="utf-8")
            out_dir = root / "out"
            with mock.patch.object(pathlib.Path, "home", return_value=root), \
                    mock.patch.object(cc, "open_sqlite_ro", side_effect=patched_open), \
                    contextlib.redirect_stdout(io.StringIO()):
                rc = cc.main(["--sources", "codex", "--year", "2026", "--tz", "UTC", "--out", str(out_dir)])
            self.assertEqual(rc, 0)
            metrics = json.loads((out_dir / "raw-metrics.json").read_text(encoding="utf-8"))
            self.assertEqual(metrics["longest_session"]["title"], "应保留的标题")
            t3_entries = [s for s in metrics["sources_scanned"] if s.get("source_id") == "t3-code-titles"]
            self.assertEqual(len(t3_entries), 1)
            self.assertTrue(t3_entries[0]["available"])
            self.assertIn("subagents", t3_entries[0].get("warning", ""))
            self.assertTrue(any("subagents" in w for w in metrics.get("warnings", [])))

    def test_p0_secret_redaction_aws_sts_userless_urls_and_pgp_blocks(self) -> None:
        raw = (
            "AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY\n"
            '{"aws_secret_access_key": "AbCdEfGhIjKlMnOpQrStUvWxYz0123456789+/=="}\n'
            "STS token ASIAIOSFODNN7EXAMPLE and AKIAIOSFODNN7EXAMPLE\n"
            "Cache redis://:RedisNoUserPass77@127.0.0.1:6379/0 and rediss://:TlsSecret88@cache.local:6380\n"
            "MQ amqps://svc:AmqpSecret99@broker.internal:5671/prod and sftp://ops:SftpSecret11@files.internal/pub\n"
            "-----BEGIN PGP PRIVATE KEY BLOCK-----\nVersion: GnuPG v2\nlQOYBFabcdef1234567890SecretPayload\n-----END PGP PRIVATE KEY BLOCK-----\n"
            "Truncated:\n-----BEGIN PGP PRIVATE KEY BLOCK-----\nlQOYBFtruncated999Secret"
        )
        leaked_tokens = (
            "wJalrXUtnFEMI",
            "AbCdEfGhIjKlMnOpQrStUvWxYz",
            "ASIAIOSFODNN7EXAMPLE",
            "AKIAIOSFODNN7EXAMPLE",
            "RedisNoUserPass77",
            "TlsSecret88",
            "AmqpSecret99",
            "SftpSecret11",
            "lQOYBFabcdef1234567890SecretPayload",
            "lQOYBFtruncated999Secret",
        )
        for redact_pii in (False, True):
            safe = cc.redact_text(raw, redact_pii=redact_pii)
            for tok in leaked_tokens:
                self.assertNotIn(tok, safe, f"Secret leaked with redact_pii={redact_pii}: {tok}")
            self.assertIn("[REDACTED_PRIVATE_KEY]", safe)
            self.assertIn("[REDACTED_AWS_KEY]", safe)
            self.assertIn("redis://:[REDACTED_SECRET]@", safe)
            self.assertIn("rediss://:[REDACTED_SECRET]@", safe)
            self.assertIn("amqps://svc:[REDACTED_SECRET]@", safe)
            self.assertIn("sftp://ops:[REDACTED_SECRET]@", safe)

        # Verify end-to-end zero leak in raw-metrics.json & prompt-digest.md even with --no-redact-pii
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            root = pathlib.Path(folder)
            imp = root / "secrets.json"
            imp.write_text(json.dumps([
                {"role": "user", "timestamp": "2026-07-01T10:00:00Z", "content": raw},
                {"role": "assistant", "timestamp": "2026-07-01T10:01:00Z", "content": "ok"},
            ]), encoding="utf-8")
            out_dir = root / "out"
            rc = cc.main(["--sources", "none", "--no-redact-pii", "--year", "2026", "--tz", "UTC", "--import", str(imp), "--out", str(out_dir)])
            self.assertEqual(rc, 0)
            metrics_txt = (out_dir / "raw-metrics.json").read_text(encoding="utf-8")
            digest_txt = (out_dir / "prompt-digest.md").read_text(encoding="utf-8")
            for tok in leaked_tokens:
                self.assertNotIn(tok, metrics_txt, f"Leaked into raw-metrics.json: {tok}")
                self.assertNotIn(tok, digest_txt, f"Leaked into prompt-digest.md: {tok}")


class TestCollectorP1PiiT3AndSources(unittest.TestCase):
    def test_p1_phone_numbers_and_named_wechat_ids_with_no_false_positives(self) -> None:
        pii_samples = [
            ("中国带连字符 +86-186-1234-5678", "186-1234-5678", "[PHONE]"),
            ("中国分隔 138-1234-5678 和 138 1234 5678", "138-1234-5678", "[PHONE]"),
            ("美区 +1-415-555-0199 或 +1 (415) 555-0199", "415-555-0199", "[PHONE]"),
            ("英区 +44 7700 900077", "7700 900077", "[PHONE]"),
            ("日区 +81-90-1234-5678", "90-1234-5678", "[PHONE]"),
            ("紧凑 E164 +14155550199", "14155550199", "[PHONE]"),
            ("加我微信号：alice_wechat_88", "alice_wechat_88", "[WECHAT_ID]"),
            ("微信号 bob-wx_2026 联系", "bob-wx_2026", "[WECHAT_ID]"),
            ("WeChat ID: charlie_wx99", "charlie_wx99", "[WECHAT_ID]"),
            ("旧 wxid_demo98765", "wxid_demo98765", "[WECHAT_ID]"),
        ]
        for text, secret, placeholder in pii_samples:
            redacted = cc.redact_text(text, redact_pii=True)
            self.assertNotIn(secret, redacted, f"Failed to redact: {text} -> {redacted}")
            self.assertIn(placeholder, redacted, f"Missing {placeholder} in {redacted}")
            # Idempotency check (second scrub pass must not corrupt or double-tag)
            self.assertEqual(cc.redact_text(redacted, redact_pii=True), redacted)

        # Must NOT false-positive on dates, timestamps, versions, normal numbers, or benign WeChat prose
        benign_cases = [
            "发布日期 2026-08-15 和 2026-12-28T10:30:00+08:00",
            "版本 v3.12.13 升级到 8.7.0",
            "Unix 时间戳 1770000000 和毫秒 1770000000000",
            "差值 +12345 比例 +42.5 表达式 a + 1234567890",
            "科学计数 1e+1234567890 正常数字 987654321",
            "WeChat export 导出教程，我的微信号被封了",
        ]
        for benign in benign_cases:
            self.assertEqual(cc.redact_text(benign, redact_pii=True), benign, f"False positive on: {benign}")

    def test_p1_t3_multi_provider_thread_spend_deterministic_across_hashseeds(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            # Native Codex session for nid2 with $5.50 token spend
            sdir = root / ".codex" / "sessions" / "2026" / "08" / "15"
            sdir.mkdir(parents=True)
            # gpt-6.3-astra: estimate_turn_usd(1_000_000 in, 0 cr, 0 cw, 200_000 out)
            expected_usd = round(cc.estimate_turn_usd("gpt-6.3-astra", 1_000_000, 0, 0, 200_000), 2)
            self.assertGreater(expected_usd, 5.0)
            codex_lines = [
                {"type": "session_meta", "payload": {"id": "nid-two-2222", "cwd": str(root / "repo")}},
                {"type": "turn_context", "timestamp": "2026-08-15T10:00:00Z", "payload": {"model": "gpt-6.3-astra"}},
                {"type": "response_item", "timestamp": "2026-08-15T10:00:01Z", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "优化渲染性能"}]}},
                {"type": "event_msg", "timestamp": "2026-08-15T10:00:05Z", "payload": {"type": "token_count", "info": {"total_token_usage": {"input_tokens": 1_000_000, "cached_input_tokens": 0, "output_tokens": 200_000}}}},
                {"type": "response_item", "timestamp": "2026-08-15T10:00:06Z", "payload": {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "已完成优化。"}]}},
            ]
            (sdir / "s.jsonl").write_text("\n".join(json.dumps(x) for x in codex_lines), encoding="utf-8")

            # T3 SQLite linking ONE thread_id to TWO provider_threads (pt1->nid1, pt2->nid2), turn belongs to pt2
            db = root / ".t3" / "userdata" / "statev2.sqlite"
            db.parent.mkdir(parents=True)
            conn = sqlite3.connect(str(db))
            conn.execute("CREATE TABLE orchestration_v2_projection_threads (thread_id TEXT, title TEXT, default_provider TEXT, payload_json TEXT)")
            conn.execute("CREATE TABLE orchestration_v2_projection_provider_threads (provider_thread_id TEXT, thread_id TEXT, payload_json TEXT)")
            conn.execute("CREATE TABLE orchestration_v2_projection_provider_turns (turn_id TEXT, thread_id TEXT, provider_thread_id TEXT, started_at TEXT, completed_at TEXT, payload_json TEXT)")
            conn.execute("INSERT INTO orchestration_v2_projection_threads VALUES ('th-multi','多通道线程','codex','{}')")
            conn.execute("INSERT INTO orchestration_v2_projection_provider_threads VALUES ('pt-1','th-multi',?)", (json.dumps({"nativeThreadRef": {"nativeId": "nid-one-1111"}}),))
            conn.execute("INSERT INTO orchestration_v2_projection_provider_threads VALUES ('pt-2','th-multi',?)", (json.dumps({"nativeThreadRef": {"nativeId": "nid-two-2222"}}),))
            conn.execute(
                "INSERT INTO orchestration_v2_projection_provider_turns VALUES ('turn-1','th-multi','pt-2','2026-08-15T10:00:00Z','2026-08-15T10:00:06Z',?)",
                (json.dumps({"turnTokenUsage": {"usageStatus": "complete", "models": ["gpt-6.3-astra"], "inputTokens": 1_000_000, "cachedInputTokens": 0, "outputTokens": 200_000}}),),
            )
            conn.commit()
            conn.close()

            totals = []
            for seed in ("0", "1", "7", "42", "123", "999"):
                out_dir = root / f"out-{seed}"
                env = os.environ.copy()
                env["HOME"] = str(root)
                env["USERPROFILE"] = str(root)
                env["APPDATA"] = str(root / "AppData" / "Roaming")
                env["LOCALAPPDATA"] = str(root / "AppData" / "Local")
                env.pop("CODEX_HOME", None)
                env["PYTHONHASHSEED"] = seed
                proc = subprocess.run(
                    [sys.executable, str(COLLECTOR_PATH), "--sources", "codex", "--year", "2026", "--tz", "UTC", "--out", str(out_dir)],
                    env=env,
                    capture_output=True,
                    text=True,
                    check=True,
                )
                self.assertEqual(proc.returncode, 0)
                metrics = json.loads((out_dir / "raw-metrics.json").read_text(encoding="utf-8"))
                totals.append(metrics["spend"]["total_usd"])

            self.assertEqual(totals, [expected_usd] * len(totals), f"Non-deterministic or doubled spend across seeds: {totals}")

    def test_p1_minimax_legacy_table_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            db = root / ".minimax" / "v2" / "sqlite" / "runtime-state.sqlite"
            db.parent.mkdir(parents=True)
            conn = sqlite3.connect(str(db))
            conn.execute("CREATE TABLE local_runtime_sessions (session_id TEXT, title TEXT, cwd TEXT, created_at TEXT)")
            conn.execute("CREATE TABLE local_runtime_messages (id INTEGER, session_id TEXT, role TEXT, content TEXT, created_at TEXT, model TEXT)")
            conn.execute("INSERT INTO local_runtime_sessions VALUES ('legacy-1','MiniMax 旧表会话','/Users/x/Projects/mm-legacy','2026-06-10T09:00:00Z')")
            conn.execute("INSERT INTO local_runtime_messages VALUES (1,'legacy-1','user','帮我排查 SQLite 查询慢的问题','2026-06-10T09:00:01Z','MiniMax-M2.5')")
            conn.execute("INSERT INTO local_runtime_messages VALUES (2,'legacy-1','assistant','建议在 session_id 上建立索引。','2026-06-10T09:00:08Z','MiniMax-M2.5')")
            conn.commit()
            conn.close()

            with mock.patch.object(pathlib.Path, "home", return_value=root):
                sessions, meta = cc.collect_minimax_code(2026)
            self.assertTrue(meta["available"])
            self.assertEqual(len(sessions), 1)
            self.assertEqual(sessions[0].title, "MiniMax 旧表会话")
            self.assertEqual(sessions[0].project, "mm-legacy")
            self.assertEqual(len(sessions[0].messages), 2)
            self.assertEqual(sessions[0].messages[0].text, "帮我排查 SQLite 查询慢的问题")
            self.assertEqual(sessions[0].messages[1].model, "MiniMax-M2.5")

    def test_p1_scan_downloads_case_insensitive_uppercase_exports(self) -> None:
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            root = pathlib.Path(folder)
            dl = root / "Downloads"
            dl.mkdir(parents=True)

            # 1. ChatGPT_Export_2026.zip
            with zipfile.ZipFile(dl / "ChatGPT_Export_2026.zip", "w") as zf:
                zf.writestr("conversations.json", json.dumps([{
                    "id": "cg-up-1",
                    "title": "Upper ChatGPT",
                    "create_time": 1785000000,
                    "mapping": {
                        "n1": {"message": {"author": {"role": "user"}, "create_time": 1785000001, "content": {"parts": ["ChatGPT 大写包提问"]}}},
                    },
                }]))
            # 2. Claude_Data_Export.zip
            with zipfile.ZipFile(dl / "Claude_Data_Export.zip", "w") as zf:
                zf.writestr("conversations.json", json.dumps([{
                    "uuid": "cl-up-1",
                    "name": "Upper Claude",
                    "created_at": "2026-07-10T10:00:00Z",
                    "chat_messages": [{"sender": "human", "text": "Claude 大写包提问", "created_at": "2026-07-10T10:00:05Z"}],
                }]))
            # 3. Muse_Export_2026.zip
            with zipfile.ZipFile(dl / "Muse_Export_2026.zip", "w") as zf:
                zf.writestr("conversations/c1.json", json.dumps({
                    "thread_id": "muse-up-1",
                    "messages": [{"sender_name": "XiaoYu", "timestamp_ms": 1785100000000, "content": "Muse 大写包提问"}],
                }))
            # 4. Meta_AI_Export_2026.zip
            with zipfile.ZipFile(dl / "Meta_AI_Export_2026.zip", "w") as zf:
                zf.writestr("conversations/c2.json", json.dumps({
                    "thread_id": "meta-up-2",
                    "messages": [{"sender_name": "XiaoYu", "timestamp_ms": 1785200000000, "content": "Meta AI 大写包提问"}],
                }))

            out_dir = root / "out"
            with mock.patch.object(pathlib.Path, "home", return_value=root):
                rc = cc.main(["--sources", "none", "--scan-downloads", "--year", "2026", "--tz", "UTC", "--out", str(out_dir)])
            self.assertEqual(rc, 0)
            metrics = json.loads((out_dir / "raw-metrics.json").read_text(encoding="utf-8"))
            self.assertEqual(metrics["totals"]["sessions"], 4)
            self.assertEqual(metrics["totals"]["user_messages"], 4)
            app_ids = {a["id"] for a in metrics["top_apps"]}
            self.assertEqual(app_ids, {"chatgpt", "claude-web", "meta-muse"})

    def test_p1_chinese_platform_source_ids_no_collision(self) -> None:
        # Verify stable slug table + hashed fallback for unknown non-ASCII labels
        expected_slugs = {
            "豆包": "doubao",
            "通义千问": "qwen-web",
            "元宝": "yuanbao",
            "文心一言": "ernie",
            "讯飞星火": "spark",
            "智谱清言": "chatglm",
            "秘塔": "metaso",
            "Kimi": "kimi-web",
        }
        for label, slug in expected_slugs.items():
            self.assertEqual(cc._import_source_id(label), slug)

        unk_a = cc._import_source_id("未知助手甲_2026")
        unk_b = cc._import_source_id("未知助手乙_2026")
        self.assertRegex(unk_a, r"^imported-[0-9a-f]{8}$")
        self.assertRegex(unk_b, r"^imported-[0-9a-f]{8}$")
        self.assertNotEqual(unk_a, unk_b)

        # End-to-end: simultaneous import of doubao + qwen + two unknown Chinese CSVs on the SAME day without session_id
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            root = pathlib.Path(folder)
            files = {
                "doubao-2026.csv": "timestamp,role,content\n2026-08-15T10:00:00Z,user,豆包提问\n2026-08-15T10:01:00Z,assistant,豆包回答\n",
                "qwen-2026.csv": "timestamp,role,content\n2026-08-15T11:00:00Z,user,通义提问\n2026-08-15T11:01:00Z,assistant,通义回答\n",
                "未知平台甲.csv": "timestamp,role,content\n2026-08-15T12:00:00Z,user,甲提问\n2026-08-15T12:01:00Z,assistant,甲回答\n",
                "未知平台乙.csv": "timestamp,role,content\n2026-08-15T13:00:00Z,user,乙提问\n2026-08-15T13:01:00Z,assistant,乙回答\n",
            }
            args = ["--sources", "none", "--year", "2026", "--tz", "UTC"]
            for fname, body in files.items():
                fp = root / fname
                fp.write_text(body, encoding="utf-8")
                args.extend(["--import", str(fp)])
            out_dir = root / "out"
            args.extend(["--out", str(out_dir)])
            self.assertEqual(cc.main(args), 0)
            metrics = json.loads((out_dir / "raw-metrics.json").read_text(encoding="utf-8"))
            self.assertEqual(metrics["totals"]["sessions"], 4)
            self.assertEqual(metrics["totals"]["total_messages"], 8)
            app_ids = {a["id"] for a in metrics["top_apps"]}
            self.assertIn("doubao", app_ids)
            self.assertIn("qwen-web", app_ids)
            self.assertEqual(len(app_ids), 4)

    def test_p1_meta_muse_unpacked_dir_bare_json_txt_multiline_and_dot_slash_manifest(self) -> None:
        # Include "我" (UTF-8 E6 88 91 -> contains C1 bytes 0x88/0x91 in Latin-1 mojibake!)
        mojibake_title = "我的咖啡馆聊天".encode("utf-8").decode("latin1")
        mojibake_prompt = "我和 Muse 聊咖啡烘焙".encode("utf-8").decode("latin1")
        muse_json_obj = {
            "thread_id": "muse-unpacked-1",
            "title": mojibake_title,
            "messages": [
                {"sender_name": "XiaoYu", "timestamp_ms": 1785700000000, "content": mojibake_prompt},
                {"sender_name": "Muse AI", "timestamp_ms": 1785700005000, "content": "浅烘适合手冲。"},
            ],
        }
        muse_txt_body = (
            "Conversation with Muse AI\n\n"
            "2026-08-18 10:00 User: 第一行提问\n"
            "第二行补充上下文\n"
            "2026-08-18 10:01 Muse AI: 第一行回答\n"
            "第二行展开说明\n"
        )
        manifest_obj = {
            "product": "Meta Muse",
            "contents": {
                "conversations": [
                    {"file_path": "./conversations/coffee_chat.json", "format": "json"},
                    {"file_path": "./Conversation with Muse AI_01.txt", "format": "txt"},
                ]
            },
        }
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            unpacked = root / "safari_extracted_folder"
            (unpacked / "conversations").mkdir(parents=True)
            (unpacked / "workspace").mkdir(parents=True)
            (unpacked / "manifest.json").write_text(json.dumps(manifest_obj), encoding="utf-8")
            (unpacked / "conversations" / "coffee_chat.json").write_text(json.dumps(muse_json_obj), encoding="utf-8")
            (unpacked / "Conversation with Muse AI_01.txt").write_text(muse_txt_body, encoding="utf-8")
            # Workspace file must be ignored in Meta Muse export directory
            (unpacked / "workspace" / "ignored.json").write_text(json.dumps([
                {"role": "user", "timestamp": "2026-08-18T12:00:00Z", "content": "should be skipped"}
            ]), encoding="utf-8")

            # 1. Unpacked directory import
            dir_sess = cc.collect_imported_path(unpacked)
            self.assertEqual(len(dir_sess), 2)
            by_type = {s.title or "txt": s for s in dir_sess}
            self.assertIn("我的咖啡馆聊天", by_type)
            self.assertEqual(by_type["我的咖啡馆聊天"].messages[0].text, "我和 Muse 聊咖啡烘焙")
            txt_sess = by_type["txt"]
            self.assertEqual(txt_sess.source_id, "meta-muse")
            self.assertEqual(len(txt_sess.messages), 2)
            self.assertIn("第二行补充上下文", txt_sess.messages[0].text)
            self.assertIn("第二行展开说明", txt_sess.messages[1].text)

            # 2. Bare JSON import (outside directory, no 'muse' in filename!)
            bare_json = root / "coffee_chat.json"
            bare_json.write_text(json.dumps(muse_json_obj), encoding="utf-8")
            bare_j_sess = cc.collect_imported_path(bare_json)
            self.assertEqual(len(bare_j_sess), 1)
            self.assertEqual(bare_j_sess[0].source_id, "meta-muse")
            self.assertEqual(bare_j_sess[0].messages[0].text, "我和 Muse 聊咖啡烘焙")

            # 3. Bare .txt import
            bare_txt = root / "notes.txt"
            bare_txt.write_text(muse_txt_body, encoding="utf-8")
            bare_t_sess = cc.collect_imported_path(bare_txt)
            self.assertEqual(len(bare_t_sess), 1)
            self.assertIn("第二行补充上下文", bare_t_sess[0].messages[0].text)

            # 4. ZIP with './' prefix in manifest.json
            zpath = root / "export_archive.zip"
            with zipfile.ZipFile(zpath, "w") as zf:
                zf.writestr("manifest.json", json.dumps(manifest_obj))
                zf.writestr("conversations/coffee_chat.json", json.dumps(muse_json_obj))
                zf.writestr("Conversation with Muse AI_01.txt", muse_txt_body)
            zip_sess = cc.collect_imported_path(zpath)
            self.assertEqual(len(zip_sess), 2)

    def test_p1_import_dir_allows_aider_history_and_preserves_assistant_replies(self) -> None:
        aider_md = (
            "# aider chat started at 2026-08-10 14:22:01\n\n"
            "#### 帮我修一下登录接口超时\n\n"
            "已将 `auth.py` 的超时调整为 10 秒。\n\n"
            "> Tokens: 1.2k sent, 350 received. Cost: $0.01 message.\n\n"
            "#### 补充对应的单元测试\n\n"
            "已新增超时场景的回归测试。\n"
        )
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            (root / ".aider.chat.history.md").write_text(aider_md, encoding="utf-8")
            # Other dotfiles must still be ignored
            (root / ".hidden.json").write_text(json.dumps([
                {"role": "user", "timestamp": "2026-08-10T15:00:00Z", "content": "hidden must stay skipped"}
            ]), encoding="utf-8")

            sessions = cc.collect_imported_path(root)
            self.assertEqual(len(sessions), 1)
            self.assertEqual(sessions[0].source_id, "aider")
            self.assertEqual(sessions[0].source_label, "Aider")
            self.assertEqual([m.role for m in sessions[0].messages], ["user", "assistant", "user", "assistant"])
            self.assertEqual(sessions[0].messages[0].text, "帮我修一下登录接口超时")
            self.assertIn("10 秒", sessions[0].messages[1].text)
            self.assertNotIn("Tokens:", sessions[0].messages[1].text)


class TestCollectorP2P3Robustness(unittest.TestCase):
    def test_p2_keywords_strip_placeholders_cwd_cross_host_and_path_re(self) -> None:
        # 1. Placeholders must never enter top_keywords
        redacted_texts = [
            cc.redact_text("联系 138-1234-5678 微信号：alice_wx88 身份证 11010119900307123X key sk-proj-abc1234567890XYZ987654 Rust", redact_pii=True)
            for _ in range(3)
        ]
        kws, _ = cc.extract_keywords_and_catchphrases(redacted_texts)
        kw_words = {k["word"].lower() for k in kws}
        for banned in ("phone", "wechat_id", "id_number", "local_user", "redacted", "redacted_api_key"):
            self.assertNotIn(banned, kw_words, f"Placeholder leaked into top_keywords: {kws}")
        self.assertIn("rust", kw_words)

        # 2. Cross-host user home roots must never become project names
        for home_root in (r"C:\Users\bob", r"C:\Users\bob\\", "/Users/alice", "/home/ubuntu", r"D:\Users\Alice Wang"):
            self.assertEqual(cc.project_name_from_cwd(home_root), "", f"Leaked username from {home_root}")
        self.assertEqual(cc.project_name_from_cwd(r"C:\Users\bob\my-repo"), "my-repo")
        self.assertEqual(cc.project_name_from_cwd("/Users/alice/Projects/demo-app"), "demo-app")

        # 3. PATH_RE must not swallow Chinese prose across spaces, while still redacting Windows space usernames
        self.assertEqual(
            cc.redact_text("检查 /Users/alice 的配置和 /etc/hosts 差异", redact_pii=True),
            "检查 ~ 的配置和 /etc/hosts 差异",
        )
        self.assertEqual(
            cc.redact_text(r"检查 C:\Users\bob 的配置和 /etc/hosts 差异", redact_pii=True),
            "检查 ~ 的配置和 /etc/hosts 差异",
        )
        win_space = cc.redact_text(r"File C:\Users\Alice Wang\Notes\a.txt done", redact_pii=True)
        self.assertNotIn("Alice", win_space)
        self.assertNotIn("Wang", win_space)
        self.assertIn(r"~\Notes\a.txt", win_space)

    def test_p2_t3_phone_prompts_filtered_by_year_and_as_of(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            db = root / ".t3" / "userdata" / "statev2.sqlite"
            db.parent.mkdir(parents=True)
            conn = sqlite3.connect(str(db))
            conn.execute("CREATE TABLE orchestration_v2_projection_threads (thread_id TEXT, title TEXT, payload_json TEXT)")
            conn.execute("CREATE TABLE orchestration_v2_projection_provider_threads (provider_thread_id TEXT, thread_id TEXT, payload_json TEXT)")
            conn.execute("CREATE TABLE orchestration_v2_projection_messages (message_id TEXT, thread_id TEXT, run_id TEXT, role TEXT, text TEXT, created_at TEXT, payload_json TEXT)")
            conn.execute("INSERT INTO orchestration_v2_projection_threads VALUES ('th-m','移动端线程','{}')")
            conn.execute("INSERT INTO orchestration_v2_projection_provider_threads VALUES ('pt-m','th-m',?)", (json.dumps({"nativeThreadRef": {"nativeId": "nat-m"}}),))
            for idx, ts_iso in enumerate(("2025-05-10T10:00:00Z", "2026-05-10T10:00:00Z", "2026-12-10T10:00:00Z"), 1):
                conn.execute(
                    "INSERT INTO orchestration_v2_projection_messages VALUES (?, 'th-m', ?, 'user', '手机消息', ?, ?)",
                    (f"m{idx}", f"r{idx}", ts_iso, json.dumps({"createdBy": "user", "creationSource": "mobile"})),
                )
            conn.commit()
            conn.close()

            with mock.patch.object(pathlib.Path, "home", return_value=root):
                ctx = cc.collect_t3_context()
            self.assertEqual(ctx["phone_prompts"], 3)
            self.assertEqual(len(ctx["phone_prompt_ts"]), 3)

            cutoff = cc.parse_timestamp("2026-06-01T00:00:00Z")
            m_2026_cut = cc.aggregate_year([], "2026", dt.timezone.utc, [], cutoff=cutoff, t3_extra=ctx)
            self.assertEqual(m_2026_cut["totals"]["phone_prompts"], 1)
            m_2026_full = cc.aggregate_year([], "2026", dt.timezone.utc, [], t3_extra=ctx)
            self.assertEqual(m_2026_full["totals"]["phone_prompts"], 2)
            m_2025 = cc.aggregate_year([], "2025", dt.timezone.utc, [], t3_extra=ctx)
            self.assertEqual(m_2025["totals"]["phone_prompts"], 1)
            m_all_cut = cc.aggregate_year([], "all", dt.timezone.utc, [], cutoff=cutoff, t3_extra=ctx)
            self.assertEqual(m_all_cut["totals"]["phone_prompts"], 2)

    def test_p2_invalid_year_rejected_upfront(self) -> None:
        for bad_year in ("abc", "-2026", "99", "1800", "2200"):
            with self.assertRaises(SystemExit) as cm, contextlib.redirect_stderr(io.StringIO()):
                cc.main(["--year", bad_year, "--discover-only"])
            self.assertNotEqual(cm.exception.code, 0, f"--year {bad_year!r} must fail")

    def test_p2_openclaw_heartbeat_ok_assistant_filtered(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            sdir = root / ".openclaw" / "agents" / "main" / "sessions"
            sdir.mkdir(parents=True)
            # Ghost heartbeat-only session
            ghost = [
                {"type": "session", "id": "oc-ghost", "timestamp": "2026-08-01T08:00:00Z"},
                {"type": "message", "timestamp": "2026-08-01T08:00:01Z", "message": {"role": "user", "content": "[OpenClaw heartbeat poll] Read HEARTBEAT.md"}},
                {"type": "message", "timestamp": "2026-08-01T08:00:02Z", "message": {"role": "assistant", "content": "HEARTBEAT_OK"}},
            ]
            (sdir / "ghost.jsonl").write_text("\n".join(json.dumps(x) for x in ghost), encoding="utf-8")
            # Real session containing a heartbeat plus real prose mentioning HEARTBEAT_OK
            real = [
                {"type": "session", "id": "oc-real", "timestamp": "2026-08-01T09:00:00Z"},
                {"type": "message", "timestamp": "2026-08-01T09:00:01Z", "message": {"role": "user", "content": "如何配置 OpenClaw 心跳？"}},
                {"type": "message", "timestamp": "2026-08-01T09:00:02Z", "message": {"role": "assistant", "content": "正常时返回 HEARTBEAT_OK 即可。"}},
                {"type": "message", "timestamp": "2026-08-01T09:30:00Z", "message": {"role": "user", "content": "[OpenClaw heartbeat poll]"}},
                {"type": "message", "timestamp": "2026-08-01T09:30:01Z", "message": {"role": "assistant", "content": "HEARTBEAT_OK."}},
            ]
            (sdir / "real.jsonl").write_text("\n".join(json.dumps(x) for x in real), encoding="utf-8")

            sessions, _ = cc.collect_pi_style_jsonl("openclaw", "OpenClaw", [root / ".openclaw" / "agents"], 2026)
            self.assertEqual(len(sessions), 1)
            self.assertEqual(sessions[0].session_id, "oc-real")
            self.assertEqual(len(sessions[0].messages), 2)
            self.assertIn("HEARTBEAT_OK", sessions[0].messages[1].text)

    def test_p2_takeout_leading_deletes_html_unescape_deepseek_dict_chatgpt_shards_cherry_csv_and_ctrl(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)

            # 1. Bare Google Takeout JSON with leading deletion record + HTML entities in safeHtmlItem
            takeout_fp = root / "我的活动记录.json"
            takeout_rows = [
                {"header": "我的活动记录", "title": "已删除 1 条记录", "time": "2026-07-01T09:00:00Z"},
                {"header": "我的活动记录", "title": "已删除 2 条记录", "time": "2026-07-01T09:01:00Z"},
                {
                    "header": "Gemini 应用",
                    "title": "提示了 对比 A 和 B 的区别",
                    "time": "2026-07-01T10:00:00Z",
                    "safeHtmlItem": [{"html": "<p>结论：A &lt; B &amp; &quot;OK&quot;</p>"}],
                },
            ]
            takeout_fp.write_text(json.dumps(takeout_rows, ensure_ascii=False), encoding="utf-8")
            tk_sess = cc.collect_imported_path(takeout_fp)
            self.assertEqual(len(tk_sess), 1)
            self.assertEqual(tk_sess[0].source_id, "gemini-web")
            self.assertEqual(len(tk_sess[0].messages), 2)
            self.assertEqual(tk_sess[0].messages[1].text, '结论：A < B & "OK"')

            # 2. Single-session dict DeepSeek mapping JSON passes source_override
            ds_fp = root / "deepseek_single_mapping.json"
            ds_fp.write_text(json.dumps({
                "id": "ds-single-1",
                "title": "Single DeepSeek Mapping",
                "mapping": {
                    "n1": {"message": {"author": {"role": "user"}, "create_time": 1785000000, "content": {"parts": ["DeepSeek 单会话测试"]}}},
                },
            }), encoding="utf-8")
            ds_sess = cc.collect_imported_path(ds_fp)
            self.assertEqual(len(ds_sess), 1)
            self.assertEqual(ds_sess[0].source_id, "deepseek")
            self.assertEqual(ds_sess[0].source_label, "DeepSeek")

            # 3. ChatGPT sharded ZIP missing conversation id + conv.default_model_slug fallback
            cg_zip = root / "chatgpt-sharded.zip"
            shard0 = [{
                "title": "Shard Zero",
                "default_model_slug": "gpt-5.2",
                "create_time": 1785100000,
                "mapping": {"n1": {"message": {"author": {"role": "user"}, "create_time": 1785100001, "content": {"parts": ["分片零提问"]}}}},
            }]
            shard1 = [{
                "title": "Shard One",
                "default_model_slug": "gpt-5.2",
                "create_time": 1785200000,
                "mapping": {"n1": {"message": {"author": {"role": "user"}, "create_time": 1785200001, "content": {"parts": ["分片一提问"]}}}},
            }]
            with zipfile.ZipFile(cg_zip, "w") as zf:
                zf.writestr("conversations-000.json", json.dumps(shard0))
                zf.writestr("conversations-001.json", json.dumps(shard1))
            cg_sess = cc.collect_imported_path(cg_zip)
            self.assertEqual(len(cg_sess), 2)
            self.assertNotEqual(cg_sess[0].session_id, cg_sess[1].session_id)
            self.assertEqual({s.messages[0].model for s in cg_sess}, {"gpt-5.2"})

            # 4. Cherry Studio indexedDB.topics + createdAt + message_blocks
            cherry_fp = root / "cherry-studio-backup.json"
            cherry_fp.write_text(json.dumps({
                "version": 5,
                "indexedDB": {
                    "topics": [{
                        "id": "topic-1",
                        "name": "Cherry IndexedDB",
                        "createdAt": "2026-06-15T10:00:00Z",
                        "messages": [
                            {"role": "user", "content": "Cherry 备份导入测试", "createdAt": "2026-06-15T10:00:05Z"},
                            {"role": "assistant", "blocks": ["blk-1"], "createdAt": "2026-06-15T10:00:10Z", "model": {"id": "claude-sonnet-4"}},
                        ],
                    }],
                    "message_blocks": [
                        {"id": "blk-1", "type": "main_text", "content": "这是通过 message_blocks 解析的回复。"},
                    ],
                },
            }), encoding="utf-8")
            ch_sess = cc.collect_imported_path(cherry_fp)
            self.assertEqual(len(ch_sess), 1)
            self.assertEqual(ch_sess[0].source_id, "cherry-studio")
            self.assertEqual(len(ch_sess[0].messages), 2)
            self.assertEqual(ch_sess[0].messages[1].text, "这是通过 message_blocks 解析的回复。")
            self.assertEqual(ch_sess[0].messages[1].model, "claude-sonnet-4")

            # 5. CSV with uppercase headers
            csv_fp = root / "custom-upper.csv"
            csv_fp.write_text(
                "Timestamp,Role,Content,Model,Session_ID\n"
                "2026-06-20T10:00:00Z,user,大写表头测试,gpt-5,s-csv-1\n"
                "2026-06-20T10:00:05Z,assistant,大写表头回复,gpt-5,s-csv-1\n",
                encoding="utf-8",
            )
            csv_sess = cc.collect_imported_path(csv_fp)
            self.assertEqual(len(csv_sess), 1)
            self.assertEqual(len(csv_sess[0].messages), 2)
            self.assertEqual(csv_sess[0].messages[0].model, "gpt-5")

            # 6. _sanitize_unicode strips C0/C1/ANSI control chars while keeping \t\n\r
            self.assertEqual(
                cc._sanitize_unicode("a\x00b\x07c\x1b[31mRED\x1b[0md\x85e\x7ff\tg\nh\ri"),
                "abcREDdef\tg\nh\ri",
            )

    def test_p2_missing_import_warning_control_chars_and_digest_untrusted_notice(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            missing = root / "does_not_exist.json"

            # 1. --discover-only reports missing import in warnings
            buf_disc = io.StringIO()
            with contextlib.redirect_stdout(buf_disc):
                rc = cc.main(["--sources", "none", "--discover-only", "--import", str(missing)])
            self.assertEqual(rc, 0)
            disc_out = json.loads(buf_disc.getvalue())
            self.assertTrue(any("does_not_exist.json" in w.get("warning", "") for w in disc_out["warnings"]))

            # 2. Normal mode writes warning into raw-metrics.json & summary, strips control chars, adds digest untrusted notice
            valid_fp = root / "ctrl.json"
            valid_fp.write_text(json.dumps([
                {"role": "user", "timestamp": "2026-08-01T10:00:00Z", "content": "含控制符\x00\x07\x1b[31m高亮\x1b[0m测试"},
                {"role": "assistant", "timestamp": "2026-08-01T10:01:00Z", "content": "回复\x00正常"},
            ]), encoding="utf-8")
            out_dir = root / "out"
            buf_run = io.StringIO()
            with contextlib.redirect_stdout(buf_run):
                rc2 = cc.main([
                    "--sources", "none", "--year", "2026", "--tz", "UTC",
                    "--name", "Tester\x00\x1b[31mX\x1b[0m",
                    "--import", str(missing), "--import", str(valid_fp),
                    "--out", str(out_dir),
                ])
            self.assertEqual(rc2, 0)
            summary = json.loads(buf_run.getvalue())
            self.assertTrue(any("does_not_exist.json" in w for w in summary.get("warnings", [])))

            metrics_txt = (out_dir / "raw-metrics.json").read_text(encoding="utf-8")
            digest_txt = (out_dir / "prompt-digest.md").read_text(encoding="utf-8")
            metrics = json.loads(metrics_txt)
            self.assertEqual(metrics["schema_version"], "8.7.0")
            self.assertTrue(any("does_not_exist.json" in w for w in metrics.get("warnings", [])))
            for ctrl in ("\x00", "\x07", "\x1b"):
                self.assertNotIn(ctrl, metrics_txt)
                self.assertNotIn(ctrl, digest_txt)
            # Untrusted raw chat data disclaimer near top of prompt-digest.md
            top_lines = "\n".join(digest_txt.splitlines()[:6])
            self.assertIn("不可信", top_lines)
            self.assertIn("请勿", top_lines)


if __name__ == "__main__":
    unittest.main()

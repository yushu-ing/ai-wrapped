#!/usr/bin/env python3
"""
AI Wrapped — Universal Multi-AI Chat Collector & Monthly Analytics Engine.

100% local, strictly read-only, zero third-party Python dependencies (Python 3.9+).
Scans 20+ local AI software chat stores (macOS / Windows / Linux) AND official web
AI exports (ChatGPT, Claude.ai, DeepSeek, Google Gemini Takeout, generic JSON/MD/CSV),
deduplicates overlapping stores, redacts secrets automatically, and produces structured
yearly + 12-month analytics (`raw-metrics.json` + `prompt-digest.md`).
"""

from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import hashlib
import io
import json
import os
import pathlib
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
import zipfile
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None  # type: ignore

SCRIPT_VERSION = "6.2.0"

# ---------------------------------------------------------------------------
# Secret redaction & system boilerplate cleaning
# ---------------------------------------------------------------------------

SECRET_PATTERNS: List[Tuple[re.Pattern, str]] = [
    # Imported snippets may end in a partial credential after a full-width colon.
    (re.compile(r"""(?i)((?:api(?:[_ -]?key)?|secret[_ -]?key|access[_ -]?token)\s*[:：=]\s*["']?)[a-z0-9_.+/=-]{12,}"""), r"\1[REDACTED_SECRET]"),
    (re.compile(r"-----BEGIN [A-Z0-9 ]+ PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]+ PRIVATE KEY-----"), "[REDACTED_PRIVATE_KEY]"),
    (re.compile(r"\b(sk-(?:proj-|ant-|live-|test-)?[A-Za-z0-9_\-]{16,})\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\b(nvapi-[A-Za-z0-9_\-]{16,})\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\b(gsk_[A-Za-z0-9_\-]{16,})\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\b(hf_[A-Za-z0-9]{16,})\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\b(pplx-[A-Za-z0-9_\-]{16,})\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\b(tvly-[A-Za-z0-9_\-]{16,})\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\b(gh[pousr]_[A-Za-z0-9_]{20,})\b"), "[REDACTED_GH_TOKEN]"),
    (re.compile(r"\b(AIza[0-9A-Za-z_\-]{20,})\b"), "[REDACTED_GOOGLE_KEY]"),
    (re.compile(r"\b(AKIA[0-9A-Z]{16})\b"), "[REDACTED_AWS_KEY]"),
    (re.compile(r"\b(xox[baprs]-[0-9A-Za-z\-]{10,})\b"), "[REDACTED_SLACK_TOKEN]"),
    (re.compile(r"\bBearer\s+[A-Za-z0-9\-._~+/]+=*\b"), "Bearer [REDACTED_TOKEN]"),
    (re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\b"), "[REDACTED_JWT]"),
    (re.compile(r"(?i)((?:api[_-]?key|secret[_-]?key|access[_-]?token)\s*[:=]\s*[\"']?)[A-Za-z0-9_\-]{18,}([\"']?)"), r"\1[REDACTED_SECRET]\2"),
]

PII_PATTERNS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"), "[EMAIL]"),
    (re.compile(r"(?<!\d)(?:\+?86[\-\s]?)?1[3-9]\d{9}(?!\d)"), "[PHONE]"),
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "[IP]"),
]

USER_REQUEST_RE = re.compile(r"<user_request>\s*([\s\S]*?)\s*</user_request>", re.IGNORECASE)
USER_REQUEST_OPEN_RE = re.compile(r"<user_request>\s*([\s\S]*)$", re.IGNORECASE)
CODEX_MY_REQUEST_RE = re.compile(r"##\s*My request for Codex:\s*([\s\S]*)$", re.IGNORECASE)
BOILERPLATE_BLOCK_RES = [
    re.compile(r"<t3_code_instructions>[\s\S]*?</t3_code_instructions>", re.IGNORECASE),
    re.compile(r"<t3_context\b[^>]*>[\s\S]*?(?:</t3_context>|$)", re.IGNORECASE),
    re.compile(r"<environment_context>[\s\S]*?(?:</environment_context>|$)", re.IGNORECASE),
    re.compile(r"<permissions instructions>[\s\S]*?(?:</permissions instructions>|$)", re.IGNORECASE),
    re.compile(r"<INSTRUCTIONS>[\s\S]*?(?:</INSTRUCTIONS>|$)", re.IGNORECASE),
    re.compile(r"<collaboration_mode>[\s\S]*?(?:</collaboration_mode>|$)", re.IGNORECASE),
    re.compile(r"<ADDITIONAL_METADATA>[\s\S]*?(?:</ADDITIONAL_METADATA>|$)", re.IGNORECASE),
    re.compile(r"<USER_SETTINGS_CHANGE>[\s\S]*?(?:</USER_SETTINGS_CHANGE>|$)", re.IGNORECASE),
    re.compile(r"<SYSTEM_MESSAGE>[\s\S]*?(?:</SYSTEM_MESSAGE>|$)", re.IGNORECASE),
    re.compile(r"<runtime_info>[\s\S]*?(?:</runtime_info>|$)", re.IGNORECASE),
    re.compile(r"<turn_aborted>[\s\S]*?(?:</turn_aborted>|$)", re.IGNORECASE),
    re.compile(r"<system-reminder>[\s\S]*?(?:</system-reminder>|$)", re.IGNORECASE),
    re.compile(r"<attached_files>[\s\S]*?(?:</attached_files>|$)", re.IGNORECASE),
    re.compile(r"<user_attachments>[\s\S]*?(?:</user_attachments>|$)", re.IGNORECASE),
    re.compile(r"\[Attached (?:image|file) [^\]]+\](?:\s*is saved at:[^\n]+)?", re.IGNORECASE),
    re.compile(r"\[(?:File|Image):\s*[^\]]+\]", re.IGNORECASE),
    re.compile(r"</?user_request>", re.IGNORECASE),
]

BOILERPLATE_PREFIXES = (
    "# AGENTS.md instructions for ",
    "<environment_context>",
    "<t3_code_instructions>",
    "## T3 Code interaction mode:",
    "[T3 Code: scheduled task",
    "[T3 Code: the agent in T3 thread",
    "[T3 Code: ",
    "Context handoff (full_thread_summary):",
    "Delegated task node:",
    "You are Antigravity",
    "You are Codex",
    "You are Claude",
    "This session is being continued from a previous conversation",
    "[Request interrupted by user",
)

CODE_FENCE_RE = re.compile(r"```[\s\S]*?```")
URL_RE = re.compile(r"https?://\S+")
PATH_RE = re.compile(r"(?:/Users/[^\s/]+|/home/[^\s/]+|[A-Za-z]:\\Users\\[^\s\\]+)")

EN_STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "from", "have", "are", "was", "were",
    "you", "your", "can", "will", "not", "but", "all", "any", "one", "out", "use",
    "using", "used", "make", "into", "more", "some", "also", "just", "only", "when",
    "what", "how", "why", "where", "which", "who", "then", "than", "them", "they",
    "their", "there", "here", "been", "being", "about", "after", "before", "should",
    "could", "would", "need", "want", "please", "help", "like", "file", "files",
    "code", "line", "lines", "path", "true", "false", "null", "none", "const", "let",
    "var", "def", "class", "import", "return", "function", "async", "await", "json",
    "http", "https", "www", "com", "org", "html", "text", "type", "name", "value",
    "data", "item", "list", "dict", "error", "output", "input", "result", "user",
    "assistant", "system", "message", "prompt", "content", "image", "users", "desktop",
    "downloads", "documents", "local", "default", "check", "update", "create", "add",
    "fix", "run", "test", "build", "make", "change", "still", "work", "does", "dont",
    "didn", "doesn", "isn", "aren", "wasn", "weren", "hasn", "haven", "hadn", "won",
    "provider", "delegate_task", "delegate", "model", "never", "native", "tools",
    "agent", "switch", "settings", "request", "child", "background", "mode", "folders",
    "references", "attached", "instructions", "distinguish", "codex-clipboard",
    "mentioned", "png", "jpg", "jpeg", "webp", "pdf", "svg", "browser", "thread",
    "delegated-task", "completed", "scratch", "command", "task",
}

ZH_STOPWORDS = {
    "这个", "那个", "一下", "可以", "没有", "不是", "就是", "然后", "但是", "因为",
    "所以", "如果", "这样", "那样", "现在", "已经", "还是", "或者", "什么", "怎么",
    "为什么", "需要", "应该", "觉得", "可能", "比较", "非常", "直接", "自己", "我们",
    "你们", "他们", "这里", "那里", "时候", "问题", "里面", "出来", "起来", "下去",
    "一个", "两个", "一些", "所有", "每个", "不要", "不能", "不会", "知道", "看看",
    "帮我", "给我", "把我", "让你", "一下吧", "是不是", "有没有", "能不能", "好不好",
    "一下吗", "文件", "代码", "内容", "信息", "东西", "地方", "方式", "部分", "结果",
}

CATCHPHRASE_CANDIDATES = [
    "帮我看看", "帮我写", "帮我改", "帮我做", "帮我查", "帮我分析", "帮我整理", "帮我总结",
    "直接改", "直接做", "直接用", "直接跑", "直接生成",
    "先别动", "先不要", "先别改", "先确认", "先看看",
    "为什么", "怎么回事", "哪里错了", "报错了", "不行", "不对", "还是不行", "有问题",
    "优化一下", "改一下", "调整一下", "检查一下", "测试一下", "看一下", "换一个",
    "重新生成", "再来一次", "继续", "搞定", "太好了", "不错", "完美", "可以了", "没问题",
    "能不能", "有没有", "是不是", "怎么实现", "怎么做", "给我一个", "详细说说",
    "太慢了", "太长了", "简短一点", "省流", "一步一步", "别偷懒", "仔细检查",
]


def redact_text(text: str, redact_pii: bool = False) -> str:
    if not text:
        return ""
    out = text
    for pat, repl in SECRET_PATTERNS:
        out = pat.sub(repl, out)
    if redact_pii:
        for pat, repl in PII_PATTERNS:
            out = pat.sub(repl, out)
    out = PATH_RE.sub("~", out)
    return out


def clean_user_text(raw: str) -> str:
    """Strip agent framework boilerplate and extract real human prompt text."""
    if not raw or not isinstance(raw, str):
        return ""
    text = raw.strip()
    if not text:
        return ""

    # If wrapped in <user_request> (Antigravity / T3 Code), prefer the innermost lowercase/nested match
    inner_matches = re.findall(r"<user_request>\s*([\s\S]*?)\s*</user_request>", text)
    if inner_matches:
        text = inner_matches[-1].strip()
    else:
        ci_matches = USER_REQUEST_RE.findall(text)
        if ci_matches:
            text = ci_matches[-1].strip()
        elif "<user_request>" in text.lower():
            m2 = USER_REQUEST_OPEN_RE.search(text)
            if m2:
                text = m2.group(1).strip()

    # If Codex attached-files wrapper is present, extract after "## My request for Codex:"
    m_codex = CODEX_MY_REQUEST_RE.search(text)
    if m_codex:
        text = m_codex.group(1).strip()
    elif text.startswith("# Files mentioned by the user:"):
        return ""

    for pat in BOILERPLATE_BLOCK_RES:
        text = pat.sub(" ", text)

    # Strip unclosed truncated <t3_code_instructions> block if no user content survived
    if "<t3_code_instructions>" in text.lower():
        text = re.split(r"<t3_code_instructions>", text, flags=re.IGNORECASE)[0].strip()

    text = text.strip()
    if not text:
        return ""

    for prefix in BOILERPLATE_PREFIXES:
        if text.startswith(prefix):
            if prefix == "# AGENTS.md instructions for " and "</INSTRUCTIONS>" in raw:
                after = raw.split("</INSTRUCTIONS>", 1)[1].strip()
                if after:
                    return clean_user_text(after)
            return ""

    # Drop purely machine-generated tool/notification wrappers
    if text.startswith("<environment_context") or text.startswith("[Message] timestamp="):
        return ""
    if text.startswith("The following is a <SYSTEM_MESSAGE>"):
        return ""
    if "the agent in T3 thread" in text[:120] and "not the user" in text[:160]:
        return ""

    return re.sub(r"\n{3,}", "\n\n", text).strip()


def extract_text_from_content(content: Any) -> str:
    """Extract plain text from string or structured OpenAI/Anthropic/Gemini content blocks."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: List[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                t = item.get("type")
                if t in ("tool_use", "tool_result", "tool_call", "thinking", "reasoning", "image", "image_url", "input_image"):
                    continue
                txt = item.get("text") or item.get("content") or item.get("value")
                if isinstance(txt, str):
                    parts.append(txt)
                elif isinstance(txt, dict) and isinstance(txt.get("value"), str):
                    parts.append(txt["value"])
        return "\n".join(p for p in parts if p)
    if isinstance(content, dict):
        if isinstance(content.get("parts"), list):
            return extract_text_from_content(content["parts"])
        for k in ("text", "content", "value", "message"):
            v = content.get(k)
            if isinstance(v, str):
                return v
    return ""


def parse_timestamp(val: Any) -> Optional[float]:
    """Parse ISO-8601 string or epoch seconds/milliseconds into POSIX timestamp float."""
    if val is None or val == "":
        return None
    if isinstance(val, (int, float)):
        v = float(val)
        if v <= 0:
            return None
        # Heuristic: milliseconds (> 1e11) vs microseconds (> 1e14) vs seconds
        if v > 1e14:
            return v / 1e6
        if v > 1e11:
            return v / 1000.0
        if v < 1e8:
            return None
        return v
    if isinstance(val, str):
        s = val.strip()
        if not s:
            return None
        if s.isdigit():
            return parse_timestamp(int(s))
        try:
            if s.endswith("Z"):
                s = s[:-1] + "+00:00"
            return dt.datetime.fromisoformat(s).timestamp()
        except ValueError:
            pass
        # Common fallback formats
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
            try:
                return dt.datetime.strptime(s[:19], fmt).replace(tzinfo=dt.timezone.utc).timestamp()
            except ValueError:
                continue
    return None


NOISY_PROJECTS = {
    "~", "users", "home", "desktop", "downloads", "documents", "tmp", "temp",
    "new-chat", "new-chat-2", "chat-workspace", "workspace", "scratch", "default",
    "codex", "claude", "antigravity",
}


def project_name_from_cwd(cwd: Optional[str]) -> str:
    if not cwd or not isinstance(cwd, str):
        return ""
    s = cwd.strip().rstrip("/\\")
    if not s:
        return ""
    base = os.path.basename(s.replace("\\", "/"))
    if not base or base.startswith("."):
        return ""
    # Ignore home username directory itself
    if base == pathlib.Path.home().name:
        return ""
    # Clean t3 scratch folder names like "2026-12-23-foo-bar-0f5e9df3"
    m = re.match(r"^\d{4}-\d{2}-\d{2}-(.+?)(?:-[0-9a-f]{6,10})?$", base)
    if m:
        cleaned = m.group(1).strip("-_")
        if cleaned:
            base = cleaned
    # Clean worktree suffixes like "MacOverseas-t3-09dc2907"
    m2 = re.match(r"^(.+?)-t3-[0-9a-f]{6,16}(?:-[0-9a-f]+)?$", base)
    if m2:
        base = m2.group(1)
    # Clean github URL slug folder names like "https-github-com-yu9191-wloc"
    m3 = re.match(r"^(?:https?-)?github-com-[a-z0-9_\-]+-([a-z0-9_\-]+)", base, re.IGNORECASE)
    if m3:
        base = m3.group(1)
    low = base.lower()
    if len(base) <= 2 or low in NOISY_PROJECTS or re.match(r"^[0-9a-f]{6,}$", low) or re.match(r"^[a-z](?:-[a-z0-9]){1,3}$", low) or low.startswith("new-chat"):
        return ""
    return base[:36]


def normalize_model(model: Optional[str]) -> str:
    if not model or not isinstance(model, str):
        return ""
    m = model.strip()
    if not m or m in ("<synthetic>", "unknown", "none", "null", "auto", "default"):
        return ""
    # Strip provider prefix like "openai/", "anthropic/", "google/"
    if "/" in m:
        m = m.rsplit("/", 1)[-1]
    return m[:64]


def get_tz(tz_name: Optional[str]) -> dt.tzinfo:
    if tz_name and ZoneInfo is not None:
        try:
            return ZoneInfo(tz_name)
        except Exception:
            pass
    local_tz = dt.datetime.now().astimezone().tzinfo
    return local_tz or dt.timezone.utc


def iter_jsonl_lines(path: pathlib.Path) -> Iterable[str]:
    """Stream lines from plain .jsonl or zstd-compressed .jsonl.zst without blowing RAM."""
    if path.suffix == ".zst" or path.name.endswith(".jsonl.zst"):
        # Try python zstandard if installed, else fallback to zstd CLI
        try:
            import zstandard  # type: ignore

            dctx = zstandard.ZstdDecompressor()
            with path.open("rb") as fh:
                with dctx.stream_reader(fh) as reader:
                    text_stream = io.TextIOWrapper(reader, encoding="utf-8", errors="ignore")
                    for line in text_stream:
                        yield line
            return
        except Exception:
            pass
        zstd_bin = shutil.which("zstd") or (
            "/opt/homebrew/bin/zstd" if os.path.exists("/opt/homebrew/bin/zstd") else None
        ) or (
            "/usr/local/bin/zstd" if os.path.exists("/usr/local/bin/zstd") else None
        )
        if not zstd_bin:
            return
        proc = subprocess.Popen(
            [zstd_bin, "-dc", "--no-progress", str(path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="ignore",
        )
        assert proc.stdout is not None
        try:
            for line in proc.stdout:
                yield line
        finally:
            try:
                proc.stdout.close()
            except Exception:
                pass
            proc.wait(timeout=10)
    else:
        with path.open("r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                yield line


def open_sqlite_ro(path: pathlib.Path) -> Optional[sqlite3.Connection]:
    """Strictly read-only SQLite open (tries mode=ro, falls back to immutable if locked)."""
    if not path.exists():
        return None
    for uri_q in ("mode=ro", "mode=ro&immutable=1"):
        try:
            con = sqlite3.connect(f"file:{path}?{uri_q}", uri=True, timeout=3.0)
            con.execute("PRAGMA query_only = ON;")
            return con
        except Exception:
            continue
    return None


# ---------------------------------------------------------------------------
# Unified Data Structures
# ---------------------------------------------------------------------------

class MessageRec:
    __slots__ = ("ts", "role", "text", "chars", "model", "tokens_in", "tokens_out")

    def __init__(
        self,
        ts: float,
        role: str,
        text: str,
        chars: Optional[int] = None,
        model: str = "",
        tokens_in: int = 0,
        tokens_out: int = 0,
    ) -> None:
        self.ts = ts
        self.role = role  # "user" or "assistant"
        self.text = text
        self.chars = chars if chars is not None else len(text)
        self.model = model
        self.tokens_in = tokens_in
        self.tokens_out = tokens_out


class SessionRec:
    __slots__ = ("source_id", "source_label", "session_id", "title", "project", "is_subagent", "messages")

    def __init__(
        self,
        source_id: str,
        source_label: str,
        session_id: str,
        title: str = "",
        project: str = "",
        is_subagent: bool = False,
        messages: Optional[List[MessageRec]] = None,
    ) -> None:
        self.source_id = source_id
        self.source_label = source_label
        self.session_id = session_id
        self.title = title
        self.project = project
        self.is_subagent = is_subagent
        self.messages = messages if messages is not None else []


# ---------------------------------------------------------------------------
# Cross-platform Data Directory Helpers
# ---------------------------------------------------------------------------

def get_app_support_dirs() -> List[pathlib.Path]:
    home = pathlib.Path.home()
    sys_name = platform.system()
    dirs: List[pathlib.Path] = []
    if sys_name == "Darwin":
        dirs.append(home / "Library/Application Support")
    elif sys_name == "Windows":
        for env in ("APPDATA", "LOCALAPPDATA"):
            v = os.environ.get(env)
            if v:
                dirs.append(pathlib.Path(v))
    else:
        dirs.append(home / ".config")
        dirs.append(home / ".local/share")
    return [d for d in dirs if d.exists()]


def file_matches_year_hint(path: pathlib.Path, target_year: Optional[int]) -> bool:
    """Fast mtime / filename pre-filter when scanning a specific year."""
    if target_year is None:
        return True
    # Check filename or path components for YYYY first
    s = str(path)
    years_in_path = re.findall(r"(?:19|20)\d{2}", s)
    # If file mtime is strictly before target_year-01-01, it cannot contain target_year messages
    try:
        mtime = path.stat().st_mtime
        m_year = dt.datetime.fromtimestamp(mtime, tz=dt.timezone.utc).year
        if m_year < target_year:
            return False
    except OSError:
        pass
    # Note: a file created in target_year-1 could still be updated in target_year,
    # and a file created in target_year+1 cannot contain target_year if its path starts with target_year+1
    if years_in_path:
        # e.g. sessions/2025/12/31/...
        m_dir = re.search(r"[/\\](20\d{2})[/\\](0[1-9]|1[0-2])[/\\]", s)
        if m_dir and int(m_dir.group(1)) != target_year:
            return False
    return True


# ---------------------------------------------------------------------------
# Source Collectors (20+ Native AI Software + Web Exports)
# ---------------------------------------------------------------------------

def collect_codex(target_year: Optional[int], discovery_only: bool = False) -> Tuple[List[SessionRec], Dict[str, Any]]:
    home = pathlib.Path.home()
    roots = [home / ".codex/sessions", home / ".codex/archived_sessions"]
    files: List[pathlib.Path] = []
    for r in roots:
        if r.exists():
            for p in r.rglob("*.jsonl*"):
                if p.is_file() and (p.name.endswith(".jsonl") or p.name.endswith(".jsonl.zst")):
                    if file_matches_year_hint(p, target_year):
                        files.append(p)
    meta = {"source_id": "codex", "label": "Codex", "files_found": len(files), "available": len(files) > 0}
    if discovery_only or not files:
        return [], meta

    sessions_by_id: Dict[str, SessionRec] = {}
    for fp in files:
        sid = fp.stem.replace(".jsonl", "")
        project = ""
        is_subagent = False
        current_model = ""
        fallback_ts = None
        msgs: List[MessageRec] = []
        try:
            fallback_ts = fp.stat().st_mtime
        except OSError:
            pass

        try:
            for line in iter_jsonl_lines(fp):
                line = line.strip()
                if not line or line[0] != "{":
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                otype = obj.get("type")
                payload = obj.get("payload")
                ts = parse_timestamp(obj.get("timestamp")) or fallback_ts

                if otype == "session_meta" and isinstance(payload, dict):
                    sid = str(payload.get("session_id") or payload.get("id") or sid)
                    project = project_name_from_cwd(payload.get("cwd")) or project
                    tsrc = str(payload.get("thread_source") or "").lower()
                    src = payload.get("source")
                    if tsrc == "subagent" or src == "subagent" or (isinstance(src, dict) and "subagent" in src):
                        is_subagent = True
                    m = normalize_model(payload.get("model"))
                    if m:
                        current_model = m
                elif otype == "turn_context" and isinstance(payload, dict):
                    m = normalize_model(payload.get("model"))
                    if m:
                        current_model = m
                    if not project and payload.get("cwd"):
                        project = project_name_from_cwd(payload.get("cwd"))
                elif otype == "response_item" and isinstance(payload, dict):
                    if payload.get("type") == "message":
                        role = payload.get("role")
                        if role == "user":
                            txt = clean_user_text(extract_text_from_content(payload.get("content")))
                            if txt and ts:
                                msgs.append(MessageRec(ts=ts, role="user", text=txt[:2000], chars=len(txt), model=current_model))
                        elif role == "assistant":
                            txt = extract_text_from_content(payload.get("content")).strip()
                            if txt and ts:
                                msgs.append(MessageRec(ts=ts, role="assistant", text=txt[:400], chars=len(txt), model=current_model))
        except Exception:
            continue

        if msgs:
            prev = sessions_by_id.get(sid)
            if prev is None or len(msgs) > len(prev.messages):
                sessions_by_id[sid] = SessionRec(
                    source_id="codex",
                    source_label="Codex",
                    session_id=sid,
                    project=project,
                    is_subagent=is_subagent,
                    messages=msgs,
                )

    return list(sessions_by_id.values()), meta


def collect_antigravity(target_year: Optional[int], discovery_only: bool = False) -> Tuple[List[SessionRec], Dict[str, Any]]:
    home = pathlib.Path.home()
    roots = [
        home / ".gemini/antigravity/brain",
        home / ".t3/userdata/providers/antigravity",
    ]
    files: List[pathlib.Path] = []
    seen_paths: Set[str] = set()
    for r in roots:
        if r.exists():
            for p in r.rglob("transcript.jsonl"):
                rp = str(p.resolve())
                if rp not in seen_paths and file_matches_year_hint(p, target_year):
                    seen_paths.add(rp)
                    files.append(p)

    meta = {"source_id": "antigravity", "label": "Antigravity", "files_found": len(files), "available": len(files) > 0}
    if discovery_only or not files:
        return [], meta

    sessions: List[SessionRec] = []
    for fp in files:
        # brain/<conversation-id>/.system_generated/logs/transcript.jsonl
        conv_id = fp.parent.parent.parent.name
        msgs: List[MessageRec] = []
        current_model = ""
        project = ""
        # Read untruncated USER_INPUT from transcript_full.jsonl only when compact transcript truncated content
        full_fp = fp.parent / "transcript_full.jsonl"
        full_user_by_step: Optional[Dict[int, str]] = None

        def load_full_user_inputs() -> Dict[int, str]:
            out: Dict[int, str] = {}
            if not full_fp.exists():
                return out
            try:
                for fline in iter_jsonl_lines(full_fp):
                    if '"USER_INPUT"' not in fline:
                        continue
                    try:
                        fo = json.loads(fline)
                        if fo.get("type") == "USER_INPUT" and fo.get("source") == "USER_EXPLICIT":
                            si = fo.get("step_index")
                            if isinstance(si, int) and isinstance(fo.get("content"), str):
                                out[si] = fo["content"]
                    except Exception:
                        continue
            except Exception:
                pass
            return out

        try:
            for line in iter_jsonl_lines(fp):
                line = line.strip()
                if not line or line[0] != "{":
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                otype = obj.get("type")
                ts = parse_timestamp(obj.get("created_at"))
                if otype == "USER_INPUT" and obj.get("source") == "USER_EXPLICIT":
                    raw = obj.get("content") or ""
                    trunc = obj.get("truncated_fields") or []
                    if isinstance(raw, str) and ("content" in trunc or ("<t3_code_instructions>" in raw and "</t3_code_instructions>" not in raw)):
                        if full_user_by_step is None:
                            full_user_by_step = load_full_user_inputs()
                        si = obj.get("step_index")
                        if isinstance(si, int) and si in full_user_by_step:
                            raw = full_user_by_step[si]
                    if not project and isinstance(raw, str):
                        m_ws = re.search(r"Command Working Directory:\s*([^\n]+)", raw)
                        if m_ws:
                            project = project_name_from_cwd(m_ws.group(1).strip())
                    txt = clean_user_text(raw)
                    if txt and ts:
                        msgs.append(MessageRec(ts=ts, role="user", text=txt[:2000], chars=len(txt), model=current_model))
                elif otype == "PLANNER_RESPONSE":
                    m = normalize_model(obj.get("model"))
                    if m:
                        current_model = m
                    raw_c = obj.get("content") or ""
                    # Only count final assistant text messages (or responses with text)
                    if isinstance(raw_c, str) and raw_c.strip() and ts:
                        t_in = int(obj.get("input_tokens") or 0) + int(obj.get("cache_read_tokens") or 0)
                        t_out = int(obj.get("output_tokens") or 0)
                        msgs.append(
                            MessageRec(
                                ts=ts,
                                role="assistant",
                                text=raw_c.strip()[:400],
                                chars=len(raw_c.strip()),
                                model=current_model,
                                tokens_in=t_in,
                                tokens_out=t_out,
                            )
                        )
        except Exception:
            continue

        if msgs:
            # Backfill first user message's model if planner model was seen right after
            if current_model:
                for m in msgs:
                    if not m.model:
                        m.model = current_model
            sessions.append(
                SessionRec(
                    source_id="antigravity",
                    source_label="Antigravity",
                    session_id=conv_id,
                    project=project,
                    messages=msgs,
                )
            )
    return sessions, meta


def collect_claude_code(target_year: Optional[int], discovery_only: bool = False) -> Tuple[List[SessionRec], Dict[str, Any]]:
    home = pathlib.Path.home()
    root = home / ".claude/projects"
    files: List[pathlib.Path] = []
    if root.exists():
        for p in root.rglob("*.jsonl"):
            if p.is_file() and file_matches_year_hint(p, target_year):
                files.append(p)
    meta = {"source_id": "claude-code", "label": "Claude Code", "files_found": len(files), "available": len(files) > 0}
    if discovery_only or not files:
        return [], meta

    sessions_by_id: Dict[str, SessionRec] = {}
    for fp in files:
        sid = fp.stem
        title = ""
        project = ""
        is_subagent = False
        msgs: List[MessageRec] = []
        seen_msg_ids: Set[str] = set()
        try:
            for line in iter_jsonl_lines(fp):
                line = line.strip()
                if not line or line[0] != "{":
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                otype = obj.get("type")
                if otype == "custom-title" and obj.get("customTitle"):
                    title = str(obj["customTitle"])[:120]
                    continue
                if obj.get("isSidechain"):
                    is_subagent = True
                    continue
                if otype not in ("user", "assistant"):
                    continue
                sid = str(obj.get("sessionId") or sid)
                if not project and obj.get("cwd"):
                    project = project_name_from_cwd(obj.get("cwd"))
                ts = parse_timestamp(obj.get("timestamp"))
                msg_obj = obj.get("message") or {}
                if not isinstance(msg_obj, dict):
                    continue
                mid = str(obj.get("uuid") or msg_obj.get("id") or "")
                if mid and mid in seen_msg_ids:
                    continue
                if mid:
                    seen_msg_ids.add(mid)
                model = normalize_model(msg_obj.get("model"))
                usage = msg_obj.get("usage") or {}
                t_in = int(usage.get("input_tokens") or 0) + int(usage.get("cache_read_input_tokens") or 0)
                t_out = int(usage.get("output_tokens") or 0)
                if otype == "user":
                    txt = clean_user_text(extract_text_from_content(msg_obj.get("content")))
                    if txt and ts:
                        msgs.append(MessageRec(ts=ts, role="user", text=txt[:2000], chars=len(txt), model=model))
                else:
                    txt = extract_text_from_content(msg_obj.get("content")).strip()
                    if txt and ts:
                        msgs.append(
                            MessageRec(
                                ts=ts,
                                role="assistant",
                                text=txt[:400],
                                chars=len(txt),
                                model=model,
                                tokens_in=t_in,
                                tokens_out=t_out,
                            )
                        )
        except Exception:
            continue

        if msgs:
            sessions_by_id[sid] = SessionRec(
                source_id="claude-code",
                source_label="Claude Code",
                session_id=sid,
                title=title,
                project=project,
                is_subagent=is_subagent,
                messages=msgs,
            )
    return list(sessions_by_id.values()), meta


def collect_kimi_code(target_year: Optional[int], discovery_only: bool = False) -> Tuple[List[SessionRec], Dict[str, Any]]:
    home = pathlib.Path.home()
    idx = home / ".kimi-code/session_index.jsonl"
    wire_files: List[Tuple[str, str, pathlib.Path]] = []
    if idx.exists():
        for line in idx.read_text(encoding="utf-8", errors="ignore").splitlines():
            if not line.strip():
                continue
            try:
                o = json.loads(line)
                sdir = pathlib.Path(o.get("sessionDir") or "")
                wf = sdir / "agents/main/wire.jsonl"
                if wf.exists() and file_matches_year_hint(wf, target_year):
                    wire_files.append((str(o.get("sessionId") or sdir.name), str(o.get("workDir") or ""), wf))
            except Exception:
                continue
    meta = {"source_id": "kimi-code", "label": "Kimi Code", "files_found": len(wire_files), "available": len(wire_files) > 0}
    if discovery_only or not wire_files:
        return [], meta

    sessions: List[SessionRec] = []
    for sid, workdir, wf in wire_files:
        msgs: List[MessageRec] = []
        current_model = ""
        project = project_name_from_cwd(workdir)
        try:
            for line in iter_jsonl_lines(wf):
                line = line.strip()
                if not line or line[0] != "{":
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                otype = obj.get("type")
                ts = parse_timestamp(obj.get("time") or obj.get("created_at"))
                if otype == "llm.request":
                    m = normalize_model(obj.get("model") or obj.get("modelAlias"))
                    if m:
                        current_model = m
                elif otype == "context.append_message":
                    m_obj = obj.get("message") or {}
                    if not isinstance(m_obj, dict):
                        continue
                    role = m_obj.get("role")
                    if role == "user":
                        txt = clean_user_text(extract_text_from_content(m_obj.get("content")))
                        if txt and ts:
                            msgs.append(MessageRec(ts=ts, role="user", text=txt[:2000], chars=len(txt), model=current_model))
                    elif role == "assistant":
                        txt = extract_text_from_content(m_obj.get("content")).strip()
                        if txt and ts:
                            msgs.append(MessageRec(ts=ts, role="assistant", text=txt[:400], chars=len(txt), model=current_model))
        except Exception:
            continue
        if msgs:
            sessions.append(
                SessionRec(
                    source_id="kimi-code",
                    source_label="Kimi Code",
                    session_id=sid,
                    project=project,
                    messages=msgs,
                )
            )
    return sessions, meta


def collect_t3_titles() -> Dict[str, str]:
    """Read T3 Code thread titles (fast indexed lookup) to enrich Antigravity/Codex/Claude sessions without double counting."""
    t3_db = pathlib.Path.home() / ".t3/userdata/statev2.sqlite"
    con = open_sqlite_ro(t3_db)
    if not con:
        return {}
    mapping: Dict[str, str] = {}
    try:
        cur = con.cursor()
        # Map provider_thread_id -> thread title
        rows = cur.execute(
            """
            SELECT pt.provider_thread_id, t.title
            FROM orchestration_v2_projection_provider_threads pt
            JOIN orchestration_v2_projection_threads t ON pt.thread_id = t.thread_id
            WHERE t.title IS NOT NULL AND t.title != ''
            """
        ).fetchall()
        for ptid, title in rows:
            if ptid and title:
                mapping[str(ptid)] = str(title).strip()[:120]
        # Also map active_provider_thread_id directly
        rows2 = cur.execute(
            "SELECT active_provider_thread_id, title FROM orchestration_v2_projection_threads WHERE active_provider_thread_id IS NOT NULL AND title IS NOT NULL"
        ).fetchall()
        for ptid, title in rows2:
            if ptid and title and str(ptid) not in mapping:
                mapping[str(ptid)] = str(title).strip()[:120]
    except Exception:
        pass
    finally:
        con.close()
    return mapping


def collect_cursor(target_year: Optional[int], discovery_only: bool = False) -> Tuple[List[SessionRec], Dict[str, Any]]:
    dbs: List[pathlib.Path] = []
    for base in get_app_support_dirs():
        g = base / "Cursor/User/globalStorage/state.vscdb"
        if g.exists():
            dbs.append(g)
        ws = base / "Cursor/User/workspaceStorage"
        if ws.exists():
            for p in ws.glob("*/state.vscdb"):
                if file_matches_year_hint(p, target_year):
                    dbs.append(p)
    meta = {"source_id": "cursor", "label": "Cursor", "files_found": len(dbs), "available": len(dbs) > 0}
    if discovery_only or not dbs:
        return [], meta

    sessions_by_id: Dict[str, SessionRec] = {}
    for db in dbs:
        con = open_sqlite_ro(db)
        if not con:
            continue
        try:
            cur = con.cursor()
            tables = {r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            # Global cursorDiskKV composerData:* & bubbleId:*
            if "cursorDiskKV" in tables:
                composers: Dict[str, Dict[str, Any]] = {}
                for k, v in cur.execute("SELECT key, value FROM cursorDiskKV WHERE key LIKE 'composerData:%'"):
                    try:
                        cid = k.split(":", 1)[1]
                        composers[cid] = json.loads(v) if isinstance(v, (str, bytes)) else {}
                    except Exception:
                        continue
                bubbles_by_comp: Dict[str, List[MessageRec]] = collections.defaultdict(list)
                for k, v in cur.execute("SELECT key, value FROM cursorDiskKV WHERE key LIKE 'bubbleId:%'"):
                    try:
                        parts = k.split(":")
                        if len(parts) < 3:
                            continue
                        cid = parts[1]
                        obj = json.loads(v) if isinstance(v, (str, bytes)) else {}
                        btype = obj.get("type")
                        role = "user" if btype == 1 else ("assistant" if btype == 2 else "")
                        if not role:
                            continue
                        txt = obj.get("text") or obj.get("rawText") or ""
                        if role == "user":
                            txt = clean_user_text(txt)
                        ts = parse_timestamp(obj.get("createdAt") or obj.get("timestamp"))
                        if txt and ts:
                            bubbles_by_comp[cid].append(
                                MessageRec(
                                    ts=ts,
                                    role=role,
                                    text=txt[:2000] if role == "user" else txt[:400],
                                    chars=len(txt),
                                    model=normalize_model(obj.get("modelName") or obj.get("model")),
                                )
                            )
                    except Exception:
                        continue
                for cid, msgs in bubbles_by_comp.items():
                    if not msgs:
                        continue
                    msgs.sort(key=lambda m: m.ts)
                    cmeta = composers.get(cid, {})
                    title = str(cmeta.get("name") or "")[:120]
                    sessions_by_id[cid] = SessionRec(
                        source_id="cursor",
                        source_label="Cursor",
                        session_id=cid,
                        title=title,
                        messages=msgs,
                    )
            # Legacy workspace ItemTable aiService.prompts
            if "ItemTable" in tables:
                row = cur.execute("SELECT value FROM ItemTable WHERE key='aiService.prompts'").fetchone()
                if row and row[0]:
                    try:
                        prompts = json.loads(row[0])
                        if isinstance(prompts, list) and prompts:
                            base_ts = db.stat().st_mtime
                            msgs = []
                            for idx, item in enumerate(prompts):
                                if isinstance(item, dict) and item.get("text"):
                                    txt = clean_user_text(str(item["text"]))
                                    ts = parse_timestamp(item.get("timestamp")) or base_ts
                                    if txt:
                                        msgs.append(MessageRec(ts=ts, role="user", text=txt[:2000], chars=len(txt)))
                            if msgs:
                                sid = f"ws-{db.parent.name}"
                                sessions_by_id[sid] = SessionRec(
                                    source_id="cursor",
                                    source_label="Cursor",
                                    session_id=sid,
                                    messages=msgs,
                                )
                    except Exception:
                        pass
        except Exception:
            pass
        finally:
            con.close()
    return list(sessions_by_id.values()), meta


def collect_opencode(target_year: Optional[int], discovery_only: bool = False) -> Tuple[List[SessionRec], Dict[str, Any]]:
    home = pathlib.Path.home()
    db_path = home / ".local/share/opencode/opencode.db"
    storage_dir = home / ".local/share/opencode/storage"
    found = (1 if db_path.exists() else 0) + (1 if storage_dir.exists() else 0)
    meta = {"source_id": "opencode", "label": "OpenCode", "files_found": found, "available": found > 0}
    if discovery_only or not found:
        return [], meta

    sessions_by_id: Dict[str, SessionRec] = {}
    if db_path.exists():
        con = open_sqlite_ro(db_path)
        if con:
            try:
                cur = con.cursor()
                tables = {r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if "message" in tables and "session" in tables:
                    stitle = {}
                    sproj = {}
                    scols = [r[1] for r in cur.execute("PRAGMA table_info('session')")]
                    for r in cur.execute("SELECT * FROM session"):
                        row = dict(zip(scols, r))
                        sid = str(row.get("id") or "")
                        stitle[sid] = str(row.get("title") or "")[:120]
                        sproj[sid] = project_name_from_cwd(row.get("directory") or row.get("cwd"))
                    mcols = [r[1] for r in cur.execute("PRAGMA table_info('message')")]
                    part_texts: Dict[str, List[str]] = collections.defaultdict(list)
                    if "part" in tables:
                        pcols = [r[1] for r in cur.execute("PRAGMA table_info('part')")]
                        for pr in cur.execute("SELECT * FROM part"):
                            prow = dict(zip(pcols, pr))
                            mid = str(prow.get("message_id") or "")
                            raw_d = prow.get("data")
                            if isinstance(raw_d, str) and raw_d.startswith("{"):
                                try:
                                    d = json.loads(raw_d)
                                    if d.get("type") == "text" and d.get("text"):
                                        part_texts[mid].append(str(d["text"]))
                                except Exception:
                                    pass
                    by_sess: Dict[str, List[MessageRec]] = collections.defaultdict(list)
                    for mr in cur.execute("SELECT * FROM message"):
                        mrow = dict(zip(mcols, mr))
                        sid = str(mrow.get("session_id") or "")
                        mid = str(mrow.get("id") or "")
                        ts = parse_timestamp(mrow.get("time_created") or mrow.get("created_at"))
                        raw_d = mrow.get("data")
                        d = json.loads(raw_d) if isinstance(raw_d, str) and raw_d.startswith("{") else {}
                        role = str(d.get("role") or mrow.get("role") or "")
                        if role not in ("user", "assistant"):
                            continue
                        txt = "\n".join(part_texts.get(mid, [])) or extract_text_from_content(d.get("content"))
                        if role == "user":
                            txt = clean_user_text(txt)
                        if txt and ts:
                            model = normalize_model(d.get("modelID") or d.get("model"))
                            by_sess[sid].append(MessageRec(ts=ts, role=role, text=txt[:2000] if role == "user" else txt[:400], chars=len(txt), model=model))
                    for sid, msgs in by_sess.items():
                        msgs.sort(key=lambda m: m.ts)
                        sessions_by_id[sid] = SessionRec("opencode", "OpenCode", sid, stitle.get(sid, ""), sproj.get(sid, ""), False, msgs)
            except Exception:
                pass
            finally:
                con.close()

    # File-based storage fallback (older OpenCode versions)
    msg_dir = storage_dir / "message"
    if msg_dir.exists() and not sessions_by_id:
        for sdir in msg_dir.iterdir():
            if not sdir.is_dir():
                continue
            msgs = []
            for mf in sdir.glob("*.json"):
                if not file_matches_year_hint(mf, target_year):
                    continue
                try:
                    d = json.loads(mf.read_text(encoding="utf-8", errors="ignore"))
                    role = d.get("role")
                    ts = parse_timestamp((d.get("time") or {}).get("created") or d.get("createdAt"))
                    txt = extract_text_from_content(d.get("content") or d.get("summary", {}).get("title"))
                    if role == "user":
                        txt = clean_user_text(txt)
                    if role in ("user", "assistant") and txt and ts:
                        msgs.append(MessageRec(ts=ts, role=role, text=txt[:2000] if role == "user" else txt[:400], chars=len(txt), model=normalize_model(d.get("modelID"))))
                except Exception:
                    continue
            if msgs:
                msgs.sort(key=lambda m: m.ts)
                sessions_by_id[sdir.name] = SessionRec("opencode", "OpenCode", sdir.name, messages=msgs)

    return list(sessions_by_id.values()), meta


def collect_gemini_and_qwen_cli(
    source_id: str, label: str, base_dir: pathlib.Path, target_year: Optional[int], discovery_only: bool = False
) -> Tuple[List[SessionRec], Dict[str, Any]]:
    files: List[pathlib.Path] = []
    if base_dir.exists():
        for p in base_dir.rglob("*.json"):
            if "chats" in p.parts and file_matches_year_hint(p, target_year):
                files.append(p)
        for p in base_dir.rglob("*.jsonl"):
            if "projects" in p.parts and file_matches_year_hint(p, target_year):
                files.append(p)
    meta = {"source_id": source_id, "label": label, "files_found": len(files), "available": len(files) > 0}
    if discovery_only or not files:
        return [], meta

    sessions: List[SessionRec] = []
    for fp in files:
        msgs: List[MessageRec] = []
        sid = fp.stem
        try:
            if fp.suffix == ".json":
                obj = json.loads(fp.read_text(encoding="utf-8", errors="ignore"))
                sid = str(obj.get("sessionId") or sid)
                for m in obj.get("messages") or []:
                    if not isinstance(m, dict):
                        continue
                    t = str(m.get("type") or m.get("role") or "").lower()
                    role = "user" if t in ("user", "human") else ("assistant" if t in ("gemini", "model", "assistant", "qwen") else "")
                    if not role:
                        continue
                    ts = parse_timestamp(m.get("timestamp") or obj.get("startTime"))
                    txt = extract_text_from_content(m.get("content"))
                    if role == "user":
                        txt = clean_user_text(txt)
                    if txt and ts:
                        msgs.append(MessageRec(ts=ts, role=role, text=txt[:2000] if role == "user" else txt[:400], chars=len(txt), model=normalize_model(m.get("model"))))
            else:
                for line in iter_jsonl_lines(fp):
                    if not line.strip().startswith("{"):
                        continue
                    o = json.loads(line)
                    t = str(o.get("type") or o.get("role") or "").lower()
                    if t not in ("user", "assistant"):
                        continue
                    ts = parse_timestamp(o.get("timestamp"))
                    mobj = o.get("message") if isinstance(o.get("message"), dict) else o
                    txt = extract_text_from_content(mobj.get("content"))
                    if t == "user":
                        txt = clean_user_text(txt)
                    if txt and ts:
                        msgs.append(MessageRec(ts=ts, role=t, text=txt[:2000] if t == "user" else txt[:400], chars=len(txt), model=normalize_model(mobj.get("model"))))
        except Exception:
            continue
        if msgs:
            sessions.append(SessionRec(source_id, label, sid, messages=msgs))
    return sessions, meta


def collect_cline_family(target_year: Optional[int], discovery_only: bool = False) -> Tuple[List[SessionRec], Dict[str, Any]]:
    """Collect Cline, Roo Code, and Kilo Code task conversations across VS Code / Cursor / Windsurf / Trae."""
    ext_map = [
        ("saoudrizwan.claude-dev", "cline", "Cline"),
        ("rooveterinaryinc.roo-cline", "roo-code", "Roo Code"),
        ("kilocode.kilo-code", "kilo-code", "Kilo Code"),
    ]
    editors = ["Code", "Cursor", "Windsurf", "Trae", "Antigravity"]
    found_tasks: List[Tuple[str, str, pathlib.Path]] = []
    for base in get_app_support_dirs():
        for ed in editors:
            gs = base / ed / "User/globalStorage"
            if not gs.exists():
                continue
            for ext_id, sid_tag, label in ext_map:
                tdir = gs / ext_id / "tasks"
                if tdir.exists():
                    for task in tdir.iterdir():
                        if not task.is_dir():
                            continue
                        ui_f = task / "ui_messages.json"
                        api_f = task / "api_conversation_history.json"
                        cand = ui_f if ui_f.exists() else (api_f if api_f.exists() else None)
                        if cand and file_matches_year_hint(cand, target_year):
                            found_tasks.append((sid_tag, label, cand))

    meta = {"source_id": "cline-family", "label": "Cline / Roo / Kilo", "files_found": len(found_tasks), "available": len(found_tasks) > 0}
    if discovery_only or not found_tasks:
        return [], meta

    sessions: List[SessionRec] = []
    for sid_tag, label, cand in found_tasks:
        msgs: List[MessageRec] = []
        task_id = cand.parent.name
        try:
            data = json.loads(cand.read_text(encoding="utf-8", errors="ignore"))
            if not isinstance(data, list):
                continue
            if cand.name == "ui_messages.json":
                for item in data:
                    if not isinstance(item, dict):
                        continue
                    ts = parse_timestamp(item.get("ts"))
                    say = item.get("say")
                    text = str(item.get("text") or "").strip()
                    if not text or not ts:
                        continue
                    if say in ("task", "user_feedback"):
                        txt = clean_user_text(text)
                        if txt:
                            msgs.append(MessageRec(ts=ts, role="user", text=txt[:2000], chars=len(txt)))
                    elif say == "text":
                        msgs.append(MessageRec(ts=ts, role="assistant", text=text[:400], chars=len(text)))
            else:
                base_ts = parse_timestamp(task_id) or cand.stat().st_mtime
                for idx, item in enumerate(data):
                    role = item.get("role")
                    if role not in ("user", "assistant"):
                        continue
                    txt = extract_text_from_content(item.get("content"))
                    if role == "user":
                        txt = clean_user_text(txt)
                    if txt:
                        msgs.append(MessageRec(ts=base_ts + idx * 5, role=role, text=txt[:2000] if role == "user" else txt[:400], chars=len(txt)))
        except Exception:
            continue
        if msgs:
            sessions.append(SessionRec(sid_tag, label, f"{sid_tag}-{task_id}", messages=msgs))
    return sessions, meta


def collect_pi_style_jsonl(
    source_id: str, label: str, globs: List[pathlib.Path], target_year: Optional[int], discovery_only: bool = False
) -> Tuple[List[SessionRec], Dict[str, Any]]:
    """Collect Pi Agent, OpenClaw/QClaw, Goose, Factory Droid JSONL session logs."""
    files: List[pathlib.Path] = []
    for root in globs:
        if root.exists():
            for p in root.rglob("*.jsonl"):
                if p.name.endswith(".trajectory.jsonl"):
                    continue
                if file_matches_year_hint(p, target_year):
                    files.append(p)
    meta = {"source_id": source_id, "label": label, "files_found": len(files), "available": len(files) > 0}
    if discovery_only or not files:
        return [], meta

    sessions: List[SessionRec] = []
    for fp in files:
        msgs: List[MessageRec] = []
        sid = fp.stem
        project = ""
        current_model = ""
        try:
            for line in iter_jsonl_lines(fp):
                if not line.strip().startswith("{"):
                    continue
                o = json.loads(line)
                if o.get("cwd") and not project:
                    project = project_name_from_cwd(o.get("cwd"))
                m = normalize_model(o.get("model") or (o.get("message") or {}).get("model") if isinstance(o.get("message"), dict) else None)
                if m:
                    current_model = m
                msg = o.get("message") if isinstance(o.get("message"), dict) else o
                role = str(msg.get("role") or o.get("type") or "").lower()
                if role not in ("user", "assistant"):
                    continue
                ts = parse_timestamp(o.get("timestamp") or msg.get("timestamp") or o.get("created_at"))
                if not ts:
                    continue
                txt = extract_text_from_content(msg.get("content"))
                if role == "user":
                    txt = clean_user_text(txt)
                if txt:
                    msgs.append(MessageRec(ts=ts, role=role, text=txt[:2000] if role == "user" else txt[:400], chars=len(txt), model=current_model))
        except Exception:
            continue
        if msgs:
            sessions.append(SessionRec(source_id, label, sid, project=project, messages=msgs))
    return sessions, meta


def collect_lmstudio_and_jan(target_year: Optional[int], discovery_only: bool = False) -> Tuple[List[SessionRec], Dict[str, Any]]:
    home = pathlib.Path.home()
    lm_files: List[pathlib.Path] = []
    for d in [home / ".lmstudio/conversations", home / ".cache/lm-studio/conversations"]:
        if d.exists():
            for p in d.glob("*.json"):
                if file_matches_year_hint(p, target_year):
                    lm_files.append(p)
    jan_files: List[pathlib.Path] = []
    jan_dir = home / "jan/threads"
    if jan_dir.exists():
        for p in jan_dir.rglob("messages.jsonl"):
            if file_matches_year_hint(p, target_year):
                jan_files.append(p)

    total_f = len(lm_files) + len(jan_files)
    meta = {"source_id": "local-llm", "label": "LM Studio / Jan", "files_found": total_f, "available": total_f > 0}
    if discovery_only or not total_f:
        return [], meta

    sessions: List[SessionRec] = []
    for fp in lm_files:
        try:
            obj = json.loads(fp.read_text(encoding="utf-8", errors="ignore"))
            title = str(obj.get("name") or "")[:120]
            base_ts = parse_timestamp(obj.get("createdAt")) or fp.stat().st_mtime
            msgs = []
            for idx, m in enumerate(obj.get("messages") or []):
                versions = m.get("versions") or []
                v = versions[-1] if versions else m
                role = str(v.get("role") or m.get("role") or "").lower()
                if role not in ("user", "assistant"):
                    continue
                txt = extract_text_from_content(v.get("content"))
                ts = parse_timestamp(v.get("createdAt") or m.get("createdAt")) or (base_ts + idx * 10)
                if role == "user":
                    txt = clean_user_text(txt)
                if txt:
                    msgs.append(MessageRec(ts=ts, role=role, text=txt[:2000] if role == "user" else txt[:400], chars=len(txt), model=normalize_model(v.get("senderInfo", {}).get("senderName"))))
            if msgs:
                sessions.append(SessionRec("lm-studio", "LM Studio", fp.stem, title=title, messages=msgs))
        except Exception:
            continue

    for fp in jan_files:
        msgs = []
        try:
            for line in iter_jsonl_lines(fp):
                if not line.strip().startswith("{"):
                    continue
                o = json.loads(line)
                role = str(o.get("role") or "").lower()
                if role not in ("user", "assistant"):
                    continue
                ts = parse_timestamp(o.get("created_at") or o.get("created"))
                txt = extract_text_from_content(o.get("content"))
                if role == "user":
                    txt = clean_user_text(txt)
                if txt and ts:
                    msgs.append(MessageRec(ts=ts, role=role, text=txt[:2000] if role == "user" else txt[:400], chars=len(txt)))
        except Exception:
            continue
        if msgs:
            sessions.append(SessionRec("jan", "Jan", fp.parent.name, messages=msgs))

    return sessions, meta


# ---------------------------------------------------------------------------
# Web AI Export Parsers (ChatGPT, Claude.ai, DeepSeek, Gemini Takeout, Generic)
# ---------------------------------------------------------------------------

def parse_chatgpt_export_list(data: List[Any], source_override: Optional[Tuple[str, str]] = None) -> List[SessionRec]:
    """Parse ChatGPT (and DeepSeek mapping-compatible) conversations.json."""
    sessions: List[SessionRec] = []
    for idx, conv in enumerate(data):
        if not isinstance(conv, dict) or not isinstance(conv.get("mapping"), dict):
            continue
        mapping = conv["mapping"]
        sid = str(conv.get("id") or conv.get("conversation_id") or f"chatgpt-{idx}")
        title = str(conv.get("title") or "")[:120]
        conv_ts = parse_timestamp(conv.get("create_time") or conv.get("inserted_at"))
        is_deepseek = False
        msgs: List[MessageRec] = []

        for node in mapping.values():
            if not isinstance(node, dict):
                continue
            m = node.get("message")
            if not isinstance(m, dict):
                continue
            author = m.get("author") or {}
            role = str(author.get("role") or m.get("role") or "").lower()
            if role == "human":
                role = "user"
            if role not in ("user", "assistant"):
                continue
            meta = m.get("metadata") or {}
            model = normalize_model(meta.get("model_slug") or meta.get("default_model_slug") or m.get("model"))
            if "deepseek" in model.lower():
                is_deepseek = True
            ts = parse_timestamp(m.get("create_time") or m.get("inserted_at") or node.get("inserted_at")) or conv_ts
            if not ts:
                continue
            content = m.get("content")
            if isinstance(content, dict) and isinstance(content.get("parts"), list):
                txt = extract_text_from_content(content["parts"])
            else:
                txt = extract_text_from_content(content)
            if role == "user":
                txt = clean_user_text(txt)
            if txt:
                msgs.append(MessageRec(ts=ts, role=role, text=txt[:2000] if role == "user" else txt[:400], chars=len(txt), model=model))

        if msgs:
            msgs.sort(key=lambda x: x.ts)
            if source_override:
                s_id, s_lbl = source_override
            elif is_deepseek:
                s_id, s_lbl = "deepseek", "DeepSeek"
            else:
                s_id, s_lbl = "chatgpt", "ChatGPT"
            sessions.append(SessionRec(s_id, s_lbl, sid, title=title, messages=msgs))
    return sessions


def parse_claude_web_export_list(data: List[Any]) -> List[SessionRec]:
    """Parse Claude.ai official Privacy Export conversations.json."""
    sessions: List[SessionRec] = []
    for idx, conv in enumerate(data):
        if not isinstance(conv, dict) or not isinstance(conv.get("chat_messages"), list):
            continue
        sid = str(conv.get("uuid") or conv.get("id") or f"claude-web-{idx}")
        title = str(conv.get("name") or "")[:120]
        conv_ts = parse_timestamp(conv.get("created_at"))
        msgs: List[MessageRec] = []
        for cm in conv["chat_messages"]:
            if not isinstance(cm, dict):
                continue
            sender = str(cm.get("sender") or "").lower()
            role = "user" if sender in ("human", "user") else ("assistant" if sender in ("assistant", "claude") else "")
            if not role:
                continue
            ts = parse_timestamp(cm.get("created_at") or cm.get("updated_at")) or conv_ts
            if not ts:
                continue
            txt = cm.get("text") or extract_text_from_content(cm.get("content"))
            if role == "user":
                txt = clean_user_text(str(txt))
            else:
                txt = str(txt).strip()
            if txt:
                msgs.append(MessageRec(ts=ts, role=role, text=txt[:2000] if role == "user" else txt[:400], chars=len(txt), model=normalize_model(cm.get("model"))))
        if msgs:
            msgs.sort(key=lambda x: x.ts)
            sessions.append(SessionRec("claude-web", "Claude", sid, title=title, messages=msgs))
    return sessions


def parse_gemini_takeout_list(data: List[Any]) -> List[SessionRec]:
    """Parse Google Takeout Gemini Apps MyActivity.json."""
    by_day: Dict[str, List[MessageRec]] = collections.defaultdict(list)
    for item in data:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "")
        if not (title.startswith("Prompted ") or "Gemini" in str(item.get("header") or "")):
            continue
        ts = parse_timestamp(item.get("time"))
        if not ts:
            continue
        prompt = title[len("Prompted "):].strip() if title.startswith("Prompted ") else title
        prompt = clean_user_text(prompt)
        if not prompt:
            continue
        day_key = dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).strftime("%Y-%m-%d")
        by_day[day_key].append(MessageRec(ts=ts, role="user", text=prompt[:2000], chars=len(prompt), model="Gemini"))
        # Optional assistant snippet in safeHtmlItem
        for sh in item.get("safeHtmlItem") or []:
            if isinstance(sh, dict) and sh.get("html"):
                plain = re.sub(r"<[^>]+>", " ", str(sh["html"])).strip()
                if plain:
                    by_day[day_key].append(MessageRec(ts=ts + 2, role="assistant", text=plain[:400], chars=len(plain), model="Gemini"))
    sessions: List[SessionRec] = []
    for day_key, msgs in sorted(by_day.items()):
        msgs.sort(key=lambda x: x.ts)
        sessions.append(SessionRec("gemini-web", "Gemini", f"gemini-takeout-{day_key}", title=f"Gemini ({day_key})", messages=msgs))
    return sessions


def parse_generic_export_json(data: Any, label_hint: str = "Imported AI") -> List[SessionRec]:
    """Smart detector for ChatGPT, Claude.ai, DeepSeek, Gemini Takeout, Cherry Studio, Chatbox, or generic chat JSON."""
    if isinstance(data, dict):
        # Cherry Studio / Chatbox / wrapped exports
        for key in ("conversations", "sessions", "chats", "threads", "data", "topics"):
            if isinstance(data.get(key), list):
                return parse_generic_export_json(data[key], label_hint=label_hint)
        if isinstance(data.get("mapping"), dict):
            return parse_chatgpt_export_list([data])
        if isinstance(data.get("chat_messages"), list):
            return parse_claude_web_export_list([data])
        if isinstance(data.get("messages"), list):
            return parse_generic_export_json([data], label_hint=label_hint)
        return []

    if not isinstance(data, list) or not data:
        return []

    first = next((x for x in data if isinstance(x, dict)), None)
    if not first:
        return []

    if "mapping" in first:
        override = ("deepseek", "DeepSeek") if "deepseek" in label_hint.lower() else None
        return parse_chatgpt_export_list(data, source_override=override)
    if "chat_messages" in first:
        return parse_claude_web_export_list(data)
    if "header" in first and "time" in first and ("Gemini" in str(first.get("header")) or str(first.get("title", "")).startswith("Prompted ")):
        return parse_gemini_takeout_list(data)

    # Generic list of conversations with "messages" array (DeepSeek/Kimi/Doubao/Chatbox/custom)
    source_id = re.sub(r"[^a-z0-9\-]+", "-", label_hint.lower()).strip("-") or "imported"
    sessions: List[SessionRec] = []
    if "messages" in first:
        for idx, conv in enumerate(data):
            if not isinstance(conv, dict) or not isinstance(conv.get("messages"), list):
                continue
            sid = str(conv.get("id") or conv.get("uuid") or f"{source_id}-{idx}")
            title = str(conv.get("title") or conv.get("name") or "")[:120]
            conv_ts = parse_timestamp(conv.get("created_at") or conv.get("create_time") or conv.get("timestamp"))
            msgs: List[MessageRec] = []
            for midx, m in enumerate(conv["messages"]):
                if not isinstance(m, dict):
                    continue
                role = str(m.get("role") or m.get("sender") or "").lower()
                if role in ("human", "me"):
                    role = "user"
                elif role in ("bot", "ai", "model", "system"):
                    if role == "system":
                        continue
                    role = "assistant"
                if role not in ("user", "assistant"):
                    continue
                ts = parse_timestamp(m.get("timestamp") or m.get("created_at") or m.get("create_time") or m.get("time")) or (
                    (conv_ts + midx * 15) if conv_ts else None
                )
                if not ts:
                    continue
                txt = extract_text_from_content(m.get("content") or m.get("text"))
                if role == "user":
                    txt = clean_user_text(txt)
                if txt:
                    msgs.append(MessageRec(ts=ts, role=role, text=txt[:2000] if role == "user" else txt[:400], chars=len(txt), model=normalize_model(m.get("model"))))
            if msgs:
                sessions.append(SessionRec(source_id, label_hint, sid, title=title, messages=msgs))
        return sessions

    # Generic flat list of message objects [{timestamp, role, content, ...}]
    if "role" in first and ("content" in first or "text" in first):
        by_sess: Dict[str, List[MessageRec]] = collections.defaultdict(list)
        for m in data:
            if not isinstance(m, dict):
                continue
            role = str(m.get("role") or "").lower()
            if role == "human":
                role = "user"
            if role not in ("user", "assistant"):
                continue
            ts = parse_timestamp(m.get("timestamp") or m.get("created_at") or m.get("time"))
            if not ts:
                continue
            txt = extract_text_from_content(m.get("content") or m.get("text"))
            if role == "user":
                txt = clean_user_text(txt)
            if txt:
                sid = str(m.get("session_id") or m.get("conversation_id") or dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).strftime("%Y-%m-%d"))
                by_sess[sid].append(MessageRec(ts=ts, role=role, text=txt[:2000] if role == "user" else txt[:400], chars=len(txt), model=normalize_model(m.get("model"))))
        for sid, msgs in by_sess.items():
            msgs.sort(key=lambda x: x.ts)
            sessions.append(SessionRec(source_id, label_hint, sid, messages=msgs))
    return sessions


def infer_import_label(path: pathlib.Path) -> str:
    s = str(path).lower()
    for kw, lbl in [
        ("chatgpt", "ChatGPT"),
        ("openai", "ChatGPT"),
        ("claude", "Claude"),
        ("deepseek", "DeepSeek"),
        ("gemini", "Gemini"),
        ("takeout", "Gemini"),
        ("kimi", "Kimi"),
        ("doubao", "豆包"),
        ("qwen", "通义千问"),
        ("poe", "Poe"),
        ("perplexity", "Perplexity"),
        ("cherry", "Cherry Studio"),
        ("chatbox", "Chatbox"),
    ]:
        if kw in s:
            return lbl
    return path.stem[:24] or "Imported AI"


def collect_imported_path(path: pathlib.Path) -> List[SessionRec]:
    """Import a user-provided .zip, .json, .jsonl, .csv, .md, or directory of exported AI chats."""
    sessions: List[SessionRec] = []
    if not path.exists():
        return sessions

    if path.is_dir():
        for p in sorted(path.rglob("*")):
            if p.is_file() and p.suffix.lower() in (".json", ".jsonl", ".zip", ".csv", ".md"):
                if p.name.startswith("."):
                    continue
                sessions.extend(collect_imported_path(p))
        return sessions

    lbl = infer_import_label(path)
    suf = path.suffix.lower()
    try:
        if suf == ".zip":
            with zipfile.ZipFile(path, "r") as zf:
                for name in zf.namelist():
                    low = name.lower()
                    if low.endswith("conversations.json") or low.endswith("myactivity.json") or (low.endswith(".json") and "chat" in low):
                        with zf.open(name) as f:
                            raw = json.loads(f.read().decode("utf-8", errors="ignore"))
                            sessions.extend(parse_generic_export_json(raw, label_hint=lbl))
        elif suf == ".json":
            raw = json.loads(path.read_text(encoding="utf-8", errors="ignore"))
            sessions.extend(parse_generic_export_json(raw, label_hint=lbl))
        elif suf == ".jsonl":
            rows = []
            for line in iter_jsonl_lines(path):
                if line.strip().startswith("{"):
                    try:
                        rows.append(json.loads(line))
                    except Exception:
                        continue
            sessions.extend(parse_generic_export_json(rows, label_hint=lbl))
        elif suf == ".csv":
            with path.open("r", encoding="utf-8", errors="ignore", newline="") as f:
                rows = list(csv.DictReader(f))
            sessions.extend(parse_generic_export_json(rows, label_hint=lbl))
        elif suf == ".md":
            # Support Aider `.aider.chat.history.md` or dated Markdown chat logs
            txt = path.read_text(encoding="utf-8", errors="ignore")
            ts_cur = path.stat().st_mtime
            msgs: List[MessageRec] = []
            for block in re.split(r"(?=^#{1,4}\s+)", txt, flags=re.MULTILINE):
                m_dt = re.search(r"(20\d{2}-\d{2}-\d{2}[ T]\d{2}:\d{2}(?::\d{2})?)", block)
                if m_dt:
                    ts_cur = parse_timestamp(m_dt.group(1)) or ts_cur
                if block.startswith("#### "):
                    u = clean_user_text(block[5:].strip())
                    if u:
                        msgs.append(MessageRec(ts=ts_cur, role="user", text=u[:2000], chars=len(u)))
            if msgs:
                s_id = "aider" if "aider" in path.name.lower() else "markdown-import"
                s_lbl = "Aider" if s_id == "aider" else lbl
                sessions.append(SessionRec(s_id, s_lbl, path.stem, messages=msgs))
    except Exception:
        pass
    return sessions


# ---------------------------------------------------------------------------
# Keyword, Catchphrase & 4-Axis Personality Analytics
# ---------------------------------------------------------------------------

def extract_keywords_and_catchphrases(user_texts: Sequence[str], top_k_kw: int = 18, top_k_cp: int = 8) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    kw_counter: collections.Counter = collections.Counter()
    cp_counter: collections.Counter = collections.Counter()

    zh_token_re = re.compile(r"[\u4e00-\u9fff]{2,5}")
    en_token_re = re.compile(r"\b[A-Za-z][A-Za-z0-9_\-\.]{2,22}\b")

    for raw in user_texts:
        # Remove code blocks & URLs before NLP extraction
        cleaned = URL_RE.sub(" ", CODE_FENCE_RE.sub(" ", raw))
        # Count signature Chinese catchphrases
        for phrase in CATCHPHRASE_CANDIDATES:
            if phrase in cleaned:
                cp_counter[phrase] += 1

        # Extract meaningful English technical / topic terms
        for tok in en_token_re.findall(cleaned):
            low = tok.lower().strip("._-")
            if len(low) < 3 or low in EN_STOPWORDS or low.isdigit():
                continue
            if re.match(r"^[0-9a-f]{7,}$", low):
                continue
            kw_counter[tok if tok[0].isupper() and not tok.isupper() else low] += 1

        # Extract meaningful Chinese 2-4 char terms (sliding bigrams/trigrams on short segments)
        for seg in re.findall(r"[\u4e00-\u9fff]{2,10}", cleaned):
            if 2 <= len(seg) <= 4 and seg not in ZH_STOPWORDS:
                kw_counter[seg] += 1
            elif len(seg) > 4:
                # Prefer 2-char & 3-char meaningful slices
                for n in (2, 3):
                    for i in range(0, min(len(seg) - n + 1, 6), n):
                        sub = seg[i : i + n]
                        if sub not in ZH_STOPWORDS:
                            kw_counter[sub] += 1

    # Merge case variants for English terms
    merged: Dict[str, Tuple[str, int]] = {}
    for k, c in kw_counter.items():
        lk = k.lower()
        if lk in merged:
            prev_k, prev_c = merged[lk]
            merged[lk] = (k if k[0].isupper() else prev_k, prev_c + c)
        else:
            merged[lk] = (k, c)

    top_kw = [
        {"word": label, "count": cnt}
        for label, cnt in sorted(merged.values(), key=lambda x: (-x[1], x[0]))[:top_k_kw]
        if cnt >= 2
    ]
    top_cp = [
        {"phrase": p, "count": c}
        for p, c in cp_counter.most_common(top_k_cp)
        if c >= 2
    ]
    return top_kw, top_cp


PERSONALITY_CATALOG: Dict[str, Dict[str, str]] = {
    "NBPM": {"cn": "午夜跨模架构狂魔", "en": "THE MIDNIGHT ARCHITECT", "tagline": "凌晨两点还在多模型编队里手搓大工程，白天睡觉，夜里造世界。"},
    "NBPR": {"cn": "深夜稳健总设计师", "en": "THE NOCTURNAL SYSTEMS LEAD", "tagline": "夜色是最好的编译器，每天雷打不动和多个 AI 打磨长线作品。"},
    "NBLM": {"cn": "午夜专一爆肝宗师", "en": "THE LATE-NIGHT MONK", "tagline": "认准一位主力 AI 搭档，在深夜一波连发把复杂难题彻底打穿。"},
    "NBLR": {"cn": "暗夜深耕手艺人", "en": "THE NIGHT CRAFTSMAN", "tagline": "不爱频繁换工具，习惯在安静的夜晚把一件事慢慢雕到极致。"},
    "NSPM": {"cn": "凌晨闪电多线指挥官", "en": "THE 3AM COMMANDER", "tagline": "短平快指令横扫多个 AI 阵营，深夜冲刺效率拉满。"},
    "NSPR": {"cn": "夜行全能巡航手", "en": "THE NIGHT NAVIGATOR", "tagline": "习惯在夜里用高频短问串起各家 AI，日复一日稳步推进。"},
    "NSLM": {"cn": "午夜极速狙击手", "en": "THE MIDNIGHT SNIPER", "tagline": "盯准一个主力 AI 发起高密度快问快答，半夜十分钟解决大麻烦。"},
    "NSLR": {"cn": "深夜陪伴打卡官", "en": "THE NIGHTLY COMPANION", "tagline": "每晚和熟悉的那位 AI 聊上几轮，已是生活里最稳的仪式感。"},
    "DBPM": {"cn": "白昼多模超级造物主", "en": "THE POLYGLOT BUILDER", "tagline": "白天火力全开，排兵布阵调动多个 AI 一起啃最硬的长篇大项。"},
    "DBPR": {"cn": "全天候架构领航员", "en": "THE DAYLIGHT ARCHITECT", "tagline": "作息自律、思考深入，懂得把不同 AI 放在最擅长的位置长期协作。"},
    "DBLM": {"cn": "白昼重装攻坚王", "en": "THE DEEP-DIVE TITAN", "tagline": "把一个主力 AI 用到炉火纯青，一出手就是高密度爆发式产出。"},
    "DBLR": {"cn": "日光长跑思想家", "en": "THE STEADY THINKER", "tagline": "每天稳定深度对话，用清晰的上下文和一位老搭档慢慢沉淀复利。"},
    "DSPM": {"cn": "全平台极速驯兽师", "en": "THE HYPER-SWITCHER", "tagline": "哪里顺手切哪里，短句直给、密集出击，把 AI 玩成顺手的瑞士军刀。"},
    "DSPR": {"cn": "日常跨模灵感捕手", "en": "THE EVERYDAY EXPLORER", "tagline": "每天都在不同 AI 之间轻快穿梭，把琐碎问题与灵感随手落地。"},
    "DSLM": {"cn": "白昼连发闪电侠", "en": "THE RAPID SPRINTER", "tagline": "专一又果断，一旦进入心流就对着主力 AI 发起连珠炮式推进。"},
    "DSLR": {"cn": "极简效率节拍器", "en": "THE RHYTHM MINIMALIST", "tagline": "直击重点、细水长流，把一个顺手的 AI 融进了每天的工作节拍。"},
}


def compute_personality(
    hourly: List[int],
    avg_user_chars: float,
    top_app_share: float,
    active_days: int,
    peak_day_msgs: int,
    avg_active_day_msgs: float,
) -> Dict[str, Any]:
    total_h = sum(hourly) or 1
    night_ratio = sum(hourly[22:24] + hourly[0:5]) / total_h
    axis1 = "N" if night_ratio >= 0.25 else "D"

    axis2 = "B" if avg_user_chars >= 110 else "S"

    axis3 = "L" if top_app_share >= 0.72 else "P"

    burst_ratio = (peak_day_msgs / avg_active_day_msgs) if avg_active_day_msgs > 0 else 1.0
    axis4 = "M" if burst_ratio >= 3.2 else "R"

    code = f"{axis1}{axis2}{axis3}{axis4}"
    archetype = PERSONALITY_CATALOG.get(code, PERSONALITY_CATALOG["DBPM"])
    return {
        "code": code,
        "title_cn": archetype["cn"],
        "title_en": archetype["en"],
        "tagline": archetype["tagline"],
        "axes": [
            {
                "key": "chronotype",
                "code": axis1,
                "label": "夜行造物" if axis1 == "N" else "白昼主力",
                "metric": f"夜间活跃 {round(night_ratio * 100)}%",
                "pct": round(night_ratio * 100),
            },
            {
                "key": "prompt_depth",
                "code": axis2,
                "label": "长篇架构" if axis2 == "B" else "极速指令",
                "metric": f"均句 {round(avg_user_chars)} 字",
                "pct": min(100, round(avg_user_chars / 2.5)),
            },
            {
                "key": "ecosystem",
                "code": axis3,
                "label": "专一死忠" if axis3 == "L" else "跨模驯兽",
                "metric": f"主力占比 {round(top_app_share * 100)}%",
                "pct": round(top_app_share * 100),
            },
            {
                "key": "cadence",
                "code": axis4,
                "label": "爆肝冲刺" if axis4 == "M" else "稳定节拍",
                "metric": f"峰值 {burst_ratio:.1f}× 日均",
                "pct": min(100, round(burst_ratio * 20)),
            },
        ],
    }


def compute_longest_streak(day_keys: Sequence[str]) -> Dict[str, Any]:
    if not day_keys:
        return {"days": 0, "start": "", "end": ""}
    dates = sorted({dt.date.fromisoformat(d) for d in day_keys})
    best_len = 1
    best_start = dates[0]
    best_end = dates[0]
    cur_len = 1
    cur_start = dates[0]
    for i in range(1, len(dates)):
        if (dates[i] - dates[i - 1]).days == 1:
            cur_len += 1
        else:
            if cur_len > best_len:
                best_len, best_start, best_end = cur_len, cur_start, dates[i - 1]
            cur_len = 1
            cur_start = dates[i]
    if cur_len > best_len:
        best_len, best_start, best_end = cur_len, cur_start, dates[-1]
    return {"days": best_len, "start": best_start.isoformat(), "end": best_end.isoformat()}


def pick_representative_highlights(
    candidates: List[Dict[str, Any]], max_items: int = 18
) -> List[Dict[str, Any]]:
    """Select diverse, high-signal sanitized user highlights spread across days & projects."""
    if not candidates:
        return []
    # Prefer informative length (15..260 chars), distinct sessions/days, and include late-night / high-turn sessions
    scored: List[Tuple[float, Dict[str, Any]]] = []
    seen_norm: Set[str] = set()
    for c in candidates:
        txt = c["text"].strip()
        if len(txt) < 6:
            continue
        norm = re.sub(r"\s+", "", txt[:50]).lower()
        if norm in seen_norm:
            continue
        seen_norm.add(norm)
        score = 1.0
        if 15 <= len(txt) <= 180:
            score += 2.0
        if c.get("is_session_opener"):
            score += 2.5
        if c.get("session_turns", 0) >= 6:
            score += min(3.0, c["session_turns"] / 5.0)
        if c.get("is_late_night"):
            score += 1.2
        if c.get("title"):
            score += 1.0
        scored.append((score, c))

    scored.sort(key=lambda x: (-x[0], x[1]["date"]))
    chosen: List[Dict[str, Any]] = []
    day_budget: collections.Counter = collections.Counter()
    for _, item in scored:
        if day_budget[item["date"]] >= 2 and len(scored) > max_items:
            continue
        chosen.append(item)
        day_budget[item["date"]] += 1
        if len(chosen) >= max_items:
            break
    chosen.sort(key=lambda x: (x["date"], x["time"]))
    return chosen


# ---------------------------------------------------------------------------
# Claude account evidence. Retain only short, redacted phrases and local dates.
# ---------------------------------------------------------------------------

_CLAUDE = r"(?:claude(?:[ .-]?code|\.ai)?|anthropic|克劳德)"
_ACCOUNT = r"(?:账户|账号|帐号|组织|号)"
_WHEN = r"(?:(?:又一次|又|也|刚|已经|还是|突然|直接|再次|莫名其妙|莫名|今天|昨天|之前|以前|上周|上个月|前几天|刚才)\s*){0,5}"
_BAN = rf"{_WHEN}(?:(?:被|给|遭|让)\s*){{0,2}}(?:封(?:禁|号|停|了|过|掉|(?=$|[\s，,]))|停用|禁用|冻住|冻结|挂了)"
_PROVIDER = re.compile(_CLAUDE, re.I)
_PERSONAL_BAN = re.compile(
    rf"(?:我的?\s*{_WHEN}(?:那个|这个|用的|新买的|刚注册的|自己的)?\s*{_CLAUDE}\s*(?:的?\s*{_ACCOUNT}\s*)?{_BAN}"
    rf"|{_CLAUDE}\s*{_WHEN}(?:把|将|给)?\s*我的?\s*(?:{_ACCOUNT}\s*)?{_BAN}"
    rf"|我\s*{_WHEN}(?:被|让|遭)\s*{_CLAUDE}\s*{_BAN}"
    rf"|\b(?:my|our)\s+{_CLAUDE}\s+(?:pro\s+|max\s+)?(?:account|organization|org)?\s*"
    r"(?:(?:has|was|is|been|just|got|now|again|recently|permanently)\s+)*(?:banned|suspended|disabled|deactivated)\b"
    rf"|\b(?:I|we)\s+(?:got|was|were|have been)\s+(?:banned|suspended)\s+(?:by|from|on)\s+{_CLAUDE}"
    rf"|{_CLAUDE}\s+(?:just\s+)?(?:banned|suspended|disabled)\s+(?:me|my account|our account)\b)",
    re.I,
)
_DISABLED_ERROR = re.compile(
    r"\b(?:your |this |the )?(?:account|organi[sz]ation|org)(?:[ _-]+(?:has|been|was|is|permanently|temporarily))*"
    r"[ _-]+(?:disabled|suspended|deactivated|banned)\b"
    r"|(?:您的?|你的?|该|此)?(?:账户|账号|帐号|组织)(?:已|被|遭|暂时|永久)*(?:禁用|封禁|停用|冻结)", re.I,
)
_NON_EVENT = re.compile(
    r"假如|假设|如果|可能|担心|是否|要是|并未|还没|没有|从未|从没|没被|未被|不会被|不是|避免|会不会|别人|朋友|网友|"
    r"新闻|转发|网传|示例|举例|模拟|测试用例|写一篇|帮我写|翻译|封号检测|封号雷达|"
    r"\b(?:if|not|never|without|hypothetical|example|avoid|prevent|would|might|could|article|news|quoted?|friend|translate)\b", re.I,
)
_LOG_TIME = re.compile(r"^\s*\[?(\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)?)")
_API_FAILURE = re.compile(r"^\s*(?:\[?(?:api[ _-]?)?error\b|(?:401|403)\b|permission_error\b|\{\s*\"(?:type|error)\")", re.I)
_LOG_PROMPT = re.compile(r"prompt|user message|tool_result|<user_request>|\[USER\]|\"role\"\s*:\s*\"user\"", re.I)


def _project_failure(line: str) -> Tuple[Optional[float], str]:
    obj = json.loads(line)
    if not isinstance(obj, dict) or obj.get("type") == "user" or obj.get("isSidechain"):
        return None, ""
    msg = obj.get("message") or {}
    content = extract_text_from_content(msg.get("content", msg)) if isinstance(msg, dict) else str(msg)
    structured = (obj.get("isApiErrorMessage") or obj.get("subtype") in ("api_error", "error")
                  or obj.get("type") == "error")
    failure = obj.get("error") or obj.get("apiError") or (obj.get("cause") if structured else None)
    detail = json.dumps(failure, ensure_ascii=False) if failure and not isinstance(failure, bool) else ""
    if structured or _API_FAILURE.search(content):
        detail += " " + content
    return parse_timestamp(obj.get("timestamp")), detail


def claude_log_errors(tz: dt.tzinfo, root: Optional[pathlib.Path] = None) -> Iterable[Tuple[float, str, str]]:
    """Read structured API failures, never arbitrary assistant prose or user turns."""
    root = root or pathlib.Path.home() / ".claude"
    for source, files in (("claude-debug", (root / "debug").glob("*.txt")),
                          ("claude-project", (root / "projects").rglob("*.jsonl"))):
        for path in sorted(files):
            if path.is_symlink() or not path.is_file():
                continue
            try:
                with path.open(encoding="utf-8", errors="replace") as stream:
                    for line in stream:
                        if not _DISABLED_ERROR.search(line):
                            continue
                        if source == "claude-debug":
                            stamp = _LOG_TIME.match(line)
                            if not stamp:
                                continue
                            try:
                                value = dt.datetime.fromisoformat(stamp[1].replace("Z", "+00:00"))
                            except ValueError:
                                continue
                            ts = (value if value.tzinfo else value.replace(tzinfo=tz)).timestamp()
                            detail = line[stamp.end():].strip("] ")
                            if not (re.search(r"\berror\b|failed|permission_error|\b(?:401|403)\b|account_suspended", detail, re.I)
                                    or _DISABLED_ERROR.match(detail) or _API_FAILURE.search(detail)):
                                continue
                        else:
                            try:
                                ts, detail = _project_failure(line)
                            except (ValueError, OverflowError, RecursionError):
                                continue
                        match = _DISABLED_ERROR.search(detail)
                        if ts and match and not _LOG_PROMPT.search(detail) and not _NON_EVENT.search(detail[:match.end()]):
                            yield ts, source, match.group()
            except (OSError, ValueError, OverflowError):
                continue


def detect_claude_bans(sessions: Iterable[SessionRec], year: Optional[int], tz: dt.tzinfo,
                       log_errors: Iterable[Tuple[float, str, str]] = (),
                       manual_override: Optional[int] = None, cutoff: Optional[float] = None) -> Dict[str, Any]:
    """Cluster evidence within 72 hours of the first report, independent of totals."""
    hits: Dict[Tuple[float, str], Tuple[str, str, str]] = {}

    def add(ts: float, source: str, kind: str, snippet: str) -> None:
        if cutoff is not None and ts > cutoff:
            return
        try:
            when = dt.datetime.fromtimestamp(ts, tz=tz)
        except (OSError, ValueError, OverflowError):
            return
        if year and when.year != year:
            return
        safe = " ".join(redact_text(snippet, redact_pii=True).split())[:96]
        hits.setdefault((ts, safe.casefold()), (source, kind, safe))

    for ts, source, snippet in log_errors:
        add(ts, source, "error_log", snippet)
    for session in sessions:
        if session.is_subagent:
            continue
        claude_source = session.source_id in ("claude-code", "claude-web", "claude")
        for message in session.messages:
            text = message.text
            if not text or not (claude_source or _PROVIDER.search(text)):
                continue
            if message.role != "user":
                if message.role in ("assistant", "error") and (message.role == "error" or _API_FAILURE.search(text)):
                    match = _DISABLED_ERROR.search(text)
                    if match and not _LOG_PROMPT.search(text) and not _NON_EVENT.search(text[:match.start()]):
                        add(message.ts, session.source_id, "error_log", match.group())
                continue
            for statement in re.split(r"[。！？!?\n]|(?<=\.)\s+", text):
                if not statement.strip() or _NON_EVENT.search(statement):
                    continue
                match = _PERSONAL_BAN.search(statement)
                if not match:
                    error = _DISABLED_ERROR.search(statement)
                    if not error:
                        continue
                    window = statement[max(0, error.start()-80):error.end()+40]
                    if not (claude_source or _PROVIDER.search(window)):
                        continue
                    if not (_API_FAILURE.search(statement) or re.search(r"报错|错误|API error|\b403\b|我(?:的|这边)", window, re.I)
                            or re.fullmatch(rf"(?:{_CLAUDE}\s*[:：]?\s*)?account_suspended", statement.strip(), re.I)
                            or re.fullmatch(rf"(?:{_CLAUDE}\s*[:：]?\s*)?(?:your |this )?(?:account|organization) has been "
                                            r"(?:disabled|suspended)\.?", statement.strip(), re.I)):
                        continue
                    match = error
                add(message.ts, session.source_id, "chat", match.group())
                break

    incidents: List[Dict[str, str]] = []
    start = None
    for (ts, _), (source, kind, snippet) in sorted(hits.items()):
        event = {"date": dt.datetime.fromtimestamp(ts, tz=tz).date().isoformat(),
                 "source": source, "kind": kind, "snippet": snippet}
        if start is None or ts - start > 3 * 86400:
            incidents.append(event)
            start = ts
        elif kind == "error_log" and incidents[-1]["kind"] == "chat":
            incidents[-1] = event
    errors = sum(kind == "error_log" for _, kind, _ in hits.values())
    return {"detected_incidents": len(incidents), "confirmed_error_logs": errors,
            "chat_mentions": len(hits)-errors, "manual_override": manual_override, "incidents": incidents}


# ---------------------------------------------------------------------------
# Aggregation Pipeline
# ---------------------------------------------------------------------------

def aggregate_year(
    all_sessions: List[SessionRec],
    year_arg: str,
    tz: dt.tzinfo,
    source_inventory: List[Dict[str, Any]],
    redact_pii: bool = False,
    include_subagents: bool = False,
    max_samples_per_month: int = 18,
    user_name: str = "",
    claude_errors: Iterable[Tuple[float, str, str]] = (),
    claude_bans: Optional[int] = None,
    cutoff: Optional[float] = None,
) -> Dict[str, Any]:
    # Count subagent sessions first
    subagent_sessions_total = sum(1 for s in all_sessions if s.is_subagent)
    active_sessions = all_sessions if include_subagents else [s for s in all_sessions if not s.is_subagent]

    # Determine available years across all messages
    year_counts: collections.Counter = collections.Counter()
    for s in active_sessions:
        for m in s.messages:
            y = dt.datetime.fromtimestamp(m.ts, tz=tz).year
            if 2020 <= y <= 2035:
                year_counts[y] += 1

    now_year = dt.datetime.now(tz=tz).year
    if year_arg == "all":
        target_year: Optional[int] = None
        year_label = "ALL-TIME"
    elif year_arg == "auto":
        if year_counts.get(now_year, 0) >= 5:
            target_year = now_year
        elif year_counts:
            target_year = year_counts.most_common(1)[0][0]
        else:
            target_year = now_year
        year_label = str(target_year)
    else:
        target_year = int(year_arg)
        year_label = str(target_year)

    # Filter messages into target year and compute global + monthly stats
    global_user_msgs = 0
    global_asst_msgs = 0
    global_user_chars = 0
    global_asst_chars = 0
    global_total_chars = 0
    global_tokens_in = 0
    global_tokens_out = 0
    global_sessions_count = 0

    app_msg_counter: collections.Counter = collections.Counter()
    app_sess_counter: collections.Counter = collections.Counter()
    app_labels: Dict[str, str] = {}
    model_counter: collections.Counter = collections.Counter()
    project_msg_counter: collections.Counter = collections.Counter()
    project_sess_counter: collections.Counter = collections.Counter()

    daily_msgs: collections.Counter = collections.Counter()
    daily_sessions: Dict[str, Set[str]] = collections.defaultdict(set)
    daily_apps: Dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    daily_topics: Dict[str, List[str]] = collections.defaultdict(list)
    hourly_msgs = [0] * 24
    weekday_msgs = [0] * 7  # 0=Mon .. 6=Sun

    all_user_texts: List[str] = []
    late_night_moments: List[Dict[str, Any]] = []
    longest_session_global: Dict[str, Any] = {"turns": 0}
    opening_chat: Optional[Dict[str, Any]] = None
    project_days: Dict[str, Set[str]] = collections.defaultdict(set)
    project_first: Dict[str, Dict[str, Any]] = {}
    project_dates_sorted: Dict[str, Set[str]] = collections.defaultdict(set)
    app_months: Dict[str, Set[int]] = collections.defaultdict(set)
    app_days: Dict[str, Set[str]] = collections.defaultdict(set)
    model_months: Dict[str, Set[int]] = collections.defaultdict(set)
    model_days: Dict[str, Set[str]] = collections.defaultdict(set)
    session_catalog: List[Dict[str, Any]] = []

    # Seasonal buckets: spring(3-5), summer(6-8), autumn(9-11), winter(12,1,2)
    season_defs = [
        ("spring", "春天", "SPRING", (3, 4, 5)),
        ("summer", "夏天", "SUMMER", (6, 7, 8)),
        ("autumn", "秋天", "AUTUMN", (9, 10, 11)),
        ("winter", "冬天", "WINTER", (12, 1, 2)),
    ]
    month_to_season = {m_i: s_id for s_id, _, _, ms in season_defs for m_i in ms}
    s_buckets: Dict[str, Dict[str, Any]] = {
        s_id: {
            "id": s_id,
            "label_cn": s_cn,
            "label_en": s_en,
            "messages": 0,
            "sessions": 0,
            "apps": collections.Counter(),
            "projects": collections.Counter(),
            "models": collections.Counter(),
            "keywords": [],
            "top_session": {"turns": 0},
        }
        for s_id, s_cn, s_en, _ in season_defs
    }

    # Per-month buckets "01" .. "12"
    m_buckets: Dict[str, Dict[str, Any]] = {}
    for m_idx in range(1, 13):
        mk = f"{m_idx:02d}"
        m_buckets[mk] = {
            "month": m_idx,
            "key": mk,
            "sessions": 0,
            "user_messages": 0,
            "assistant_messages": 0,
            "total_messages": 0,
            "user_chars": 0,
            "assistant_chars": 0,
            "total_chars": 0,
            "tokens_in": 0,
            "tokens_out": 0,
            "days": set(),
            "daily_msgs": collections.Counter(),
            "apps": collections.Counter(),
            "models": collections.Counter(),
            "projects": collections.Counter(),
            "hourly": [0] * 24,
            "late_night_count": 0,
            "night_messages": 0,
            "user_texts": [],
            "candidates": [],
            "longest_session": {"turns": 0},
        }

    for s in active_sessions:
        y_msgs = []
        for m in s.messages:
            loc = dt.datetime.fromtimestamp(m.ts, tz=tz)
            if target_year is not None and loc.year != target_year:
                continue
            y_msgs.append((loc, m))
        if not y_msgs:
            continue

        y_msgs.sort(key=lambda x: x[0])
        global_sessions_count += 1
        app_labels[s.source_id] = s.source_label
        app_sess_counter[s.source_id] += 1
        if s.project:
            project_sess_counter[s.project] += 1

        sess_months: Set[str] = set()
        sess_seasons: Set[str] = set()
        sess_user_turns = sum(1 for _, m in y_msgs if m.role == "user")
        sess_duration_min = round((y_msgs[-1][0] - y_msgs[0][0]).total_seconds() / 60.0, 1)
        first_user_clean = ""
        sess_has_late = False

        for idx_m, (loc, m) in enumerate(y_msgs):
            mk = f"{loc.month:02d}"
            mb = m_buckets[mk]
            day_s = loc.strftime("%Y-%m-%d")
            time_s = loc.strftime("%H:%M")
            sk = month_to_season[loc.month]
            sb = s_buckets[sk]

            if mk not in sess_months:
                sess_months.add(mk)
                mb["sessions"] += 1
            if sk not in sess_seasons:
                sess_seasons.add(sk)
                sb["sessions"] += 1

            mb["days"].add(day_s)
            mb["daily_msgs"][day_s] += 1
            mb["total_messages"] += 1
            mb["total_chars"] += m.chars
            mb["tokens_in"] += m.tokens_in
            mb["tokens_out"] += m.tokens_out
            mb["apps"][s.source_id] += 1
            mb["hourly"][loc.hour] += 1
            is_late = (loc.hour, loc.minute) <= (5, 30)
            if loc.hour >= 22 or is_late:
                mb["night_messages"] += 1

            sb["messages"] += 1
            sb["apps"][s.source_id] += 1
            app_months[s.source_id].add(loc.month)
            app_days[s.source_id].add(day_s)

            global_total_chars += m.chars
            global_tokens_in += m.tokens_in
            global_tokens_out += m.tokens_out
            app_msg_counter[s.source_id] += 1
            daily_msgs[day_s] += 1
            daily_sessions[day_s].add(s.session_id)
            daily_apps[day_s][s.source_label] += 1
            hourly_msgs[loc.hour] += 1
            weekday_msgs[loc.weekday()] += 1

            if s.project:
                project_msg_counter[s.project] += 1
                mb["projects"][s.project] += 1
                sb["projects"][s.project] += 1
                project_days[s.project].add(day_s)
                project_dates_sorted[s.project].add(day_s)
                if s.project not in project_first or loc.timestamp() < project_first[s.project]["ts"]:
                    project_first[s.project] = {"ts": loc.timestamp(), "date": day_s, "time": time_s, "app": s.source_label}
            if m.model:
                model_counter[m.model] += 1
                mb["models"][m.model] += 1
                sb["models"][m.model] += 1
                model_months[m.model].add(loc.month)
                model_days[m.model].add(day_s)

            if m.role == "user":
                global_user_msgs += 1
                global_user_chars += m.chars
                mb["user_messages"] += 1
                mb["user_chars"] += m.chars

                safe_txt = redact_text(m.text, redact_pii=redact_pii)
                is_opener = not first_user_clean
                if is_opener:
                    first_user_clean = safe_txt[:140]
                    if s.title or s.project or first_user_clean:
                        daily_topics[day_s].append(redact_text(s.title or s.project or first_user_clean[:60], redact_pii))

                # A short greeting can be the genuine first message of the year.
                if safe_txt.strip():
                    if opening_chat is None or loc.timestamp() < opening_chat["ts"]:
                        opening_chat = {
                            "ts": loc.timestamp(),
                            "date": day_s,
                            "time": time_s,
                            "month": loc.month,
                            "app": s.source_label,
                            "model": m.model,
                            "project": s.project,
                            "title": redact_text(s.title, redact_pii=redact_pii)[:80],
                            "snippet": safe_txt.replace("\n", " ")[:120],
                        }

                all_user_texts.append(safe_txt)
                mb["user_texts"].append(safe_txt)
                sb["keywords"].append(safe_txt)

                if is_late:
                    sess_has_late = True
                    mb["late_night_count"] += 1
                    late_night_moments.append(
                        {
                            "date": day_s,
                            "time": time_s,
                            "hour_float": round(loc.hour + loc.minute / 60.0, 2),
                            "app": s.source_label,
                            "project": s.project,
                            "title": redact_text(s.title, redact_pii=redact_pii)[:80],
                            "snippet": safe_txt.replace("\n", " ")[:120],
                        }
                    )

                mb["candidates"].append(
                    {
                        "date": day_s,
                        "time": time_s,
                        "app": s.source_label,
                        "project": s.project,
                        "title": redact_text(s.title, redact_pii=redact_pii)[:80],
                        "text": safe_txt.replace("\n", " ")[:180],
                        "is_session_opener": is_opener,
                        "session_turns": sess_user_turns,
                        "is_late_night": is_late,
                    }
                )
            else:
                mb["assistant_messages"] += 1
                mb["assistant_chars"] += m.chars
                global_asst_msgs += 1
                global_asst_chars += m.chars

        # Track longest marathon session globally, per month, per season & in mixtape catalog
        first_mk = f"{y_msgs[0][0].month:02d}"
        first_sk = month_to_season[y_msgs[0][0].month]
        clean_title = redact_text(s.title, redact_pii=redact_pii)[:90] or first_user_clean.replace("\n", " ")[:70]
        sess_summary = {
            "date": y_msgs[0][0].strftime("%Y-%m-%d"),
            "time": y_msgs[0][0].strftime("%H:%M"),
            "month": y_msgs[0][0].month,
            "turns": sess_user_turns,
            "messages": len(y_msgs),
            "duration_min": sess_duration_min,
            "app": s.source_label,
            "project": s.project,
            "title": clean_title,
            "is_late": sess_has_late,
        }
        if sess_user_turns > longest_session_global.get("turns", 0):
            longest_session_global = sess_summary
        if sess_user_turns > m_buckets[first_mk]["longest_session"].get("turns", 0):
            m_buckets[first_mk]["longest_session"] = sess_summary
        if sess_user_turns > s_buckets[first_sk]["top_session"].get("turns", 0):
            s_buckets[first_sk]["top_session"] = sess_summary
        if sess_user_turns >= 1 and clean_title:
            session_catalog.append(sess_summary)

    total_messages = global_user_msgs + global_asst_msgs
    est_tokens = (global_tokens_in + global_tokens_out) if (global_tokens_in + global_tokens_out) > 0 else int(global_total_chars * 0.65)
    active_days_count = len(daily_msgs)
    streak = compute_longest_streak(list(daily_msgs.keys()))

    # Busiest single day
    busiest_day: Dict[str, Any] = {"date": "", "messages": 0, "sessions": 0, "top_app": "", "topics": []}
    if daily_msgs:
        bday, bcnt = daily_msgs.most_common(1)[0]
        busiest_day = {
            "date": bday,
            "messages": bcnt,
            "sessions": len(daily_sessions[bday]),
            "top_app": daily_apps[bday].most_common(1)[0][0] if daily_apps[bday] else "",
            "topics": list(dict.fromkeys(t for t in daily_topics[bday] if t))[:5],
        }

    # Latest night-owl moments (sort by latest into the night 00:00..05:30, preferring ~02:00..04:59)
    late_night_moments.sort(key=lambda x: (-x["hour_float"], x["date"]))
    dedup_late: List[Dict[str, Any]] = []
    seen_late_days: Set[str] = set()
    for lm in late_night_moments:
        if lm["date"] in seen_late_days:
            continue
        seen_late_days.add(lm["date"])
        dedup_late.append(lm)
        if len(dedup_late) >= 5:
            break

    top_apps = [
        {
            "id": sid,
            "label": app_labels.get(sid, sid),
            "messages": cnt,
            "sessions": app_sess_counter[sid],
            "active_months": sorted(app_months[sid]),
            "share": round(cnt / total_messages, 4) if total_messages else 0.0,
        }
        for sid, cnt in app_msg_counter.most_common(10)
    ]

    total_model_hits = sum(model_counter.values()) or 1
    top_models = [
        {"model": m, "count": c, "share": round(c / total_model_hits, 4)}
        for m, c in model_counter.most_common(10)
    ]

    top_projects = [
        {"name": p, "messages": c, "sessions": project_sess_counter[p]}
        for p, c in project_msg_counter.most_common(12)
    ]

    top_keywords, top_catchphrases = extract_keywords_and_catchphrases(all_user_texts)

    avg_user_chars = (global_user_chars / global_user_msgs) if global_user_msgs else 0.0
    top_app_share = top_apps[0]["share"] if top_apps else 1.0
    avg_day_msgs = (total_messages / active_days_count) if active_days_count else 0.0
    personality = compute_personality(
        hourly=hourly_msgs,
        avg_user_chars=avg_user_chars,
        top_app_share=top_app_share,
        active_days=active_days_count,
        peak_day_msgs=busiest_day["messages"],
        avg_active_day_msgs=avg_day_msgs,
    )

    # Finalize 12 months
    months_out: List[Dict[str, Any]] = []
    prev_active_msgs: Optional[int] = None
    active_months_count = 0
    peak_month = {"month": 0, "key": "", "messages": 0}

    for m_idx in range(1, 13):
        mk = f"{m_idx:02d}"
        mb = m_buckets[mk]
        mtotal = mb["total_messages"]
        is_active = mtotal > 0
        if is_active:
            active_months_count += 1
        if mtotal > peak_month["messages"]:
            peak_month = {"month": m_idx, "key": mk, "messages": mtotal}

        mom_pct: Optional[int] = None
        if is_active and prev_active_msgs and prev_active_msgs > 0:
            mom_pct = round(((mtotal - prev_active_msgs) / prev_active_msgs) * 100)
        if is_active:
            prev_active_msgs = mtotal

        m_peak_day = {"date": "", "messages": 0}
        if mb["daily_msgs"]:
            pd, pc = mb["daily_msgs"].most_common(1)[0]
            m_peak_day = {"date": pd, "messages": pc}

        m_peak_hour = max(range(24), key=lambda h: mb["hourly"][h]) if is_active else 0
        m_apps = [
            {
                "id": sid,
                "label": app_labels.get(sid, sid),
                "messages": c,
                "share": round(c / mtotal, 4) if mtotal else 0.0,
            }
            for sid, c in mb["apps"].most_common(5)
        ]
        m_model_total = sum(mb["models"].values()) or 1
        m_models = [
            {"model": m, "count": c, "share": round(c / m_model_total, 4)}
            for m, c in mb["models"].most_common(4)
        ]
        m_projects = [{"name": p, "messages": c} for p, c in mb["projects"].most_common(5)]
        m_kw, m_cp = extract_keywords_and_catchphrases(mb["user_texts"], top_k_kw=10, top_k_cp=4)
        m_tokens = (mb["tokens_in"] + mb["tokens_out"]) if (mb["tokens_in"] + mb["tokens_out"]) > 0 else int(mb["total_chars"] * 0.65)
        highlights = pick_representative_highlights(mb["candidates"], max_items=max_samples_per_month)

        months_out.append(
            {
                "month": m_idx,
                "key": mk,
                "active": is_active,
                "sessions": mb["sessions"],
                "user_messages": mb["user_messages"],
                "assistant_messages": mb["assistant_messages"],
                "total_messages": mtotal,
                "user_chars": mb["user_chars"],
                "assistant_chars": mb["assistant_chars"],
                "total_chars": mb["total_chars"],
                "estimated_tokens": m_tokens,
                "active_days": len(mb["days"]),
                "mom_delta_pct": mom_pct,
                "peak_day": m_peak_day,
                "peak_hour": m_peak_hour,
                "late_night_count": mb["late_night_count"],
                "night_messages": mb["night_messages"],
                "top_apps": m_apps,
                "top_models": m_models,
                "top_projects": m_projects,
                "top_keywords": m_kw,
                "top_catchphrases": m_cp,
                "longest_session": mb["longest_session"],
                "sample_highlights": highlights,
            }
        )

    peak_hour_global = max(range(24), key=lambda h: hourly_msgs[h]) if total_messages else 0
    weekday_names = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
    peak_weekday_idx = max(range(7), key=lambda w: weekday_msgs[w]) if total_messages else 0

    # Story metrics retain the v2 keys for existing editorial files.
    # 1. First Obsession (Side B of Opening Chat): earliest project revisited across >= 2 days (or top multi-day project)
    first_obsession: Dict[str, Any] = {}
    multi_day_projs = [
        (project_first[p]["ts"], p, len(project_days[p]), project_msg_counter[p])
        for p in project_days
        if len(project_days[p]) >= 2 and p in project_first
    ]
    multi_day_projs.sort(key=lambda x: (x[0], -x[3]))
    if multi_day_projs:
        _, fp_name, fp_days, fp_msgs = multi_day_projs[0]
        pf = project_first[fp_name]
        first_obsession = {
            "name": fp_name,
            "first_date": pf["date"],
            "first_time": pf["time"],
            "app": pf["app"],
            "days": fp_days,
            "messages": fp_msgs,
        }
    elif longest_session_global.get("turns", 0) > 0:
        first_obsession = {
            "name": longest_session_global.get("project") or longest_session_global.get("title", "")[:32],
            "first_date": longest_session_global.get("date", ""),
            "first_time": longest_session_global["time"],
            "app": longest_session_global.get("app", ""),
            "days": 1,
            "messages": longest_session_global.get("messages", 0),
        }

    # 2. Hidden Companion (Monthly Side B): app or model that was NEVER #1 in any active month, yet appeared in the most months/days
    monthly_champions: Set[str] = set()
    monthly_model_champions: Set[str] = set()
    # Include ties, even if more than five apps shared the top spot.
    for bucket in m_buckets.values():
        for field, champions in (("apps", monthly_champions), ("models", monthly_model_champions)):
            counts = bucket[field]
            maximum = max(counts.values(), default=0)
            champions.update(item for item, count in counts.items() if count == maximum)

    hidden_companion: Dict[str, Any] = {}
    non_champ_apps = [
        (len(app_months[sid]), len(app_days[sid]), app_msg_counter[sid], sid)
        for sid in app_months
        if sid not in monthly_champions and app_msg_counter[sid] >= 3
    ]
    non_champ_apps.sort(reverse=True)
    if non_champ_apps:
        hm, hd, hcnt, hsid = non_champ_apps[0]
        hidden_companion = {
            "kind": "AI 软件",
            "name": app_labels.get(hsid, hsid),
            "months": hm,
            "days": hd,
            "messages": hcnt,
        }
    else:
        non_champ_models = [
            (len(model_months[md]), len(model_days[md]), model_counter[md], md)
            for md in model_months
            if md not in monthly_model_champions and model_counter[md] >= 3
        ]
        non_champ_models.sort(reverse=True)
        if non_champ_models:
            hm, hd, hcnt, hmd = non_champ_models[0]
            hidden_companion = {"kind": "模型", "name": hmd, "months": hm, "days": hd, "messages": hcnt}

    # 3. Rising Trend (Early vs Late active period share surge — for Top3 Note B-Side)
    rising_shift: Dict[str, Any] = {}
    active_ms = [m for m in months_out if m["active"]]
    if len(active_ms) >= 2:
        mid = len(active_ms) // 2
        early_ms, late_ms = active_ms[:mid], active_ms[mid:]
        e_tot = sum(m["total_messages"] for m in early_ms) or 1
        l_tot = sum(m["total_messages"] for m in late_ms) or 1
        e_apps: collections.Counter = collections.Counter()
        l_apps: collections.Counter = collections.Counter()
        for m in early_ms:
            e_apps.update(m_buckets[m["key"]]["apps"])
        for m in late_ms:
            l_apps.update(m_buckets[m["key"]]["apps"])
        best_gain = 0.0
        for sid in sorted(l_apps):
            es = e_apps[sid] / e_tot
            ls = l_apps[sid] / l_tot
            gain = ls - es
            if gain > best_gain and l_apps[sid] >= 5:
                best_gain = gain
                rising_shift = {
                    "name": app_labels.get(sid, sid),
                    "early_pct": round(es * 100, 1),
                    "late_pct": round(ls * 100, 1),
                    "early_span": f"{early_ms[0]['key']}–{early_ms[-1]['key']}月",
                    "late_span": f"{late_ms[0]['key']}–{late_ms[-1]['key']}月",
                }

    # 4. Four seasons (Spring / Summer / Autumn / Winter)
    seasons_out: List[Dict[str, Any]] = []
    for s_id, s_cn, s_en, _ in season_defs:
        sb = s_buckets[s_id]
        top_a = app_labels.get(sb["apps"].most_common(1)[0][0], "") if sb["apps"] else ""
        top_p = sb["projects"].most_common(1)[0][0] if sb["projects"] else ""
        skw, _ = extract_keywords_and_catchphrases(sb["keywords"], top_k_kw=4, top_k_cp=1)
        seasons_out.append(
            {
                "id": s_id,
                "label_cn": s_cn,
                "label_en": s_en,
                "active": sb["messages"] > 0,
                "messages": sb["messages"],
                "sessions": sb["sessions"],
                "top_app": top_a,
                "top_project": top_p or (skw[0]["word"] if skw else ""),
                "top_model": sb["models"].most_common(1)[0][0] if sb["models"] else "",
                "top_session": sb["top_session"],
            }
        )

    # 5. Reunion Moment (Calendar B-Side): project with longest quiet gap (>= 10 days) before coming back
    reunion: Dict[str, Any] = {}
    best_gap = 0
    for pname, dset in project_dates_sorted.items():
        if len(dset) < 2:
            continue
        dsorted = sorted(dt.date.fromisoformat(d) for d in dset)
        for i in range(1, len(dsorted)):
            gap = (dsorted[i] - dsorted[i - 1]).days
            if gap > best_gap and gap >= 10:
                best_gap = gap
                reunion = {
                    "name": pname,
                    "gap_days": gap,
                    "return_date": dsorted[i].isoformat(),
                    "after_days": len(dsorted) - i,
                    "total_messages": project_msg_counter[pname],
                }

    # 6. Top 10 sessions by total messages. The poster displays the first eight.
    session_catalog.sort(key=lambda x: (-x["messages"], -x["turns"]))
    mixtape_top10: List[Dict[str, Any]] = []
    seen_mt: Set[str] = set()
    for sc in session_catalog:
        norm = re.sub(r"\s+", "", sc["title"][:28]).lower()
        if not norm or norm in seen_mt:
            continue
        seen_mt.add(norm)
        tag = "最长深聊" if len(mixtape_top10) == 0 else (
            "深夜心流" if sc.get("is_late") else (
                "爆肝主力" if sc["messages"] >= 40 else "高能对话"
            )
        )
        mixtape_top10.append(
            {
                "rank": len(mixtape_top10) + 1,
                "title": sc["title"][:44],
                "app": sc["app"],
                "project": sc["project"],
                "date": sc["date"],
                "turns": sc["turns"],
                "messages": sc["messages"],
                "tag": tag,
            }
        )
        if len(mixtape_top10) >= 10:
            break

    if opening_chat:
        opening_chat = {k: v for k, v in opening_chat.items() if k != "ts"}

    return {
        "schema_version": SCRIPT_VERSION,
        "generated_at": dt.datetime.now(tz=tz).isoformat(),
        "timezone": str(tz),
        "user_name": user_name or os.environ.get("USER") or os.environ.get("USERNAME") or "AI Explorer",
        "year": year_label,
        "target_year_int": target_year,
        "available_years": dict(sorted(year_counts.items())),
        "sources_scanned": source_inventory,
        "claude_bans": detect_claude_bans(active_sessions, target_year, tz, claude_errors, claude_bans, cutoff),
        "totals": {
            "sessions": global_sessions_count,
            "user_messages": global_user_msgs,
            "assistant_messages": global_asst_msgs,
            "total_messages": total_messages,
            "user_chars": global_user_chars,
            "assistant_chars": global_asst_chars,
            "total_chars": global_total_chars,
            "estimated_tokens": est_tokens,
            "active_days": active_days_count,
            "active_months": active_months_count,
            "ai_apps_used": len(app_msg_counter),
            "models_used": len(model_counter),
            "subagent_sessions": subagent_sessions_total,
            "avg_user_chars": round(avg_user_chars, 1),
        },
        "opening_chat": opening_chat or {},
        "first_obsession": first_obsession,
        "hidden_companion": hidden_companion,
        "rising_shift": rising_shift,
        "seasons": seasons_out,
        "reunion": reunion,
        "mixtape_top10": mixtape_top10,
        "streak": streak,
        "peak_month": peak_month,
        "busiest_day": busiest_day,
        "longest_session": longest_session_global,
        "clock": {
            "hourly": hourly_msgs,
            "peak_hour": peak_hour_global,
            "weekday": weekday_msgs,
            "weekday_labels": weekday_names,
            "peak_weekday": weekday_names[peak_weekday_idx],
            "late_night_total": sum(hourly_msgs[0:5]),
            "late_night_moments": dedup_late,
        },
        "daily_heatmap": dict(sorted(daily_msgs.items())),
        "top_apps": top_apps,
        "top_models": top_models,
        "top_projects": top_projects,
        "top_keywords": top_keywords,
        "top_catchphrases": top_catchphrases,
        "personality": personality,
        "months": months_out,
    }


def build_prompt_digest(metrics: Dict[str, Any]) -> str:
    """Create a compact, LLM-friendly digest of yearly + 12-month real chat signals."""
    t = metrics["totals"]
    lines: List[str] = [
        f"# AI Wrapped {metrics['year']} · 数据与逐月聊天摘要 (Prompt Digest)",
        "",
        f"- **用户署名**: {metrics['user_name']}",
        f"- **统计周期**: {metrics['year']}（时区 `{metrics['timezone']}`）",
        f"- **总览数据**: {t['sessions']} 段对话 · {t['total_messages']} 条消息（提问 {t['user_messages']} 次）· 累计 {t['total_chars']:,} 字 · 活跃 {t['active_days']} 天 / {t['active_months']} 个月 · 使用 {t['ai_apps_used']} 款 AI 软件",
        f"- **最长连续打卡**: {metrics['streak']['days']} 天（{metrics['streak']['start']} → {metrics['streak']['end']}）",
        f"- **年度爆肝日**: {metrics['busiest_day']['date']}（{metrics['busiest_day']['messages']} 条消息，主力 {metrics['busiest_day']['top_app']}，主题：{', '.join(metrics['busiest_day']['topics'][:4]) or '多主题'}）",
        f"- **最长深度对话**: {metrics['longest_session'].get('date', '')} · {metrics['longest_session'].get('turns', 0)} 轮 · {metrics['longest_session'].get('app', '')} · {metrics['longest_session'].get('title', '')}",
        f"- **高频时段**: 每日 {metrics['clock']['peak_hour']:02d}:00 最活跃 · {metrics['clock']['peak_weekday']} 最猛 · 凌晨 00:00–05:30 有 {sum(m['late_night_count'] for m in metrics['months'])} 次用户提问",
        f"- **自动计算人格**: `{metrics['personality']['code']}` · {metrics['personality']['title_cn']} ({metrics['personality']['title_en']})",
        f"- **Top AI 软件**: " + " / ".join(f"{a['label']} ({round(a['share']*100)}%)" for a in metrics["top_apps"][:5]),
        f"- **Top 模型**: " + " / ".join(f"{m['model']} ({round(m['share']*100)}%)" for m in metrics["top_models"][:5]),
        f"- **Top 项目**: " + " / ".join(f"{p['name']} ({p['messages']})" for p in metrics["top_projects"][:8]),
        f"- **高频口头禅**: " + (" / ".join(f"「{c['phrase']}」×{c['count']}" for c in metrics["top_catchphrases"][:8]) or "暂无显著高频口头禅"),
        f"- **高频关键词**: " + " / ".join(f"{k['word']}({k['count']})" for k in metrics["top_keywords"][:15]),
    ]
    evidence = metrics.get("claude_bans")
    if evidence is not None:
        total = evidence.get("manual_override")
        manual = f"，手动指定总数 {total} 次" if total is not None else ""
        lines.append(f"- **Claude 封号雷达**　仅据本地记录推测 {evidence['detected_incidents']} 次"
                     f"（错误记录 {evidence['confirmed_error_logs']} 条，聊天自述 {evidence['chat_mentions']} 条）{manual}")
    oc = metrics.get("opening_chat") or {}
    if oc.get("date"):
        lines.append(f"- **年度开场第一问 (Side A)**: `{oc['date']} {oc['time']}` [{oc['app']}] {oc.get('snippet', '')[:80]}")
    fo = metrics.get("first_obsession") or {}
    if fo.get("name"):
        lines.append(f"- **年度第一个偏爱 (Side B)**: `{fo['name']}`（{fo.get('first_date', '')} 初遇，累计 {fo.get('days', 1)} 天 / {fo.get('messages', 0)} 条消息）")
    hc = metrics.get("hidden_companion") or {}
    if hc.get("name"):
        lines.append(f"- **隐藏常客 (未拿月冠却陪你最久)**: {hc['kind']} `{hc['name']}`（跨越 {hc['months']} 个月 / {hc['days']} 天）")
    rs = metrics.get("rising_shift") or {}
    if rs.get("name") and rs["late_pct"] > rs["early_pct"]:
        lines.append(f"- **趋势飙升 (B 面洞察)**: `{rs['name']}` 从 {rs['early_span']} 的 {rs['early_pct']}% 升至 {rs['late_span']} 的 {rs['late_pct']}%")
    reun = metrics.get("reunion") or {}
    if reun.get("name"):
        lines.append(f"- **久别重逢**: `{reun['name']}` 间隔 {reun['gap_days']} 天后在 {reun['return_date']} 再次回归")
    lines.append("")

    if metrics["clock"]["late_night_moments"]:
        lines.append("## 深夜高光时刻 (00:00–05:30)")
        for lm in metrics["clock"]["late_night_moments"][:5]:
            lines.append(f"- `{lm['date']} {lm['time']}` [{lm['app']}] {lm['project'] or lm['title']}: {lm['snippet']}")
        lines.append("")

    lines.append("## 12 个月逐月实况（请逐月提炼专属主题与故事，严禁编造空白月份）")
    lines.append("")
    for m in metrics["months"]:
        mk = m["key"]
        if not m["active"]:
            lines.append(f"### {mk}月 · [无本地记录]")
            lines.append("- 本月未检测到聊天记录（休养生息月，或网页端记录未导入）。")
            lines.append("")
            continue
        apps_s = ", ".join(f"{a['label']} {round(a['share']*100)}%" for a in m["top_apps"][:3])
        proj_s = ", ".join(p["name"] for p in m["top_projects"][:4]) or "日常综合对话"
        kw_s = ", ".join(k["word"] for k in m["top_keywords"][:8])
        lines.append(
            f"### {mk}月 · {m['sessions']} 段对话 / {m['total_messages']} 条消息 / {m['active_days']} 活跃天"
        )
        lines.append(
            f"- **主力 AI**: {apps_s} | **主要项目**: {proj_s} | **峰值日**: {m['peak_day']['date']} ({m['peak_day']['messages']}条) | **凌晨提问**: {m['late_night_count']}"
        )
        if m["longest_session"].get("turns"):
            ls = m["longest_session"]
            lines.append(f"- **本月最长深聊**: {ls['date']} ({ls['turns']}轮 · {ls['app']}) — {ls['title']}")
        if kw_s:
            lines.append(f"- **关键词**: {kw_s}")
        if m["sample_highlights"]:
            lines.append("- **真实对话片段抽样（已脱敏）**:")
            for h in m["sample_highlights"][:14]:
                tag = f"[{h['app']}{'/' + h['project'] if h['project'] else ''}]"
                title_part = f"《{h['title']}》" if h["title"] else ""
                lines.append(f"  - `{h['date']} {h['time']}` {tag} {title_part} {h['text']}")
        lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------

def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="AI Wrapped Multi-AI Chat Collector & Monthly Analytics Engine")
    parser.add_argument("--year", default="auto", help="Target year: e.g. 2026, 2025, 'auto' (default), or 'all'")
    parser.add_argument("--tz", default=None, help="IANA timezone (default: system local timezone)")
    parser.add_argument("--as-of", type=dt.datetime.fromisoformat, help="Include messages up to this ISO timestamp (default: no cutoff)")
    parser.add_argument("--out", default=None, help="Output directory (default: ./ai-wrapped-<year>)")
    parser.add_argument("-i", "--import", dest="imports", action="append", default=[], help="Path to exported AI chat file/zip/folder (repeatable)")
    parser.add_argument("--scan-downloads", action="store_true", help="Also scan ~/Downloads for ChatGPT/Claude/DeepSeek conversations.json or export zips")
    parser.add_argument("--sources", default="all", help="Comma-separated source IDs to include (default: all)")
    parser.add_argument("--exclude", default="", help="Comma-separated source IDs to exclude")
    parser.add_argument("--redact-pii", action="store_true", help="Also redact emails, phones, and IPs in prompt samples")
    parser.add_argument("--claude-bans", type=int, help="Manual total of Claude account suspensions, including web-only incidents")
    parser.add_argument("--include-subagents", action="store_true", help="Include automated subagent sessions in main totals")
    parser.add_argument("--max-samples-per-month", type=int, default=16, help="Max sanitized prompt highlights per month (default: 16)")
    parser.add_argument("--name", default="", help="Display name for the Wrapped report")
    parser.add_argument("--discover-only", action="store_true", help="Fast dry-run listing detected local AI sources")
    args = parser.parse_args(argv)
    if args.claude_bans is not None and args.claude_bans < 0:
        parser.error("--claude-bans must be a non-negative total")

    tz = get_tz(args.tz)
    target_year_hint = int(args.year) if args.year.isdigit() else None

    include_set = None if args.sources.strip().lower() == "all" else {x.strip().lower() for x in args.sources.split(",") if x.strip()}
    exclude_set = {x.strip().lower() for x in args.exclude.split(",") if x.strip()}

    def wanted(sid: str) -> bool:
        if sid in exclude_set:
            return False
        if include_set is not None and sid not in include_set:
            return False
        return True

    home = pathlib.Path.home()
    all_sessions: List[SessionRec] = []
    inventory: List[Dict[str, Any]] = []

    collectors = [
        ("codex", lambda: collect_codex(target_year_hint, args.discover_only)),
        ("antigravity", lambda: collect_antigravity(target_year_hint, args.discover_only)),
        ("claude-code", lambda: collect_claude_code(target_year_hint, args.discover_only)),
        ("kimi-code", lambda: collect_kimi_code(target_year_hint, args.discover_only)),
        ("cursor", lambda: collect_cursor(target_year_hint, args.discover_only)),
        ("opencode", lambda: collect_opencode(target_year_hint, args.discover_only)),
        ("gemini-cli", lambda: collect_gemini_and_qwen_cli("gemini-cli", "Gemini CLI", home / ".gemini/tmp", target_year_hint, args.discover_only)),
        ("qwen-code", lambda: collect_gemini_and_qwen_cli("qwen-code", "Qwen Code", home / ".qwen", target_year_hint, args.discover_only)),
        ("cline-family", lambda: collect_cline_family(target_year_hint, args.discover_only)),
        ("openclaw", lambda: collect_pi_style_jsonl("openclaw", "OpenClaw", [home / ".openclaw/agents"], target_year_hint, args.discover_only)),
        ("pi-agent", lambda: collect_pi_style_jsonl("pi-agent", "Pi Agent", [home / ".pi/agent/sessions"], target_year_hint, args.discover_only)),
        ("goose", lambda: collect_pi_style_jsonl("goose", "Goose", [home / ".local/share/goose/sessions"], target_year_hint, args.discover_only)),
        ("factory-droid", lambda: collect_pi_style_jsonl("factory-droid", "Factory Droid", [home / ".factory/sessions"], target_year_hint, args.discover_only)),
        ("local-llm", lambda: collect_lmstudio_and_jan(target_year_hint, args.discover_only)),
    ]

    for sid, fn in collectors:
        if not wanted(sid):
            continue
        try:
            sess, meta = fn()
            inventory.append(meta)
            all_sessions.extend(sess)
        except Exception as exc:
            inventory.append({"source_id": sid, "label": sid, "files_found": 0, "available": False, "error": str(exc)})

    # Optional ~/Downloads auto-scan for standard web export filenames
    import_paths: List[pathlib.Path] = [pathlib.Path(p).expanduser() for p in args.imports]
    if args.scan_downloads:
        dl = home / "Downloads"
        if dl.exists():
            for pat in ("conversations.json", "*chatgpt*.zip", "*claude*.zip", "*deepseek*.json", "*deepseek*.zip", "MyActivity.json"):
                for found in dl.glob(pat):
                    if found not in import_paths:
                        import_paths.append(found)

    if args.discover_only:
        out_obj = {
            "mode": "discover-only",
            "sources": [s for s in inventory if s.get("available")],
            "unavailable_count": sum(1 for s in inventory if not s.get("available")),
            "imports_queued": [str(p) for p in import_paths if p.exists()],
        }
        print(json.dumps(out_obj, ensure_ascii=False, indent=2))
        return 0

    for imp in import_paths:
        imp_sess = collect_imported_path(imp)
        if imp_sess:
            all_sessions.extend(imp_sess)
            inventory.append({"source_id": f"import:{imp.name}", "label": imp_sess[0].source_label, "files_found": 1, "available": True, "sessions_loaded": len(imp_sess)})

    # Enrich native sessions with clean T3 Code thread titles (zero double-counting!)
    t3_titles = collect_t3_titles()
    if t3_titles:
        enriched = 0
        for s in all_sessions:
            if not s.title and s.session_id in t3_titles:
                s.title = t3_titles[s.session_id]
                enriched += 1
        inventory.append({"source_id": "t3-code-titles", "label": "T3 Code (标题增强)", "files_found": 1, "available": True, "titles_enriched": enriched})

    cutoff = None
    if args.as_of:
        cutoff = (args.as_of if args.as_of.tzinfo else args.as_of.replace(tzinfo=tz)).timestamp()
        for session in all_sessions:
            session.messages = [m for m in session.messages if m.ts <= cutoff]
        all_sessions = [s for s in all_sessions if s.messages]

    # Deduplicate sessions by (source_id, session_id)
    deduped: Dict[Tuple[str, str], SessionRec] = {}
    for s in all_sessions:
        k = (s.source_id, s.session_id)
        if k not in deduped or len(s.messages) > len(deduped[k].messages):
            deduped[k] = s
    final_sessions = list(deduped.values())

    metrics = aggregate_year(
        all_sessions=final_sessions,
        year_arg=args.year,
        tz=tz,
        source_inventory=inventory,
        redact_pii=args.redact_pii,
        include_subagents=args.include_subagents,
        max_samples_per_month=args.max_samples_per_month,
        user_name=args.name,
        claude_errors=claude_log_errors(tz) if wanted("claude-code") else (),
        claude_bans=args.claude_bans,
        cutoff=cutoff,
    )

    if args.as_of:
        metrics["as_of"] = dt.datetime.fromtimestamp(cutoff, tz=tz).isoformat()
    out_dir = pathlib.Path(args.out).expanduser() if args.out else pathlib.Path(f"./ai-wrapped-{metrics['year']}")
    out_dir.mkdir(parents=True, exist_ok=True)

    metrics_path = out_dir / "raw-metrics.json"
    digest_path = out_dir / "prompt-digest.md"

    metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    digest_path.write_text(build_prompt_digest(metrics), encoding="utf-8")

    summary = {
        "status": "ok",
        "year": metrics["year"],
        "out_dir": str(out_dir.resolve()),
        "metrics_path": str(metrics_path.resolve()),
        "digest_path": str(digest_path.resolve()),
        "totals": metrics["totals"],
        "top_apps": metrics["top_apps"][:5],
        "active_months": [m["key"] for m in metrics["months"] if m["active"]],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

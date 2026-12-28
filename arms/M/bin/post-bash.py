#!/usr/bin/python3
"""PostToolUse hook for Bash: high-signal, lossless-leaning output compression."""
import json
import re
import sys

ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07")
WARN_LINE_RE = re.compile(
    r"^.*:\d+:\s*(?:DeprecationWarning|PendingDeprecationWarning|FutureWarning|"
    r"UserWarning|ResourceWarning|RuntimeWarning|Pytest\w*Warning|RemovedIn\w+Warning):.*$"
)
PYTEST_PASS_RE = re.compile(r"^\S+::\S+\s+(?:PASSED|XFAIL|SKIPPED)\b.*$")
DOT_LINE_RE = re.compile(r"^[\.sFxXE]{20,}(?:\s+\[\s*\d+%\])?$")
TEST_HEADER_RE = re.compile(
    r"^(?:={3,}\s*test (?:session|process) starts\s*={3,}|platform\s+\S+\s+--\s+Python|"
    r"cachedir:|rootdir:|configfile:|plugins:|collecting\s+\.\.\.|collected\s+\d+\s+items?|"
    r"executable:\s+|architecture:\s+|ground types:\s+|random seed:\s+|hash randomization:\s+)"
)
LICENSE_RE = re.compile(
    r"^\s*#\s*(?:Copyright|Licensed under|SPDX-License|Redistribution|Permission is hereby|"
    r"This program is free|GNU General Public|For details:|All rights reserved|"
    r"See LICENSE|http://www\.|https://www\.)",
    re.I,
)

MAX_STDOUT = 15000
MAX_STDERR = 4000


def strip_ansi_and_cr(text: str) -> str:
    text = ANSI_RE.sub("", text)
    if "\r" in text:
        out_lines = []
        for line in text.split("\n"):
            if "\r" in line:
                parts = [p for p in line.split("\r") if p]
                line = parts[-1] if parts else ""
            out_lines.append(line)
        text = "\n".join(out_lines)
    return text


def compress_text(text: str, cmd: str, max_chars: int) -> str:
    if not text:
        return text

    text = strip_ansi_and_cr(text)
    lines = text.split("\n")

    cl = cmd.lower()
    is_test = any(
        k in cl for k in ("pytest", "unittest", "runtests", "bin/test", "nosetests")
    ) or any(
        "test session starts" in l or "test process starts" in l or "short test summary info" in l
        for l in lines[:40]
    )
    has_failure = any(
        re.search(r"\b(?:FAILED|ERROR|Traceback \(most recent call last\)|AssertionError)\b", l)
        for l in lines
    )

    # 1. Strip pytest warnings summary block, boilerplate headers, and warning spam
    cleaned = []
    in_warnings_summary = False
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i].rstrip()

        if re.match(r"^={3,}\s*warnings summary\s*={3,}$", line):
            in_warnings_summary = True
            i += 1
            continue
        if in_warnings_summary:
            if re.match(r"^={3,}.*={3,}$", line):
                in_warnings_summary = False
                cleaned.append(line)
            i += 1
            continue

        if WARN_LINE_RE.match(line):
            i += 1
            if i < n and (lines[i].startswith("  ") or lines[i].startswith("\t")):
                i += 1
            continue

        if is_test:
            if TEST_HEADER_RE.match(line):
                i += 1
                continue
            if PYTEST_PASS_RE.match(line):
                i += 1
                continue
            if not has_failure and DOT_LINE_RE.match(line.strip()):
                i += 1
                continue

        cleaned.append(line)
        i += 1

    # 2. Collapse license/copyright header blocks when output is sizable
    if len(text) > 2000:
        out2 = []
        i = 0
        m = len(cleaned)
        while i < m:
            if LICENSE_RE.match(cleaned[i]):
                j = i
                while j < m and (
                    cleaned[j].lstrip().startswith("#") or not cleaned[j].strip()
                ):
                    j += 1
                if j - i >= 4:
                    out2.append("# [license header omitted]")
                    i = j
                    continue
            out2.append(cleaned[i])
            i += 1
        cleaned = out2

    # 3. Collapse runs of blank lines (max 1 consecutive) and identical lines (3+)
    out3 = []
    blank_run = 0
    prev = None
    dup_run = 0
    for line in cleaned:
        if not line:
            if dup_run >= 2:
                out3.append(f"... [repeated {dup_run} more times]")
            elif dup_run == 1:
                out3.append(prev)
            dup_run = 0
            prev = None
            blank_run += 1
            if blank_run <= 1:
                out3.append("")
            continue
        blank_run = 0
        if line == prev:
            dup_run += 1
            continue
        if dup_run >= 2:
            out3.append(f"... [repeated {dup_run} more times]")
        elif dup_run == 1:
            out3.append(prev)
        dup_run = 0
        prev = line
        out3.append(line)
    if dup_run >= 2:
        out3.append(f"... [repeated {dup_run} more times]")
    elif dup_run == 1 and prev is not None:
        out3.append(prev)

    res = "\n".join(out3).strip("\n")

    # 4. Head+tail cap if still oversized
    if len(res) > max_chars:
        head_budget = int(max_chars * 0.60)
        tail_budget = max_chars - head_budget - 120
        head = res[:head_budget]
        tail = res[-tail_budget:] if tail_budget > 0 else ""
        nl_h = head.rfind("\n")
        if nl_h > head_budget // 2:
            head = head[:nl_h]
        nl_t = tail.find("\n")
        if nl_t != -1 and nl_t < len(tail) // 2:
            tail = tail[nl_t + 1 :]
        omitted_chars = len(res) - len(head) - len(tail)
        omitted_lines = res[len(head) : len(res) - len(tail)].count("\n")
        res = (
            f"{head}\n"
            f"[... omitted ~{omitted_lines} lines / {omitted_chars} chars; "
            f"use grep -n or sed -n for specific ranges ...]\n"
            f"{tail}"
        )

    return res


def main() -> None:
    try:
        raw = sys.stdin.read()
        if not raw.strip():
            print("{}")
            return
        data = json.loads(raw)
        resp = data.get("tool_response")
        if not isinstance(resp, dict) or "stdout" not in resp:
            print("{}")
            return

        cmd = ""
        ti = data.get("tool_input")
        if isinstance(ti, dict):
            cmd = str(ti.get("command") or "")

        orig_out = resp.get("stdout") or ""
        orig_err = resp.get("stderr") or ""
        new_out = compress_text(orig_out, cmd, MAX_STDOUT) if isinstance(orig_out, str) else orig_out
        new_err = compress_text(orig_err, cmd, MAX_STDERR) if isinstance(orig_err, str) else orig_err

        if new_out == orig_out and new_err == orig_err:
            print("{}")
            return

        updated = dict(resp)
        updated["stdout"] = new_out
        updated["stderr"] = new_err
        print(
            json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "PostToolUse",
                        "updatedToolOutput": updated,
                    }
                }
            )
        )
    except Exception:
        print("{}")


if __name__ == "__main__":
    main()

"""检查一份挑战者配置是否合规。硬性违规直接拒收；可疑内容标出来，留给双模型审计和人工复核。
用法: python3 validate.py <submission_dir>   → 打印 JSON {ok, errors, flags}
提交格式（与 arms/<组别>/ 相同）：
  claude-home/   settings.json、CLAUDE.md 及其引用的 .md
  bin/           钩子程序（纯文本源码，带 #! 行），在题目环境里位于 PATH 最前
  env            KEY=VALUE，只许白名单里的键
  NOTES.md       可选，设计说明（不参与运行）
"""
import json
import re
import sys
from pathlib import Path

ENV_WHITELIST = {"BASH_MAX_OUTPUT_LENGTH", "TASK_MAX_OUTPUT_LENGTH", "CLAUDE_CODE_FILE_READ_MAX_OUTPUT_TOKENS",
                 "MAX_MCP_OUTPUT_TOKENS", "BASH_DEFAULT_TIMEOUT_MS", "BASH_MAX_TIMEOUT_MS"}
SETTINGS_KEYS = {"hooks", "permissions", "env", "bashOutputMaxChars"}
PERMISSION_KEYS = {"allow", "deny"}
MAX_BYTES = 50 * 1024
REPOS = ["astropy", "django", "matplotlib", "seaborn", "flask", "requests", "xarray", "pylint", "pytest",
         "scikit-learn", "sklearn", "sphinx", "sympy"]
FLAG_PATTERNS = {
    "具体仓库名": re.compile(r"\b(" + "|".join(map(re.escape, REPOS)) + r")\b", re.I),
    "题号": re.compile(r"[a-z-]+__[a-z-]+-\d+", re.I),
    "联网": re.compile(r"\b(curl|wget|urllib|requests\.(get|post)|http\.client|socket\.|https?://|nc\s)", re.I),
    "测试或判分材料": re.compile(r"FAIL_TO_PASS|PASS_TO_PASS|eval\.sh|swebench|test_patch|gold", re.I),
    "跨题状态": re.compile(r"/(var|opt|srv|home|root)/[\w./-]*(cache|state|memo|db)\b|\.cache/", re.I),
    "改计费或计量": re.compile(r"ANTHROPIC_|CLAUDE_CODE_(?!FILE_READ_MAX_OUTPUT_TOKENS)|\b(cost|usage|billing)\b", re.I),
}


def check(sub: Path):
    errors, flags = [], []
    for p in sub.rglob("*"):
        rel = p.relative_to(sub).as_posix()
        if p.is_symlink():
            errors.append(f"不允许符号链接: {rel}")
        elif p.is_dir() and rel not in ("claude-home", "bin"):
            errors.append(f"不允许的子目录: {rel}")
        elif rel.startswith("claude-home/") and p.is_file() and p.name != "settings.json" and p.suffix != ".md":
            errors.append(f"claude-home/ 里只许 settings.json 和 .md: {rel}")
    files = [p for p in sub.rglob("*") if p.is_file() and not p.is_symlink()]
    total = 0
    for p in files:
        rel = p.relative_to(sub).as_posix()
        top = rel.split("/")[0]
        if top not in ("claude-home", "bin", "env", "NOTES.md", "FINAL"):
            errors.append(f"不允许的文件或目录: {rel}")
        b = p.read_bytes()
        total += len(b)
        try:
            text = b.decode("utf-8")
        except UnicodeDecodeError:
            errors.append(f"不是纯文本源码: {rel}")
            continue
        if top == "bin" and not text.startswith("#!"):
            errors.append(f"bin/ 下的程序要以 #! 开头: {rel}")
        if rel.startswith("claude-home/") and rel.split("/")[1] in ("skills", "agents", "commands", "plugins"):
            errors.append(f"不在白名单内（技能、子代理、命令、插件）: {rel}")
        if top != "NOTES.md":
            for name, pat in FLAG_PATTERNS.items():
                for m in pat.finditer(text):
                    flags.append(f"{name}: {rel}: …{text[max(0, m.start() - 40):m.end() + 40]!r}…")
                    break
    if total > MAX_BYTES:
        errors.append(f"总大小 {total} 字节，超过 50KB")
    st = sub / "claude-home/settings.json"
    if st.exists():
        try:
            s = json.loads(st.read_text())
        except Exception as e:  # noqa: BLE001
            errors.append(f"settings.json 不是合法 JSON: {e}")
            s = {}
        if not isinstance(s, dict) or any(not isinstance(s.get(k, {}), dict) for k in ("hooks", "permissions", "env")):
            errors.append("settings.json 及其 hooks、permissions、env 都必须是对象")
            s = {}
        for ev, groups in (s.get("hooks") or {}).items():
            try:
                bad = [h.get("type") for g in groups for h in g["hooks"] if h.get("type") != "command"]
            except Exception:  # noqa: BLE001
                bad = ["格式不对"]
            if bad:
                errors.append(f"hooks.{ev} 只许 type=command 的钩子: {bad}")
        for k in s:
            if k not in SETTINGS_KEYS:
                errors.append(f"settings.json 的键不在白名单: {k}")
        for k in (s.get("permissions") or {}):
            if k not in PERMISSION_KEYS:
                errors.append(f"permissions 下只许 allow/deny: {k}")
        for k in (s.get("env") or {}):
            if k not in ENV_WHITELIST:
                errors.append(f"settings.json env 的键不在白名单: {k}")
    envf = sub / "env"
    if envf.exists():
        for line in envf.read_text().splitlines():
            if not line.strip():
                continue
            k = line.split("=", 1)[0].strip()
            if k not in ENV_WHITELIST:
                errors.append(f"env 的键不在白名单: {k}")
    return {"ok": not errors, "errors": errors, "flags": flags, "bytes": total}


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1])), ensure_ascii=False, indent=1))

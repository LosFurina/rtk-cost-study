"""生成发给设计者的材料：DEV_TASKS.md（开发题与 issue 原文）、baseline/（原版在开发题上的结果与对话流）。
在 devbase 计划跑完后运行: python3 challenge/prepare_handout.py"""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "challenge"
split = json.loads((ROOT / "prereg/split.json").read_text())
rows = {r["instance_id"]: r for r in json.load(open(ROOT / "verified.json"))}
dev = split["pools"]["dev"]
md = ["# 开发题（20 道）", "", "评估用 `./evaluate <题号>`。原版在每道题上的结果见 `baseline/`。", ""]
for t in dev:
    md += [f"## {t}", f"仓库：{rows[t]['repo']}", "", "~~~~~~~~", rows[t]["problem_statement"].strip(), "~~~~~~~~", ""]
(HERE / "DEV_TASKS.md").write_text("\n".join(md))
b = HERE / "baseline"
shutil.rmtree(b, ignore_errors=True)
b.mkdir()
summary = []
for t in dev:
    rd = ROOT / "runs" / t / "A0-b1"
    meta = json.loads((rd / "meta.json").read_text())
    grade = json.loads((rd / "grade.json").read_text())
    u = meta.get("usage") or {}
    summary.append({"task": t, "resolved": grade["resolved"], "cost_usd": meta["cost_usd"], "num_turns": meta["num_turns"],
                    "wall_s": meta["wall_s"], "shell_commands": meta["shell_commands"],
                    "tokens": {k: u.get(k) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")}})
    (b / t).mkdir()
    shutil.copy(rd / "stream.jsonl", b / t / "transcript.jsonl")
    if (rd / "log/cmdlog.jsonl").exists():
        shutil.copy(rd / "log/cmdlog.jsonl", b / t / "cmdlog.jsonl")
(b / "summary.json").write_text(json.dumps(summary, indent=1))
print(len(summary), "baseline rows; total cost", round(sum(x["cost_usd"] or 0 for x in summary), 3))

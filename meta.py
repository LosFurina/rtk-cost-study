"""从一次运行的对话流里抽出账单、回合、模型等，写 meta.json。由 run.sh 调用。"""
import json
import sys

run, inst, arm, slot, model, code, start, end = sys.argv[1:]
res, init, served = None, None, set()
for line in open(f"{run}/stream.jsonl", errors="replace"):
    try:
        e = json.loads(line)
    except Exception:
        continue
    if e.get("type") == "result":
        res = e
    elif e.get("type") == "system" and e.get("subtype") == "init":
        init = e
    elif e.get("type") == "assistant":
        m = (e.get("message") or {}).get("model")
        if m:
            served.add(m)
# 没有最终账单（被强制结束、崩溃）时，用逐条请求的用量补一个下限：输入和缓存是准的，输出偏少
PRICE = {"input_tokens": 2.0, "cache_creation_input_tokens": 4.0, "cache_read_input_tokens": 0.1, "output_tokens": 10.0}  # 美元/百万，Sonnet 5.6 价目（1 小时缓存）
per = {}
for line in open(f"{run}/stream.jsonl", errors="replace"):
    try:
        e = json.loads(line)
    except Exception:
        continue
    if e.get("type") == "assistant" and (e.get("message") or {}).get("usage"):
        per[e["message"].get("id")] = e["message"]["usage"]
floor = round(sum((u.get(k) or 0) * p for u in per.values() for k, p in PRICE.items()) / 1e6, 6)
cost = res and res.get("total_cost_usd")
cmds = 0
try:
    cmds = sum(1 for _ in open(f"{run}/log/cmdlog.jsonl"))
except FileNotFoundError:
    pass
meta = {
    "instance": inst, "arm": arm, "slot": slot, "model_alias": model,
    "exit": int(code), "start": int(start), "end": int(end), "wall_s": int(end) - int(start),
    "is_error": res and res.get("is_error"), "subtype": res and res.get("subtype"),
    "cost_usd": cost if cost is not None else floor, "cost_source": "cli" if cost is not None else "floor_rebuilt", "cost_floor": floor,
    "terminal_reason": res and res.get("terminal_reason"), "api_error_status": res and res.get("api_error_status"), "usage": res and res.get("usage"),
    "num_turns": res and res.get("num_turns"), "model_usage": res and res.get("modelUsage"),
    "served_models": sorted(served), "claude_code_version": init and init.get("claude_code_version"),
    "skills": init and init.get("skills"), "mcp_servers": init and init.get("mcp_servers"),
    "tools": init and init.get("tools"), "shell_commands": cmds,
    "patch_bytes": len(open(f"{run}/patch.diff", errors="replace").read()),
}
json.dump(meta, open(f"{run}/meta.json", "w"), indent=1)
print(json.dumps({k: meta[k] for k in ("instance", "arm", "slot", "exit", "wall_s", "cost_usd", "num_turns",
                                       "shell_commands", "patch_bytes")}))

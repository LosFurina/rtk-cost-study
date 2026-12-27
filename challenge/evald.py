"""挑战者设计期的评估守护进程（宿主机上跑，选手碰不到）。
选手在牢房里运行 ./evaluate <开发题号>，它把当前的 submission/ 连同请求放进 outbox/REQ-<n>/，等 inbox/RES-<n>.json。
这里：检查合规 → 拷成组别 arms/<选手>-e<n> → 在开发题上跑一次 run.sh → 判分 → 回传诊断。
- 每位选手最多 15 次（合规检查不过的不算次数；外部故障作废重跑也不算）。
- 回传：修对没有、价目等值费用、四类 token、回合、耗时、命令数、工具输出字节、钩子报错，以及对话流与命令日志。
  不回传官方判分日志（里面有隐藏测试）。
- 全局并发 3（与正式运行共用订阅）；题目镜像按需拉取，最多同时留 4 道开发题。
用法: python3 challenge/evald.py <boxes_dir> <who1,who2,...> [--budget 15]
"""
import json
import shutil
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import scheduler as S  # noqa: E402
sys.path.insert(0, str(HERE / "challenge"))
from validate import check  # noqa: E402

BOXES = Path(sys.argv[1])
WHO = sys.argv[2].split(",")
BUDGET = int(sys.argv[sys.argv.index("--budget") + 1]) if "--budget" in sys.argv else 15
DEV = set(json.loads((HERE / "prereg/split.json").read_text())["pools"]["dev"])
LOGF = BOXES / "evald.log"
cache_lock = threading.Lock()
in_use, last_used = {}, {}
MAX_CACHED = 4


def log(msg):
    line = time.strftime("%m-%d %H:%M:%S ") + msg
    with open(LOGF, "a") as f:
        f.write(line + "\n")
    print(line, flush=True)


budget_lock = threading.RLock()


def used(who):
    """计数放在牢房外（选手改不到）。"""
    f = BOXES / ".state" / f"{who}.used"
    return int(f.read_text()) if f.exists() else 0


def add_used(who, d):
    with budget_lock:
        f = BOXES / ".state" / f"{who}.used"
        f.parent.mkdir(exist_ok=True)
        f.write_text(str(used(who) + d))


def tool_bytes(stream: Path):
    n = 0
    for line in open(stream, errors="replace"):
        try:
            e = json.loads(line)
        except Exception:
            continue
        if e.get("type") != "user":
            continue
        for c in (e.get("message") or {}).get("content") or []:
            if isinstance(c, dict) and c.get("type") == "tool_result":
                v = c.get("content")
                n += len(json.dumps(v)) if not isinstance(v, str) else len(v)
    return n


def evict():
    with cache_lock:
        cached = [p.name for p in (HERE / "cache").iterdir() if p.name in DEV and not in_use.get(p.name)]
        cached.sort(key=lambda t: last_used.get(t, 0))
        while len([p for p in (HERE / "cache").iterdir() if p.name in DEV]) > MAX_CACHED and cached:
            shutil.rmtree(HERE / "cache" / cached.pop(0), ignore_errors=True)


def handle(who, req_dir: Path):
    n = req_dir.name.split("-", 1)[1]
    res_path = BOXES / who / "inbox" / f"RES-{n}.json"
    req = json.loads((req_dir / "request.json").read_text())
    task = req.get("task")
    sub = req_dir / "submission"
    v = check(sub)
    if task not in DEV:
        v["ok"] = False
        v["errors"].append(f"{task} 不是开发题")
    if not v["ok"]:
        res_path.write_text(json.dumps({"ok": False, "counted": False, "errors": v["errors"]}, ensure_ascii=False, indent=1))
        log(f"{who} #{n} 不合规: {v['errors'][:3]}")
        return
    with budget_lock:
        over = used(who) >= BUDGET
        if not over:
            add_used(who, 1)  # 受理即占用一次，防止并发提交绕过上限
    if over:
        res_path.write_text(json.dumps({"ok": False, "counted": False, "errors": [f"评估次数已用完（{BUDGET}）"]}, ensure_ascii=False))
        return
    ok = False
    try:
        res = run_eval(who, n, task, sub, v)
        ok = True
    finally:
        if not ok and not (S.run_dir(task, f"{who}-e{n}", "d1") / "meta.json").exists():
            add_used(who, -1)  # 模型没跑起来才退次数
    res_path.write_text(json.dumps(res, ensure_ascii=False, indent=1))
    log(f"{who} #{n} {task} 完成（已用 {used(who)}/{BUDGET}）")
    evict()


def run_eval(who, n, task, sub, v):
    arm = f"{who}-e{n}"
    ad = HERE / "arms" / arm
    shutil.rmtree(ad, ignore_errors=True)
    shutil.copytree(sub, ad, ignore=shutil.ignore_patterns("NOTES.md", "FINAL"))
    for f in (ad / "bin").glob("*") if (ad / "bin").exists() else []:
        f.chmod(0o755)
    (ad / "VALIDATION.json").write_text(json.dumps(v, ensure_ascii=False, indent=1))
    with cache_lock:
        in_use[task] = in_use.get(task, 0) + 1
    try:
        S.ensure_prep(task)
        S.do_one(task, arm, "d1")
    finally:
        with cache_lock:
            in_use[task] -= 1
            last_used[task] = time.time()
    rd = S.run_dir(task, arm, "d1")
    meta = json.loads((rd / "meta.json").read_text())
    grade = json.loads((rd / "decision.json").read_text())
    out_dir = BOXES / who / "inbox" / f"RES-{n}"
    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy(rd / "stream.jsonl", out_dir / "transcript.jsonl")
    if (rd / "log/cmdlog.jsonl").exists():
        shutil.copy(rd / "log/cmdlog.jsonl", out_dir / "cmdlog.jsonl")
    shutil.copy(rd / "patch.diff", out_dir / "patch.diff")
    u = meta.get("usage") or {}
    res = {"ok": True, "counted": True, "task": task, "evals_used": used(who), "evals_left": BUDGET - used(who),
           "resolved": grade["resolved"], "cost_usd": meta["cost_usd"],
           "tokens": {k: u.get(k) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")},
           "counted_as_failed": grade["why"] or None, "num_turns": meta["num_turns"], "wall_s": meta["wall_s"], "end_reason": meta.get("subtype"),
           "shell_commands": meta["shell_commands"], "tool_result_chars": tool_bytes(rd / "stream.jsonl"),
           "stderr_tail": (rd / "stderr.txt").read_text(errors="replace")[-2000:],
           "files": f"inbox/RES-{n}/"}
    return res


def main():
    """每家一条先进先出的队；最多同时跑 3 个，空位先给正在跑得最少的那家，打平就轮流。"""
    pend = {w: [] for w in WHO}
    running = {w: 0 for w in WHO}
    last = {w: 0.0 for w in WHO}
    seen = set()
    log(f"评估服务启动：{WHO}，每人 {BUDGET} 次，开发题 {len(DEV)} 道")

    def go(w, r):
        try:
            handle(w, r)
        except Exception as e:  # noqa: BLE001
            n = r.name.split("-", 1)[1]
            (BOXES / w / "inbox" / f"RES-{n}.json").write_text(json.dumps(
                {"ok": False, "counted": False, "errors": [f"评估服务内部错误，可重新提交: {e!r}"]}, ensure_ascii=False))
            log(f"{w} {r.name} 内部错误 {e!r}")
        finally:
            dst = BOXES / w / ".done" / r.name
            dst.parent.mkdir(exist_ok=True)
            shutil.move(str(r), dst)
            running[w] -= 1

    while True:
        for w in WHO:
            for r in sorted((BOXES / w / "outbox").glob("REQ-*")):
                if (r / "READY").exists() and r not in seen:
                    seen.add(r)
                    pend[w].append(r)
                    log(f"{w} {r.name} 排队")
        while sum(running.values()) < 3 and any(pend.values()):
            w = min((x for x in WHO if pend[x]), key=lambda x: (running[x], last[x]))
            running[w] += 1
            last[w] = time.time()
            threading.Thread(target=go, args=(w, pend[w].pop(0)), daemon=True).start()
        time.sleep(2)


if __name__ == "__main__":
    main()

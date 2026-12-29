"""补赛排程。规则见 prereg/EXTRA.md。python3 extra.py plan | run | status"""
import json, os, random, subprocess, sys, time
import scheduler as S
HERE = S.HERE
PLAN = HERE / "plans/extra70.json"
ARMS = ["A0", "A2", "C", "G", "M", "CT", "CM", "H0", "HC"]
HAIKU = {"H0", "HC"}
LIMIT = 0.75

def plan():
    sp = json.loads((HERE / "prereg/split.json").read_text())
    used = {b["task"] for b in json.loads((HERE / "plans/final30.json").read_text())["blocks"]}
    rng = random.Random(f"{sp['seed']}-extra70")
    ts = rng.sample(sorted(set(sp["pools"]["holdout"]) - used), 70)
    bl = []
    for t in ts:
        a = ARMS[:]; rng.shuffle(a); bl.append({"task": t, "arms": a, "slot": "x1"})
    PLAN.write_text(json.dumps({"name": "extra70", "blocks": bl}, indent=1)); print(len(bl), "题")

_run = subprocess.run
def run(cmd, *a, **k):
    if isinstance(cmd, list) and len(cmd) == 5 and cmd[1].endswith("run.sh"):
        k["env"] = dict(os.environ, MODEL="claude-haiku-5-5" if cmd[3] in HAIKU else "claude-sonnet-5-6")
        p = _run(cmd, *a, **k)
        quota(S.run_dir(cmd[2], cmd[3], cmd[4]))
        return p
    return _run(cmd, *a, **k)

def quota(rd):
    try:
        for l in open(rd / "stream.jsonl", errors="replace"):
            if '"rate_limit_event"' not in l: continue
            for name, w in json.loads(l)["rate_limit_info"].get("unifiedWindows", {}).items():
                if w["utilization"] >= LIMIT:
                    with S.lock: S.pause_until[0] = max(S.pause_until[0], min(w["resetsAt"], time.time() + 1800))
                    S.log(f"额度 {name} 已到 {w['utilization']:.0%}，暂停")
    except Exception as e: S.log(f"读额度失败 {e!r}")

class _SP:  # 只替换 scheduler 里用到的 subprocess.run
    run = staticmethod(run)
    STDOUT, PIPE = subprocess.STDOUT, subprocess.PIPE
if __name__ == "__main__":
    c = sys.argv[1]
    if c == "plan": plan()
    elif c == "run": S.subprocess = _SP; S.run_plan(PLAN, 4)
    else: S.status(PLAN)

"""排程器：按计划把一块一块的题跑完。
- 每块 = 一道题 × 若干组别，块内组别顺序按种子随机，同一块的各组时间上相邻。
- 3 路并发；跑完自动判分（判分结果写文件，不打印，试跑期间保持盲化）。
- 外部基础设施故障（撞订阅上限、服务端 429/5xx、启动即崩）作废并按原槽位重跑；撞上限时整体暂停、退避后续跑。
  组别自身的失败（超时、回合用完、钩子出错、没修对）照计，不重跑。
- 一块的所有运行判完分，删掉这道题的镜像目录（计划外预先存在的不删）。
用法:
  python3 scheduler.py plan pilot        生成 plans/pilot.json
  python3 scheduler.py run plans/pilot.json [--workers 3]
  python3 scheduler.py status plans/pilot.json
"""
import json
import random
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = str(HERE / ".venv/bin/python")
LOG = HERE / "sched.log"
INFRA_STATUS = {"401", "403", "429", "500", "502", "503", "504", "529"}
INFRA_ERR = {"authentication_failed", "oauth_org_not_allowed", "rate_limit", "overloaded", "server_error"}  # Claude Code 自己标在消息上的错误类型
MODEL, CC = "claude-sonnet-5-6", "2.1.358"
lock = threading.Lock()
pause_until = [0.0]


def log(msg):
    line = time.strftime("%m-%d %H:%M:%S ") + msg
    with lock:
        with open(LOG, "a") as f:
            f.write(line + "\n")
        print(line, flush=True)


def make_plan(name):
    split = json.loads((HERE / "prereg/split.json").read_text())
    rng = random.Random(f"{split['seed']}-{name}")
    blocks = []
    if name == "pilot":
        tasks, arms, slot = split["pools"]["pilot"], ["A0", "A2"], "p1"
    elif name == "devbase":
        tasks, arms, slot = split["pools"]["dev"], ["A0"], "b1"
    elif name == "mech":
        tasks, arms, slot = ["sympy__sympy-20590", "django__django-11138"], ["A1", "Z"], "mech2"
    elif name == "warm2":  # v3 热身：换了 Claude Code、RTK、Sonnet 版本后确认流程能跑，不计入结果
        for t, arms in (("sympy__sympy-20590", ["A0", "A2", "Z"]), ("django__django-11138", ["A0", "A2"])):
            rng.shuffle(arms)
            blocks.append({"task": t, "arms": arms, "slot": "w2"})
        tasks, arms, slot = [], [], ""
    elif name == "final30":  # v3 决赛：从留出 150 题里按种子抽 30 题，6 组同场
        tasks, arms, slot = rng.sample(split["pools"]["holdout"], 30), ["A0", "A2", "Z", "C", "G", "M"], "f1"
    elif name == "main":
        tasks, arms, slot = split["pools"]["main"], ["A0", "A2"], "m1"
    else:
        raise SystemExit(f"未知计划 {name}")
    tasks = tasks[:]
    rng.shuffle(tasks)
    for t in tasks:
        a = arms[:]
        rng.shuffle(a)
        blocks.append({"task": t, "arms": a, "slot": slot})
    out = HERE / "plans" / f"{name}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"name": name, "blocks": blocks}, indent=1))
    print(out, len(blocks), "blocks")


def run_dir(task, arm, slot):
    return HERE / "runs" / task / f"{arm}-{slot}"


def classify(rd: Path):
    """只看 Claude Code 的结构化字段，不搜错误文字（钩子和题目里也会出现那些词）。
    返回 (类别, 说明)：infra＝外部故障，作废重跑；ok＝计入；fail＝计入但强制算没修对（触限、崩溃）。"""
    meta = json.loads((rd / "meta.json").read_text())
    res, err = None, None
    for line in open(rd / "stream.jsonl", errors="replace"):
        try:
            e = json.loads(line)
        except Exception:
            continue
        if e.get("type") == "result":
            res = e
        elif e.get("type") == "assistant":
            err = e.get("error")  # 只看最后一条
    if meta["exit"] == 137:
        return "fail", "timeout_or_killed"
    status = str((res or {}).get("api_error_status") or "")
    if (res is None or res.get("is_error")) and (status in INFRA_STATUS or err in INFRA_ERR):
        return "infra", f"{status or err}"
    if res is None:
        return "fail", "no_result"
    if res.get("subtype") != "success" or res.get("is_error"):
        return "fail", str(res.get("subtype"))
    return "ok", ""


def void(rd: Path, why: str):
    dst = HERE / "runs/_void" / f"{rd.parent.name}_{rd.name}_{int(time.time())}"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(rd), dst)
    (dst / "VOID_REASON").write_text(why)
    return dst


prep_locks = {}


def ensure_prep(task):
    with lock:
        tl = prep_locks.setdefault(task, threading.Lock())
    with tl:
        _prep(task)


def _prep(task):
    if not (HERE / "cache" / task / "rootfs" / "testbed").is_dir():
        for attempt in range(6):
            p = subprocess.run(["bash", str(HERE / "prep.sh"), task], capture_output=True, text=True)
            if p.returncode == 0:
                break
            log(f"prep 失败 {task}（第 {attempt + 1} 次）: {p.stderr.strip()[-200:]}")
            time.sleep(300 if "toomanyrequests" in p.stderr or "rate" in p.stderr.lower() else 30)
        else:
            raise RuntimeError(f"prep {task} 失败")


def do_one(task, arm, slot):
    rd = run_dir(task, arm, slot)
    backoff, infra = 900, 0
    while True:
        if (rd / "decision.json").exists():
            return
        if rd.exists() and not (rd / "meta.json").exists():
            void(rd, "infra:interrupted (排程器重启前未跑完)")
        if not rd.exists():
            while time.time() < pause_until[0]:
                time.sleep(30)
            p = subprocess.run(["bash", str(HERE / "run.sh"), task, arm, slot], capture_output=True, text=True)
            if p.returncode in (4, 5):  # 组别自检失败、环境变量违规：配置的问题，不重跑
                raise RuntimeError(f"配置问题 rc={p.returncode} {p.stdout.strip()[-200:]}")
            if p.returncode != 0 or not (rd / "meta.json").exists():
                why = f"infra:run.sh rc={p.returncode} {p.stdout.strip()[-200:]} {p.stderr.strip()[-200:]}"
                if rd.exists():
                    void(rd, why)
                log(f"作废 {task} {arm}-{slot}: {why}")
                infra += 1
                if infra >= 3:
                    raise RuntimeError("run.sh 连续 3 次失败，停下待查")
                time.sleep(60)
                continue
        kind, why = classify(rd)
        if kind == "infra":
            void(rd, "infra:" + why)
            infra += 1
            wait = backoff if why in ("429", "rate_limit") else 600 if why in ("401", "403", "authentication_failed") else 120
            backoff = min(backoff * 2, 3600) if wait == backoff else backoff
            with lock:
                pause_until[0] = max(pause_until[0], time.time() + wait)  # 全场一起等，别让各线程各自撞墙
            log(f"外部故障 {why}，全场暂停 {wait // 60} 分钟: {task} {arm}-{slot}（第 {infra} 次）")
            if infra >= 12:
                raise RuntimeError("外部故障 12 次，停下待查")
            continue
        for k in range(3):
            with open(rd / "grade.out", "w") as f:
                subprocess.run([PY, str(HERE / "grade.py"), str(rd)], stdout=f, stderr=subprocess.STDOUT)
            if (rd / "grade.json").exists():
                break
            time.sleep(60)
        else:
            raise RuntimeError("判分 3 次都失败，停下待查")
        m = json.loads((rd / "meta.json").read_text())
        g = json.loads((rd / "grade.json").read_text())
        if m["claude_code_version"] not in (CC, None) or set(m["served_models"]) - {MODEL}:
            log(f"注意：版本或模型不符 {task} {arm}-{slot}: {m['claude_code_version']} {m['served_models']}")
        (rd / "decision.json").write_text(json.dumps({"kind": kind, "why": why, "official_resolved": g["resolved"],
                                                      "resolved": bool(g["resolved"]) and kind == "ok",
                                                      "cost_usd": m["cost_usd"], "cost_source": m["cost_source"]}, indent=1))
        log(f"完成 {task} {arm}-{slot}" + (f"（{why}，算没修对）" if kind == "fail" else ""))
        return


def run_plan(plan_path, workers=3):
    plan = json.loads(Path(plan_path).read_text())
    jobs = [(b["task"], a, b["slot"]) for b in plan["blocks"] for a in b["arms"]]
    preexisting = {p.name for p in (HERE / "cache").iterdir()} if (HERE / "cache").exists() else set()
    remaining = {b["task"]: len(b["arms"]) for b in plan["blocks"]}
    q_lock = threading.Lock()
    idx = [0]
    log(f"开始 {plan['name']}：{len(plan['blocks'])} 块 {len(jobs)} 次运行，并发 {workers}")

    def worker():
        while True:
            with q_lock:
                if idx[0] >= len(jobs):
                    return
                task, arm, slot = jobs[idx[0]]
                idx[0] += 1
            try:
                ensure_prep(task)
                do_one(task, arm, slot)
            except Exception as e:  # noqa: BLE001
                log(f"出错 {task} {arm}-{slot}: {e!r}")
                continue
            with q_lock:
                remaining[task] -= 1
                done = remaining[task] == 0
            if done and task not in preexisting:
                shutil.rmtree(HERE / "cache" / task, ignore_errors=True)

    ts = [threading.Thread(target=worker) for _ in range(workers)]
    for t in ts:
        t.start()
        time.sleep(5)
    for t in ts:
        t.join()
    miss = [f"{t} {a}-{sl}" for t, a, sl in jobs if not (run_dir(t, a, sl) / "decision.json").exists()]
    log(f"结束 {plan['name']}：" + (f"缺 {len(miss)} 次 {miss}" if miss else f"{len(jobs)} 次齐了"))
    if miss:
        sys.exit(1)


def status(plan_path):
    plan = json.loads(Path(plan_path).read_text())
    n = done = 0
    for b in plan["blocks"]:
        for a in b["arms"]:
            n += 1
            done += (run_dir(b["task"], a, b["slot"]) / "decision.json").exists()
    voids = len(list((HERE / "runs/_void").glob("*"))) if (HERE / "runs/_void").exists() else 0
    print(f"{plan['name']}: {done}/{n} 完成；作废目录共 {voids} 个")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "plan":
        make_plan(sys.argv[2])
    elif cmd == "run":
        w = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 3
        run_plan(sys.argv[2], w)
    elif cmd == "status":
        status(sys.argv[2])

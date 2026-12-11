"""分析。
  python3 analyze.py blind plans/pilot.json     试跑盲化：只出波动（配对对数比的标准差）、吞吐、流程检查，不出组间差
  python3 analyze.py rtk plans/main.json [plans/final.json ...]   主结论：RTK 对原版（预注册的判定）
预注册的统计：按题配对，按仓库分层 bootstrap 20,000 次；θ = ΣA2/ΣA0 − 1；质量护栏为修对率按题配对差。
"""
import json
import math
import random
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROWS = None


def repo_of(task):
    global ROWS
    if ROWS is None:
        ROWS = {r["instance_id"]: r["repo"] for r in json.load(open(HERE / "verified.json"))}
    return ROWS[task]


def load(task, arm, slot):
    rd = HERE / "runs" / task / f"{arm}-{slot}"
    if not (rd / "grade.json").exists():
        return None
    m = json.loads((rd / "meta.json").read_text())
    g = json.loads((rd / "grade.json").read_text())
    return {"cost": m["cost_usd"] or 0.0, "resolved": bool(g["resolved"]), "start": m.get("start", 0), "end": m.get("end", m.get("wall_s", 0)),
            "turns": m["num_turns"], "subtype": m.get("subtype"), "exit": m["exit"]}


def pairs(plans, a="A0", b="A2"):
    out = []
    for p in plans:
        plan = json.loads(Path(p).read_text())
        for blk in plan["blocks"]:
            if a in blk["arms"] and b in blk["arms"]:
                x, y = load(blk["task"], a, blk["slot"]), load(blk["task"], b, blk["slot"])
                if x and y:
                    out.append((blk["task"], x, y))
    return out


def blind(plan_path):
    plan = json.loads(Path(plan_path).read_text())
    runs = [load(b["task"], a, b["slot"]) for b in plan["blocks"] for a in b["arms"]]
    done = [r for r in runs if r]
    print(f"完成 {len(done)}/{len(runs)}")
    if not done:
        return
    span_h = (max(r["end"] for r in done) - min(r["start"] for r in done)) / 3600
    print(f"吞吐：{len(done) / max(span_h, 1e-9):.1f} 次/小时（{span_h:.1f} 小时）")
    print("结束方式：", dict(sorted(defaultdict(int, {k: sum(1 for r in done if r['subtype'] == k) for k in {r['subtype'] for r in done}}).items())))
    print("超时（60 分钟）次数：", sum(1 for r in done if r["exit"] == 137))
    pr = pairs([plan_path], *(plan["blocks"][0]["arms"] if len(plan["blocks"][0]["arms"]) == 2 else ("A0", "A2")))
    lr = [math.log(max(y["cost"], 1e-6) / max(x["cost"], 1e-6)) for _, x, y in pr]
    if len(lr) >= 3:
        sd = st.stdev(lr)
        print(f"配对对数费用比的标准差 σ = {sd:.3f}（{len(lr)} 对）")
        for n in (150, 250, 300, 350):
            print(f"  预计 {n} 对时 95% 区间半宽约 ±{(math.exp(1.96 * sd / math.sqrt(n)) - 1) * 100:.1f}%（按几何均值近似）")
    disc = sum(1 for _, x, y in pr if x["resolved"] != y["resolved"])
    print(f"修对状态不一致的配对：{disc}/{len(pr)}（只报不一致比例，不报方向）")


def boot_rtk(pr, B=20000, seed=20261210):
    by = defaultdict(list)
    for t, x, y in pr:
        by[repo_of(t)].append((x, y))
    strata = list(by.values())
    rng = random.Random(seed)

    def stat(sample):
        ca = sum(x["cost"] for x, _ in sample)
        cb = sum(y["cost"] for _, y in sample)
        q = (sum(y["resolved"] for _, y in sample) - sum(x["resolved"] for x, _ in sample)) / len(sample)
        return cb / ca - 1, q

    point = stat([p for s in strata for p in s])
    th, qs = [], []
    for _ in range(B):
        smp = [s[rng.randrange(len(s))] for s in strata for _ in range(len(s))]
        a, b = stat(smp)
        th.append(a)
        qs.append(b)
    th.sort()
    qs.sort()
    ci = (th[int(0.025 * B)], th[int(0.975 * B) - 1])
    qci = (qs[int(0.025 * B)], qs[int(0.975 * B) - 1])
    return point, ci, qci


def verdict(ci, qci):
    L, U = ci
    if L > 0:
        v = "更贵" + ("（明显）" if L > 0.05 else "")
    elif U < 0:
        v = "省" + ("（明显）" if U < -0.05 else "")
    elif L >= -0.05 and U <= 0.05:
        v = "没差"
    else:
        v = "不确定"
    extra = "可以排除账单省一成以上" if L > -0.10 else "不能排除账单省一成以上"
    Lq, Uq = qci
    if Uq < 0:
        g = "修对率下降" + ("（降幅可排除超过 5 个百分点）" if Lq > -0.05 else "")
    elif Lq > -0.05:
        g = "修对率没有可测出的下降"
    else:
        g = "修对率变化不确定"
    return v, extra, g


def rtk(plan_paths):
    pr = pairs(plan_paths)
    (th, q), ci, qci = boot_rtk(pr)
    v, extra, g = verdict(ci, qci)
    print(f"{len(pr)} 对；θ = {th * 100:+.1f}%，95% 区间 [{ci[0] * 100:+.1f}%, {ci[1] * 100:+.1f}%] → {v}；{extra}")
    print(f"修对率差 {q * 100:+.1f} 个百分点，95% 区间 [{qci[0] * 100:+.1f}, {qci[1] * 100:+.1f}] → {g}")


if __name__ == "__main__":
    if sys.argv[1] == "blind":
        blind(sys.argv[2])
    elif sys.argv[1] == "rtk":
        rtk(sys.argv[2:])

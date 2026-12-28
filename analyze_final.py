"""决赛统计，决赛开始前写定。规则见 prereg/DESIGN.md“怎么判”。
  python3 analyze_final.py [plans/final30.json]
按题配对自助法 20,000 次；所有组用同一批重抽的题。"""
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARMS = ["A0", "A2", "Z", "C", "G", "M"]
B, SEED = 20000, 20261228


def load(plan):
    rows, miss = {}, []
    for b in plan["blocks"]:
        for a in b["arms"]:
            f = HERE / "runs" / b["task"] / f"{a}-{b['slot']}" / "decision.json"
            if not f.exists():
                miss.append(f"{b['task']} {a}")
                continue
            d = json.loads(f.read_text())
            if d["cost_usd"] is None:
                raise SystemExit(f"没有费用，待查：{f}")
            rows.setdefault(b["task"], {})[a] = (d["cost_usd"], d["resolved"])
    return rows, miss


def judge(rows):
    T = sorted(rows)
    rng = random.Random(SEED)
    boots = []
    for _ in range(B):
        smp = [T[rng.randrange(len(T))] for _ in T]
        boots.append({a: sum(rows[t][a][0] for t in smp) for a in ARMS})
    tot = {a: sum(rows[t][a][0] for t in T) for a in ARMS}
    ok = {a: sum(rows[t][a][1] for t in T) for a in ARMS}

    def ratio(a, b):
        r = sorted(x[a] / x[b] for x in boots)
        return tot[a] / tot[b], r[int(.025 * B)], r[int(.975 * B) - 1]

    res = {}
    for a in ARMS:
        r, lo, hi = ratio(a, "A0") if a != "A0" else (1.0, 1.0, 1.0)
        lost = ok["A0"] - ok[a]
        res[a] = {"cost": tot[a], "resolved": ok[a], "ratio": r, "lo": lo, "hi": hi, "net_lost": lost, "out": lost >= 4,
                  "doubt": 2 <= lost <= 3, "saves": a != "A0" and hi < 1 and lost < 4}
    elig = sorted((a for a in ARMS if res[a]["saves"]), key=lambda a: tot[a])
    champs = []
    if elig:
        w = elig[0]
        champs = [w] + [a for a in elig[1:] if ratio(a, w)[1] <= 1 <= ratio(a, w)[2]]
    vs = {a: ratio(a, "A2") for a in ("Z", "C", "G", "M")}
    return len(T), res, champs, vs


if __name__ == "__main__":
    plan = json.loads(Path(sys.argv[1] if len(sys.argv) > 1 else HERE / "plans/final30.json").read_text())
    rows, miss = load(plan)
    if miss:
        raise SystemExit(f"还缺 {len(miss)} 次，没跑完不看结果")
    n, res, champs, vs = judge(rows)
    print(f"{n} 题")
    for a in ARMS:
        r = res[a]
        tag = "淘汰" if r["out"] else "质量存疑" if r["doubt"] else ""
        print(f"{a:3} ${r['cost']:.3f} 修对 {r['resolved']}/{n} ÷原版 {r['ratio']:.3f} [{r['lo']:.3f}, {r['hi']:.3f}] {'省钱' if r['saves'] else ''} {tag}")
    print("冠军：", "、".join(champs) or "没有")
    for a, (r, lo, hi) in vs.items():
        print(f"{a} 对 RTK {r:.3f} [{lo:.3f}, {hi:.3f}] {'赢' if hi < 1 else '输' if lo > 1 else '没分出来'}")

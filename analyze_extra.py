"""补赛统计。规则见 prereg/EXTRA.md；630 场没跑齐不出结果。"""
import json, random, sys
from pathlib import Path
H = Path(__file__).resolve().parent; B, SEED = 20000, 20261229
A = ["A0", "A2", "C", "G", "M", "CT", "CM", "H0", "HC"]
def load(plan, arms):
    rows, miss = {}, []
    for b in json.loads((H / plan).read_text())["blocks"]:
        for a in arms:
            f = H / "runs" / b["task"] / f"{a}-{b['slot']}" / "decision.json"
            if not f.exists(): miss.append(f"{b['task']} {a}"); continue
            d = json.loads(f.read_text()); rows.setdefault(b["task"], {})[a] = (d["cost_usd"], d["resolved"], d["cost_source"])
    if miss: raise SystemExit(f"还缺 {len(miss)} 次，不看结果")
    return rows
def stat(rows, arms, pairs):
    T = sorted(rows); rng = random.Random(SEED); bs = []
    for _ in range(B):
        s = [T[rng.randrange(len(T))] for _ in T]; bs.append({a: sum(rows[t][a][0] for t in s) for a in arms})
    tot = {a: sum(rows[t][a][0] for t in T) for a in arms}; ok = {a: sum(rows[t][a][1] for t in T) for a in arms}
    def r(a, b): x = sorted(q[a] / q[b] for q in bs); return [round(v, 3) for v in (tot[a] / tot[b], x[int(.025 * B)], x[int(.975 * B) - 1])]
    return {"n": len(T), "cost": tot, "ok": ok, "vsA0": {a: r(a, "A0") for a in arms if a != "A0"}, "pairs": {f"{a}/{b}": r(a, b) for a, b in pairs},
            "cheaper": {a: sum(rows[t][a][0] < rows[t]["A0"][0] for t in T) for a in arms if a != "A0"}}
new = load("plans/extra70.json", A)
out = {"new70": stat(new, A, [("C", "CT"), ("C", "CM"), ("CT", "CM"), ("M", "G"), ("C", "M"), ("C", "G"), ("H0", "C"), ("HC", "C"), ("HC", "H0"), ("C", "A2")])}
S5 = ["A0", "A2", "C", "G", "M"]
old = load("plans/final30.json", S5)
out["all100"] = stat({**{t: {a: v[a] for a in S5} for t, v in new.items()}, **old}, S5, [("M", "G")])
out["floor_rebuilt"] = [f"{t} {a}" for t, v in new.items() for a, x in v.items() if x[2] != "cli"]
(H / "extra_result.json").write_text(json.dumps(out, ensure_ascii=False, indent=1)); print(json.dumps(out, ensure_ascii=False, indent=1))

"""按预注册的种子切题池。只用环境自检通过的题；旧试跑用过的题不进任何池。
用法: python3 split.py  → 写 prereg/split.json，打印各池大小。"""
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = 20261210
OLD_PILOT = {"sympy__sympy-20590", "django__django-11138", "scikit-learn__scikit-learn-25747", "django__django-10097"}
SIZES = [("pilot", 20), ("dev", 20), ("holdout", 150), ("main", 150), ("reserve", 50)]

rows = {}
for line in open(HERE / "selfcheck/results.jsonl"):
    r = json.loads(line)
    rows[r["instance"]] = r
ok = sorted(i for i, r in rows.items() if r.get("ok") and i not in OLD_PILOT)
excluded = sorted(i for i, r in rows.items() if not r.get("ok"))

rng = random.Random(SEED)
order = ok[:]
rng.shuffle(order)
pools, k = {}, 0
for name, n in SIZES:
    pools[name] = sorted(order[k:k + n])
    k += n
pools["unused"] = sorted(order[k:])

# RTK 主场：自检时原始测试输出字节数最大的 20%（在全部通过自检的题里算阈值）
sizes = sorted(rows[i]["raw_bytes"] for i in ok)
cut = sizes[int(len(sizes) * 0.8)]
home = sorted(i for i in ok if rows[i]["raw_bytes"] >= cut)

out = {"seed": SEED, "n_selfcheck": len(rows), "n_ok": len(ok), "excluded": excluded,
       "old_pilot": sorted(OLD_PILOT), "rtk_home_cut_bytes": cut, "rtk_home": home, "pools": pools}
(HERE / "prereg/split.json").write_text(json.dumps(out, indent=1))
print({k: len(v) for k, v in pools.items()}, "excluded", len(excluded), "rtk_home", len(home), "cut", cut)

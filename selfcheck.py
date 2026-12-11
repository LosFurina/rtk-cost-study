"""全集环境自检 + RTK 主场预探测（不跑模型，不花额度）。
每题：拉镜像解成目录 → 标准答案判一次（应通过）→ 空补丁判一次（应不通过）→
在干净基线上跑一次官方测试命令（不打测试补丁、120 秒），记原始 stdout+stderr 字节数 → 删目录。
结果逐行追加到 selfcheck/results.jsonl，可中断续跑。
用法: .venv/bin/python selfcheck.py [--workers 3] [--only id1,id2]"""
import argparse, json, shutil, subprocess, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from grade import grade, ROWS, HERE

OUT = HERE / "selfcheck"; OUT.mkdir(exist_ok=True)
RES = OUT / "results.jsonl"


def test_command(eval_script: str) -> str:
    lines = eval_script.splitlines()
    i = next(k for k, l in enumerate(lines) if "Start Test Output" in l)
    j = next(k for k, l in enumerate(lines) if "End Test Output" in l)
    return "\n".join(lines[i + 1:j])


def probe(inst: str, rootfs: Path) -> dict:
    """基线（未打测试补丁）上跑官方测试命令，量原始输出大小。"""
    row = ROWS[inst]
    cmd = test_command(row["eval_script"])
    with tempfile.TemporaryDirectory(dir=HERE / "cache") as t:
        t = Path(t); (t / "up").mkdir(); (t / "wk").mkdir()
        script = ("source /opt/miniconda3/bin/activate && conda activate testbed && cd /testbed && "
                  "timeout -s KILL 120 bash -c " + json.dumps(cmd))
        t0 = time.time()
        p = subprocess.run(["bwrap", "--overlay-src", str(rootfs), "--overlay", str(t / "up"), str(t / "wk"), "/",
                            "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--unshare-pid", "--unshare-net",
                            "--die-with-parent", "--clearenv", "--setenv", "PATH", "/opt/miniconda3/bin:/usr/local/bin:/usr/bin:/bin",
                            "--setenv", "HOME", "/root", "--setenv", "LANG", "C.UTF-8", "/bin/bash", "-c", script],
                           capture_output=True, timeout=300)
        secs = time.time() - t0
    return {"test_cmd": cmd, "raw_bytes": len(p.stdout) + len(p.stderr), "exit": p.returncode,
            "probe_s": round(secs, 1), "timed_out": p.returncode in (124, 137, -9)}


def check(inst: str) -> dict:
    rec = {"instance": inst, "t": time.strftime("%Y-%m-%dT%H:%M:%S")}
    rootfs = HERE / "cache" / inst / "rootfs"
    keep = rootfs.exists()  # 已经在用的题（试跑）不删
    try:
        r = subprocess.run([str(HERE / "prep.sh"), inst], capture_output=True, text=True, timeout=1800)
        if r.returncode != 0:
            rec.update(ok=False, reason="prep", err=r.stderr[-500:]); return rec
        rec["digest"] = (HERE / "cache" / inst / "digest").read_text().strip() if (HERE / "cache" / inst / "digest").exists() else None
        for kind, patch in (("gold", ROWS[inst]["patch"]), ("empty", "")):
            d = OUT / "runs" / inst / kind
            shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
            (d / "patch.diff").write_text(patch); (d / "meta.json").write_text(json.dumps({"instance": inst}))
            rec[kind] = grade(d)["resolved"]
        rec.update(probe(inst, rootfs))
        rec["ok"] = rec["gold"] is True and rec["empty"] is False
        if not rec["ok"]:
            rec["reason"] = "gold_fail" if not rec["gold"] else "empty_pass"
    except Exception as e:
        rec.update(ok=False, reason="error", err=repr(e)[-500:])
    finally:
        if not keep:
            shutil.rmtree(HERE / "cache" / inst, ignore_errors=True)
    return rec


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=3); ap.add_argument("--only")
    a = ap.parse_args()
    done = {json.loads(l)["instance"] for l in RES.open()} if RES.exists() else set()
    todo = a.only.split(",") if a.only else sorted(i for i in ROWS if i not in done)
    print(f"todo {len(todo)}", flush=True)
    with ThreadPoolExecutor(a.workers) as ex:
        for rec in ex.map(check, todo):
            with RES.open("a") as f:
                f.write(json.dumps(rec) + "\n")
            print(rec["instance"], rec.get("ok"), rec.get("reason", ""), rec.get("raw_bytes"), flush=True)

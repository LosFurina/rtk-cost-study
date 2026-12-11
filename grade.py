"""判对错：在全新的题目文件系统里打上 Claude 的补丁，跑 SWE-bench 官方评测脚本，用官方解析器出结论。
这里没有 Claude、没有任何凭证。用法: .venv/bin/python grade.py <run_dir> [...]"""
import json, subprocess, sys, tempfile, shutil
from pathlib import Path
from swebench.harness.utils import make_test_spec
from swebench.harness.grading import get_eval_report

HERE = Path(__file__).resolve().parent
ROWS = {r["instance_id"]: r for r in json.load(open(HERE / "verified.json"))}


def grade(run: Path):
    meta = json.loads((run / "meta.json").read_text())
    inst = meta["instance"]
    rootfs = HERE / "cache" / inst / "rootfs"
    row = ROWS[inst]
    spec = make_test_spec(row)
    patch = (run / "patch.diff").read_text()
    with tempfile.TemporaryDirectory(dir=HERE / "cache") as t:
        t = Path(t)
        for d in ("up", "wk"):
            (t / d).mkdir()
        (t / "patch.diff").write_text(patch)
        (t / "eval.sh").write_text(row["eval_script"])
        apply = ("cd /testbed && (git apply -v /cc/patch.diff || patch --batch --fuzz=5 -p1 -i /cc/patch.diff)"
                 " && echo '>>>>> Applied Patch' ; bash /cc/eval.sh")
        p = subprocess.run(
            ["bwrap", "--overlay-src", str(rootfs), "--overlay", str(t / "up"), str(t / "wk"), "/",
             "--ro-bind", str(t), "/cc", "--ro-bind", "/etc/resolv.conf", "/etc/resolv.conf",
             "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--unshare-pid", "--die-with-parent",
             "--clearenv", "--setenv", "PATH", "/opt/miniconda3/bin:/usr/local/bin:/usr/bin:/bin",
             "--setenv", "HOME", "/root", "--setenv", "LANG", "C.UTF-8",
             "/bin/bash", "-c", apply],
            capture_output=True, text=True, timeout=3600)
        log = run / "eval.log"
        log.write_text(p.stdout + "\n" + p.stderr)
    pred = {"instance_id": inst, "model_name_or_path": "cc566", "model_patch": patch}
    report = get_eval_report(spec, pred, str(log), include_tests_status=True)
    r = report[inst]
    out = {"resolved": bool(r.get("resolved")), "patch_applied": r.get("patch_successfully_applied"),
           "empty_patch": not patch.strip()}
    (run / "grade.json").write_text(json.dumps({**out, "report": r}, indent=1))
    print(run.relative_to(HERE), json.dumps(out))
    return out


if __name__ == "__main__":
    for a in sys.argv[1:]:
        grade(Path(a).resolve())

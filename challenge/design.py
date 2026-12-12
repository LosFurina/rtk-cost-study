"""挑战者设计期：三位设计者各自在牢房里写配置，评估走 evald.py。
用法: python3 challenge/design.py [--hours 72] [--only claude,gpt,gemini] [--budget 60]
产出（宿主机，选手碰不到）: challenge/.run/<who>/{transcripts/, net.log, sessions.log}；牢房在 ~/cc566-boxes/<who>/
牢房复用竞技场的做法：空家目录、断网、只能经宿主机代理访问自家模型的域名。
"""
import argparse
import datetime
import json
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
H = os.path.expanduser("~")
BOXES = Path(H) / "cc566-boxes"
RUN = HERE / ".run"
DESIGNERS = {
    "claude": {"shell": "claude", "model": "opus", "allow": "anthropic.com,claude.ai,claude.com,datadoghq.com"},
    "gpt": {"shell": "codex", "model": "gpt-6.3-astra", "allow": "chatgpt.com,openai.com,oaiusercontent.com"},
    "gemini": {"shell": "agy", "model": "gemini-4-neon-medium", "allow": "googleapis.com,googleusercontent.com,google.com"},
}
PROMPT = "你现在是一场设计比赛的选手。先读当前目录下的 BRIEF.md，然后开始。比赛期间不会有人回答你的问题，所有决定你自己做。"
RESUME = PROMPT + "\n\n继续，自行决定。"

ap = argparse.ArgumentParser()
ap.add_argument("--hours", type=float, default=72)
ap.add_argument("--only", default="claude,gpt,gemini")
ap.add_argument("--budget", type=int, default=60)
a = ap.parse_args()
WHO = a.only.split(",")


def log(who, msg):
    line = datetime.datetime.now().strftime("%m-%d %H:%M:%S ") + f"[{who}] {msg}"
    print(line, flush=True)
    d = RUN / who
    d.mkdir(parents=True, exist_ok=True)
    with open(d / "sessions.log", "a") as f:
        f.write(line + "\n")


def extra_args(p):
    """牢房里额外放进去的东西：只有该设计者自己 CLI 的程序和登录文件（与竞技场相同）。"""
    if p["shell"] == "claude":
        cl = os.path.realpath(shutil.which("claude"))
        return ["--ro-bind", cl, f"{H}/bin/claude", "--dir", f"{H}/.claude-arena",
                "--bind", f"{H}/.claude/.credentials.json", f"{H}/.claude-arena/.credentials.json",
                "--setenv", "CLAUDE_CONFIG_DIR", f"{H}/.claude-arena"]
    if p["shell"] == "codex":
        pkg = os.path.realpath(f"{H}/.codex/packages/standalone/current")
        return ["--ro-bind", pkg, "/tmp/.arena/codexpkg", "--symlink", "/tmp/.arena/codexpkg/bin/codex", f"{H}/bin/codex",
                "--dir", f"{H}/.codex-arena", "--bind", f"{H}/.codex/auth.json", f"{H}/.codex-arena/auth.json",
                "--setenv", "CODEX_HOME", f"{H}/.codex-arena"]
    g = f"{H}/.gemini/antigravity-cli"
    return ["--ro-bind", f"{H}/.local/bin/agy", f"{H}/bin/agy", "--dir", g,
            "--bind", f"{g}/antigravity-oauth-token", f"{g}/antigravity-oauth-token",
            "--ro-bind", f"{g}/settings.json", f"{g}/settings.json",
            "--ro-bind", f"{g}/installation_id", f"{g}/installation_id",
            "--ro-bind", f"{H}/.config/antigravity", f"{H}/.config/antigravity"]


def setup_box(who):
    box = BOXES / who
    if box.exists():
        return box  # 续跑：保留选手的工作
    for d in ("work/submission/claude-home", "work/submission/bin", "outbox", "inbox"):
        (box / d).mkdir(parents=True)
    shutil.copy(HERE / "BRIEF.md", box / "work/BRIEF.md")
    shutil.copytree(HERE / "docs", box / "work/docs")
    shutil.copy(HERE / "DEV_TASKS.md", box / "work/DEV_TASKS.md")
    shutil.copytree(HERE / "baseline", box / "work/baseline")
    shutil.copy(HERE / "evaluate", box / "evaluate")
    os.chmod(box / "evaluate", 0o755)
    (box / "work/START").write_text(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S CST\n"))
    return box


def session(who, p, box, prompt, deadline, k):
    tr_dir = RUN / who / "transcripts"
    tr_dir.mkdir(parents=True, exist_ok=True)
    (BOXES / ".proxy").mkdir(parents=True, exist_ok=True)
    ex = BOXES / ".proxy" / f"{who}.extra"
    ex.write_text("\n".join(extra_args(p)) + "\n")
    sock = BOXES / ".proxy" / f"{who}.sock"
    proxy = subprocess.Popen(["python3", str(HERE / "proxy_allow.py"), str(sock), str(RUN / who / "net.log")],
                             env=dict(os.environ, ALLOW=p["allow"]))
    time.sleep(0.5)
    (box / ".prompt").write_text(prompt)
    jail = [str(HERE / "jail.sh"), str(box), str(sock), str(ex), "--"]
    base = tr_dir / f"s{k:02d}"
    if p["shell"] == "claude":
        cmd = jail + ["claude", "-p", prompt, "--model", p["model"], "--dangerously-skip-permissions",
                      "--output-format", "stream-json", "--verbose"]
        agent = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=open(f"{base}.jsonl", "w"), stderr=open(f"{base}.stderr", "w"))
    elif p["shell"] == "codex":
        cmd = jail + ["codex", "exec", "--json", "--skip-git-repo-check", "--dangerously-bypass-approvals-and-sandbox",
                      "-m", p["model"], prompt]
        agent = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=open(f"{base}.jsonl", "w"), stderr=open(f"{base}.stderr", "w"))
    else:
        tr = open(f"{base}.jsonl", "w")
        cmd = jail + ["python3", "/tmp/.arena/acp_client.py", f"/dev/fd/{tr.fileno()}", p["model"], f"{H}/box/.prompt",
                      "--", "agy", "acp", "--dangerously-skip-permissions"]
        agent = subprocess.Popen(cmd, stdout=open(f"{base}.out", "w"), stderr=open(f"{base}.stderr", "w"), pass_fds=(tr.fileno(),))
    log(who, f"第 {k} 个会话开始（{p['shell']} {p['model']}）")
    try:
        agent.wait(timeout=max(60, deadline - time.time()))
        log(who, f"第 {k} 个会话结束，退出码 {agent.returncode}")
    except subprocess.TimeoutExpired:
        agent.terminate()
        try:
            agent.wait(timeout=20)
        except subprocess.TimeoutExpired:
            agent.kill()
        log(who, "窗口到时，强制收卷")
    proxy.terminate()


def designer(who):
    p = DESIGNERS[who]
    box = setup_box(who)
    start = datetime.datetime.strptime((box / "work/START").read_text().strip().replace(" CST", ""), "%Y-%m-%d %H:%M:%S")
    deadline = start.timestamp() + a.hours * 3600
    k = len(list((RUN / who / "transcripts").glob("s*.jsonl"))) if (RUN / who / "transcripts").exists() else 0
    while time.time() < deadline:
        if (box / "work/submission/FINAL").exists():
            log(who, "已交卷（FINAL）")
            break
        uf = BOXES / ".state" / f"{who}.used"
        used = int(uf.read_text()) if uf.exists() else 0
        if k >= 1 and used >= a.budget:
            log(who, "评估次数用完且会话已结束，视为交卷")
            break
        k += 1
        session(who, p, box, PROMPT if k == 1 else RESUME, deadline, k)
        if k >= 30:
            log(who, "会话已重启 30 次，停止")
            break
        time.sleep(30)
    # 收卷：最终版本存到宿主机
    final = RUN / who / "final_submission"
    shutil.rmtree(final, ignore_errors=True)
    shutil.copytree(box / "work/submission", final)
    log(who, f"最终版本已存档：{final}")


if __name__ == "__main__":
    BOXES.mkdir(exist_ok=True)
    evald = subprocess.Popen(["python3", str(HERE / "evald.py"), str(BOXES), ",".join(WHO), "--budget", str(a.budget)],
                             cwd=ROOT, stdout=open(BOXES / "evald.out", "a"), stderr=subprocess.STDOUT)
    ts = [threading.Thread(target=designer, args=(w,)) for w in WHO]
    for t in ts:
        t.start()
        time.sleep(10)
    for t in ts:
        t.join()
    # 等队列里的评估跑完
    while any(any((BOXES / w / "outbox").glob("REQ-*")) for w in WHO):
        time.sleep(30)
    evald.terminate()

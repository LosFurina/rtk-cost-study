#!/bin/bash
# 跑一次：Claude Code（订阅登录）在本机沙箱里修一道 SWE-bench Verified 题。
# Claude 本身不进容器；它要执行的命令（含钩子）经 CLAUDE_CODE_SHELL_PREFIX 转进题目镜像的文件系统里跑，那边看不到登录凭证。
# 用法: run.sh <instance_id> <arm> <slot>    组别配置在 arms/<arm>/：
#   claude-home/  拷进本次运行的 ~/.claude（settings.json、CLAUDE.md 等）
#   taskhome/     放进题目环境的 /root（如 ~/.config/rtk）
#   bin/          只读挂到题目环境 /opt/arm/bin，排在 PATH 最前（钩子程序、rtk）
#   env           KEY=VALUE，每行一个，传给 Claude Code（只许预注册白名单里的键）
#   preflight     在题目环境里跑的自检，失败则这次不跑（退出码 4）
set -euo pipefail
INST="$1"; ARM="$2"; SLOT="$3"; MODEL="${MODEL:-claude-sonnet-5-6}"
HERE="$(cd "$(dirname "$0")" && pwd)"
ARMDIR="$HERE/arms/$ARM"; [ -d "$ARMDIR" ] || { echo "没有组别 $ARM"; exit 2; }
ROOTFS="$HERE/cache/$INST/rootfs"
[ -d "$ROOTFS/testbed" ] || { echo "先跑 prep.sh $INST"; exit 2; }
RUN="$HERE/runs/$INST/$ARM-$SLOT"
[ -e "$RUN" ] && { echo "已存在: $RUN"; exit 3; }
mkdir -p "$RUN"/{home/.claude,ov/up/root,ov/wk,opt,armbin}
cp -a --reflink=auto "$ROOTFS/testbed" "$RUN/testbed"
H="$HOME"
CB="$HERE/pinned/claude-2.1.358"  # 锁定版本（预注册），不跟宿主机自动更新；sha256 见 pinned/
REAL_CRED="$H/.claude/.credentials.json"
ENV_WHITELIST='^(BASH_MAX_OUTPUT_LENGTH|TASK_MAX_OUTPUT_LENGTH|CLAUDE_CODE_FILE_READ_MAX_OUTPUT_TOKENS|BASH_DEFAULT_TIMEOUT_MS|BASH_MAX_TIMEOUT_MS|MAX_MCP_OUTPUT_TOKENS)$'  # 与 challenge/validate.py 一致

[ -d "$ARMDIR/claude-home" ] && cp -a "$ARMDIR/claude-home/." "$RUN/home/.claude/"
[ -d "$ARMDIR/taskhome" ] && cp -a "$ARMDIR/taskhome/." "$RUN/ov/up/root/"
[ -d "$ARMDIR/bin" ] && cp -a "$ARMDIR/bin/." "$RUN/armbin/"
ARMENV=()
if [ -f "$ARMDIR/env" ]; then
  while IFS='=' read -r k v || [ -n "$k" ]; do
    [ -z "$k" ] && continue
    [[ "$k" =~ $ENV_WHITELIST ]] || { echo "环境变量 $k 不在白名单"; rm -rf "${RUN:?}"; exit 5; }
    ARMENV+=(--setenv "$k" "$v")
  done < "$ARMDIR/env"
fi

# 题目环境里的命令外壳：根是题目文件系统（叠一层本次运行专用的可写层），/testbed 与 Claude 看到的是同一份。
# 每条命令记一行 cmdlog.jsonl（命令原文、开始结束时间、退出码），不碰命令的输出。
cat > "$RUN/opt/envsh" <<'EOF'
#!/bin/bash
t0=$(date +%s.%N)
bwrap --overlay-src /opt/cc566/rootfs --overlay /opt/cc566/ov/up /opt/cc566/ov/wk / \
  --bind /testbed /testbed --bind /tmp /tmp --ro-bind /opt/cc566/armbin /opt/arm/bin \
  --ro-bind /etc/resolv.conf /etc/resolv.conf \
  --proc /proc --dev /dev --unshare-pid --unshare-net --die-with-parent --chdir "$PWD" \
  --clearenv --setenv PATH /opt/arm/bin:/opt/miniconda3/envs/testbed/bin:/opt/miniconda3/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
  --setenv HOME /root --setenv LANG C.UTF-8 --setenv TERM dumb /bin/bash -c "$1"
rc=$?
t1=$(date +%s.%N)
python3 -c 'import json,sys; print(json.dumps({"cmd":sys.argv[1],"t0":float(sys.argv[2]),"t1":float(sys.argv[3]),"rc":int(sys.argv[4])}))' \
  "$1" "$t0" "$t1" "$rc" >> /opt/cc566/log/cmdlog.jsonl 2>/dev/null
exit $rc
EOF
chmod +x "$RUN/opt/envsh"
mkdir -p "$RUN/log"

PROMPT="Fix the following issue in this repository. Inspect the code, implement a minimal correct fix, and run relevant checks. Do not commit your changes. The repository is at /testbed. Its Python environment is /opt/miniconda3/envs/testbed/bin/python and is on PATH.

$(python3 -c "import json,sys; r={x['instance_id']:x for x in json.load(open('$HERE/verified.json'))}['$INST']; sys.stdout.write(r['problem_statement'])")"
printf '%s' "$PROMPT" > "$RUN/prompt.txt"

if [ -f "$ARMDIR/preflight" ]; then
  mkdir -p "$RUN/pf/up" "$RUN/pf/wk"
  if ! bwrap --overlay-src "$ROOTFS" --overlay "$RUN/pf/up" "$RUN/pf/wk" / --ro-bind "$RUN/armbin" /opt/arm/bin \
      --ro-bind "$ARMDIR/preflight" /tmp/preflight --proc /proc --dev /dev --clearenv \
      --setenv PATH /opt/arm/bin:/usr/local/bin:/usr/bin:/bin --setenv HOME /root /bin/bash /tmp/preflight; then
    echo "组别 $ARM 自检失败"; rm -rf "${RUN:?}"; exit 4
  fi
  rm -rf "${RUN:?}/pf"
fi

BASE=$(git -C "$RUN/testbed" rev-parse HEAD)
START=$(date +%s)
set +e
timeout -s KILL 3600 bwrap \
  --ro-bind /usr /usr --ro-bind /etc /etc --symlink usr/bin /bin --symlink usr/sbin /sbin \
  --symlink usr/lib /lib --symlink usr/lib64 /lib64 --ro-bind /run/systemd/resolve /run/systemd/resolve \
  --proc /proc --dev /dev --tmpfs /tmp --tmpfs /var/tmp --dir /var/tmp \
  --tmpfs $H --bind "$RUN/home/.claude" $H/.claude --bind "$REAL_CRED" $H/.claude/.credentials.json \
  --dir /testbed --bind "$RUN/testbed" /testbed \
  --dir /opt/cc566 --ro-bind "$ROOTFS" /opt/cc566/rootfs --bind "$RUN/ov" /opt/cc566/ov \
  --ro-bind "$RUN/opt/envsh" /opt/cc566/envsh --ro-bind "$CB" /opt/cc566/claude \
  --ro-bind "$RUN/armbin" /opt/cc566/armbin --bind "$RUN/log" /opt/cc566/log \
  --unshare-pid --die-with-parent --new-session \
  --setenv HOME $H --setenv PATH /usr/local/bin:/usr/bin --setenv CLAUDE_CODE_SHELL_PREFIX /opt/cc566/envsh \
  --setenv DISABLE_AUTOUPDATER 1 --setenv CLAUDE_CODE_DISABLE_AUTO_MEMORY 1 --setenv CLAUDE_CODE_DISABLE_BACKGROUND_TASKS 1 --setenv ENABLE_CLAUDEAI_MCP_SERVERS false \
  "${ARMENV[@]}" \
  --chdir /testbed \
  /opt/cc566/claude -p "$PROMPT" --model "$MODEL" --output-format stream-json --verbose \
    --max-turns 200 --disallowedTools WebSearch,WebFetch \
    --dangerously-skip-permissions < /dev/null > "$RUN/stream.jsonl" 2> "$RUN/stderr.txt"
CODE=$?
set -e
END=$(date +%s)
# 新建的、已暂存的、已提交的改动都算（仓库 .gitignore 忽略的除外）
git -C "$RUN/testbed" add -A || true
git -C "$RUN/testbed" -c core.fileMode=false diff --cached "$BASE" > "$RUN/patch.diff" || true
python3 "$HERE/meta.py" "$RUN" "$INST" "$ARM" "$SLOT" "$MODEL" "$CODE" "$START" "$END"
# 留下：对话流、会话记录、命令日志、RTK 统计与回溯库；删掉：可重建的题目副本和可写层其余部分
[ -d "$RUN/ov/up/root/.local/share/rtk" ] && cp -a "$RUN/ov/up/root/.local/share/rtk" "$RUN/rtk-share"
rm -f "$RUN/home/.claude/.credentials.json"
rm -rf "${RUN:?}/home/.claude/skills" "${RUN:?}/home/.claude/plugins" "${RUN:?}/home/.claude/backups"
rm -rf "${RUN:?}/ov" "${RUN:?}/opt" "${RUN:?}/testbed" "${RUN:?}/armbin"

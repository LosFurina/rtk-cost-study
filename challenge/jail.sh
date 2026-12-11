#!/bin/bash
# 把一个命令关进选手牢房：空的家目录、只看得见自己的信箱、断网（只能走宿主机白名单代理）。
# 用法: jail.sh <box_dir> <proxy_socket> <extra_bwrap_args_file> -- <command...>
set -e
BOX="$1"; SOCK="$2"; EXTRA="$3"; shift 4
RUNNER="$(cd "$(dirname "$0")" && pwd)"
H="$HOME"
args=(--ro-bind / / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run/user
      --tmpfs "$H" --dir "$H/box" --bind "$BOX" "$H/box"
      --ro-bind "$RUNNER/bridge.py" /tmp/.arena/bridge.py --ro-bind "$RUNNER/acp_client.py" /tmp/.arena/acp_client.py
      --bind "$SOCK" /tmp/.arena/proxy.sock
      --unshare-net --unshare-pid --unshare-ipc --die-with-parent --new-session
      --setenv HOME "$H" --setenv HTTPS_PROXY http://127.0.0.1:18080 --setenv HTTP_PROXY http://127.0.0.1:18080
      --setenv https_proxy http://127.0.0.1:18080 --setenv http_proxy http://127.0.0.1:18080
      --setenv ARENA_BOX "$H/box" --setenv PATH "$H/bin:$H/box:/usr/local/bin:/usr/bin"
      --chdir "$H/box/work")
# 第二期起（12-10 试跑后）：本地补上 g++ 和 CUDA 头文件（叠在只读的 /usr 上，宿主机不装任何东西）；
# 宿主机的软件源配置对选手隐藏（试跑里有人用 dnf 读到了宿主机的第三方源）
TC="$(dirname "$RUNNER")/.toolchain/root/usr"
if [ -d "$TC" ]; then args+=(--overlay-src /usr --overlay-src "$TC" --ro-overlay /usr --setenv CPATH /usr/local/cuda/include); fi
args+=(--tmpfs /etc/yum.repos.d)
mapfile -t extra < "$EXTRA"
exec bwrap "${args[@]}" "${extra[@]}" /bin/bash -c 'python3 /tmp/.arena/bridge.py /tmp/.arena/proxy.sock & sleep 0.3; exec "$@"' _ "$@"

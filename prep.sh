#!/bin/bash
# 把一道题的官方评测镜像直接从 Docker Hub 下载、解成本地目录（不经过 podman，之后也不需要容器）
set -euo pipefail
INST="$1"; HERE="$(cd "$(dirname "$0")" && pwd)"; OUT="$HERE/cache/$INST"
[ -d "$OUT/rootfs/testbed" ] && { echo "已有 $OUT/rootfs"; exit 0; }
IMG=$(python3 -c "import json; print({x['instance_id']:x for x in json.load(open('$HERE/verified.json'))}['$INST']['image'])")
mkdir -p "$HERE/cache"
python3 "$HERE/pull_rootfs.py" "${IMG#docker.io/}" "$OUT"

#!/bin/bash
# 把一道题的官方镜像拉下来、解成本地目录（之后不再需要容器），然后删掉镜像省盘
set -euo pipefail
INST="$1"; HERE="$(cd "$(dirname "$0")" && pwd)"; OUT="$HERE/cache/$INST/rootfs"
[ -d "$OUT/testbed" ] && { echo "已有 $OUT"; exit 0; }
IMG=$(python3 -c "import json; print({x['instance_id']:x for x in json.load(open('$HERE/verified.json'))}['$INST']['image'])")
podman pull -q "docker.io/$IMG" >/dev/null
mkdir -p "$OUT"; cid=$(podman create "docker.io/$IMG")
podman export "$cid" | tar -x -C "$OUT"; podman rm "$cid" >/dev/null
podman image inspect "docker.io/$IMG" --format '{{.Digest}}' > "$HERE/cache/$INST/digest"
podman rmi -f "docker.io/$IMG" >/dev/null
echo "$INST ok $(cat "$HERE/cache/$INST/digest")"

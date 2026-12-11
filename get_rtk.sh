#!/bin/bash
# 取 RTK v1.3.0 官方 x86_64 musl 发布包，核对 sha256 后放到 arms/A2/bin/rtk
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
URL=https://github.com/rtk-ai/rtk/releases/download/v1.3.0/rtk-x86_64-unknown-linux-musl.tar.gz
SHA=cdef84131115926a1a9c42aa4ec24cdadfac430d757f90424d3c07876aa83163
T=$(mktemp -d); trap 'rm -rf "${T:?}"' EXIT
curl -fsSL "$URL" -o "$T/rtk.tgz"
echo "$SHA  $T/rtk.tgz" | sha256sum -c -
tar -xzf "$T/rtk.tgz" -C "$T"
install -m 755 "$(find "$T" -name rtk -type f | head -1)" "$HERE/arms/A2/bin/rtk"
"$HERE/arms/A2/bin/rtk" --version

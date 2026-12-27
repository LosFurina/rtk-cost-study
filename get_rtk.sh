#!/bin/bash
# 取 RTK v1.4.0 官方 x86_64 musl 发布包，核对 sha256 后放到 arms/A2/bin/rtk
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
URL=https://github.com/rtk-ai/rtk/releases/download/v1.4.0/rtk-x86_64-unknown-linux-musl.tar.gz
SHA=de84bd34266d0bcf78b7a33c94e603611ad29df3eacf8cc24cec411466d141c9
T=$(mktemp -d); trap 'rm -rf "${T:?}"' EXIT
curl -fsSL "$URL" -o "$T/rtk.tgz"
echo "$SHA  $T/rtk.tgz" | sha256sum -c -
tar -xzf "$T/rtk.tgz" -C "$T"
install -m 755 "$(find "$T" -name rtk -type f | head -1)" "$HERE/arms/A2/bin/rtk"
"$HERE/arms/A2/bin/rtk" --version

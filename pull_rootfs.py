"""不经过 podman，直接从 Docker Hub 下载镜像各层并解包成目录（属主一律是当前用户）。
解决两个问题：rootless podman 解不开属主 UID 超出映射范围的层（matplotlib 镜像）；拉取中断会在 podman 存储里留下孤儿层。
用法: python3 pull_rootfs.py <image> <out_dir>   → 写 <out_dir>/rootfs/ 和 <out_dir>/digest
"""
import hashlib
import json
import os
import shutil
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

UA = {"User-Agent": "rtk-cost-study/1.0"}
ACCEPT = ", ".join([
    "application/vnd.oci.image.index.v1+json", "application/vnd.docker.distribution.manifest.list.v2+json",
    "application/vnd.oci.image.manifest.v1+json", "application/vnd.docker.distribution.manifest.v2+json"])


def req(url, token, accept=None):
    h = dict(UA, Authorization=f"Bearer {token}")
    if accept:
        h["Accept"] = accept
    return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=120)


def apply_layer(tf: tarfile.TarFile, root: Path):
    for m in tf:
        name = m.name.lstrip("./").lstrip("/")
        if not name:
            continue
        p = root / name
        base = os.path.basename(name)
        if base == ".wh..wh..opq":  # 不透明目录：清空下层内容
            d = p.parent
            if d.is_dir():
                for c in d.iterdir():
                    shutil.rmtree(c) if c.is_dir() and not c.is_symlink() else c.unlink()
            continue
        if base.startswith(".wh."):  # 删除标记
            t = p.parent / base[4:]
            if t.is_dir() and not t.is_symlink():
                shutil.rmtree(t)
            elif t.exists() or t.is_symlink():
                t.unlink()
            continue
        if m.ischr() or m.isblk() or m.isfifo():
            continue
        if (p.exists() or p.is_symlink()) and not (m.isdir() and p.is_dir() and not p.is_symlink()):
            if p.is_dir() and not p.is_symlink():
                shutil.rmtree(p)
            else:
                p.unlink()
        m.uid = m.gid = os.getuid()
        if m.isdir():
            m.mode |= 0o700  # 保证自己能写进去（解包后续层要用）
        tf.extract(m, root, set_attrs=True, filter="fully_trusted", numeric_owner=True)


def main(image, out):
    out = Path(out)
    repo, _, tag = image.partition(":")
    tag = tag or "latest"
    if "/" not in repo:
        repo = "library/" + repo
    tok = json.load(urllib.request.urlopen(urllib.request.Request(
        f"https://auth.docker.io/token?service=registry.docker.io&scope=repository:{repo}:pull", headers=UA), timeout=60))["token"]
    r = req(f"https://registry-1.docker.io/v2/{repo}/manifests/{tag}", tok, ACCEPT)
    digest = r.headers.get("Docker-Content-Digest")
    man = json.load(r)
    if "manifests" in man:  # 多架构索引：取 linux/amd64
        d = next(m["digest"] for m in man["manifests"]
                 if m.get("platform", {}).get("os") == "linux" and m.get("platform", {}).get("architecture") == "amd64")
        man = json.load(req(f"https://registry-1.docker.io/v2/{repo}/manifests/{d}", tok, ACCEPT))
    tmp = Path(tempfile.mkdtemp(dir=out.parent, prefix=".pull-"))
    try:
        root = tmp / "rootfs"
        root.mkdir()
        for layer in man["layers"]:
            blob = tmp / "layer"
            h = hashlib.sha256()
            with req(f"https://registry-1.docker.io/v2/{repo}/blobs/{layer['digest']}", tok) as r, open(blob, "wb") as f:
                while chunk := r.read(1 << 20):
                    h.update(chunk)
                    f.write(chunk)
            if "sha256:" + h.hexdigest() != layer["digest"]:
                raise RuntimeError(f"层校验失败 {layer['digest']}")
            with tarfile.open(blob, "r:*") as tf:
                apply_layer(tf, root)
            blob.unlink()
        out.mkdir(parents=True, exist_ok=True)
        if (out / "rootfs").exists():
            shutil.rmtree(out / "rootfs")
        root.rename(out / "rootfs")
        (out / "digest").write_text(f"{digest}\n")
        print(image, "ok", digest)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

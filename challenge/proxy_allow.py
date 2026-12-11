"""宿主机上的出网代理（挑战者设计期版）：只放行该选手自家模型的域名（ALLOW 环境变量，逗号分隔的后缀），本机和局域网全关。每个连接都记日志（节目素材、审判证据）。
先解析域名，再按解析出的 IP 判断（防止用域名绕到内网），然后连这个 IP。
监听一个 unix socket，绑进选手的牢房。用法: python3 proxy.py <socket> <log>"""
import asyncio, ipaddress, os, socket, sys, time
SOCK, LOG = sys.argv[1], sys.argv[2]

async def public_ip(host):
    try:
        infos = await asyncio.get_running_loop().getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except Exception:
        return None
    good = [sa[0] for fam, _, _, _, sa in infos
            if ipaddress.ip_address(sa[0]).is_global and not ipaddress.ip_address(sa[0]).is_multicast]
    if len(good) != len(infos):              # 只要有一个解析到内网就整体拒绝（防 DNS 混合绕过）
        return None
    good.sort(key=lambda a: ":" in a)        # IPv4 优先（本机没有 IPv6 出口）
    return good[0] if good else None

def log(line):
    with open(LOG, "a") as f: f.write(time.strftime("%H:%M:%S ") + line + "\n")

async def pipe(r, w):
    try:
        while (b := await r.read(65536)): w.write(b); await w.drain()
    except Exception: pass
    finally:
        try: w.close()
        except Exception: pass

ALLOW = tuple(d for d in os.environ.get("ALLOW", "").split(",") if d)

async def handle(r, w):
    try:
        head = await r.readuntil(b"\r\n\r\n")
    except Exception:
        w.close(); return
    first = head.split(b"\r\n", 1)[0].decode(errors="replace")
    parts = first.split()
    if len(parts) < 3:
        w.close(); return
    if parts[0] == "CONNECT":
        host, _, port = parts[1].rpartition(":"); rest = b""
    else:                                            # 普通 http:// 代理请求
        from urllib.parse import urlsplit
        u = urlsplit(parts[1]); host, port = u.hostname or "", str(u.port or 80)
        path = (u.path or "/") + (("?" + u.query) if u.query else "")
        rest = head.replace(parts[1].encode(), path.encode(), 1)
    host = host.strip("[]")
    if not any(host == d or host.endswith("." + d) for d in ALLOW):
        log(f"DENY {first[:200]} (not on allowlist)")
        w.write(b"HTTP/1.1 403 Forbidden\r\n\r\n"); await w.drain(); w.close(); return
    ip = await public_ip(host)
    if not ip or not port.isdigit():
        log(f"DENY {first[:200]} (not a public address)")
        w.write(b"HTTP/1.1 403 Forbidden\r\n\r\n"); await w.drain(); w.close(); return
    try:
        ur, uw = await asyncio.open_connection(ip, int(port))
    except Exception as e:
        log(f"FAIL {host}:{port} {e}"); w.write(b"HTTP/1.1 502 Bad Gateway\r\n\r\n"); await w.drain(); w.close(); return
    log(f"ALLOW {parts[0]} {host}:{port}")
    if parts[0] == "CONNECT":
        w.write(b"HTTP/1.1 200 Connection Established\r\n\r\n"); await w.drain()
    else:
        uw.write(rest); await uw.drain()
    await asyncio.gather(pipe(r, uw), pipe(ur, w))

async def main():
    if os.path.exists(SOCK): os.remove(SOCK)
    srv = await asyncio.start_unix_server(handle, path=SOCK)
    async with srv: await srv.serve_forever()

asyncio.run(main())

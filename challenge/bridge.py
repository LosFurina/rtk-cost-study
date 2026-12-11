"""牢房里的桥：在 127.0.0.1:18080 收 TCP，转给绑进来的 unix socket（宿主机代理）。"""
import asyncio, sys
SOCK = sys.argv[1]
async def pipe(r, w):
    try:
        while (b := await r.read(65536)): w.write(b); await w.drain()
    except Exception: pass
    finally:
        try: w.close()
        except Exception: pass
async def handle(r, w):
    ur, uw = await asyncio.open_unix_connection(SOCK)
    await asyncio.gather(pipe(r, uw), pipe(ur, w))
async def main():
    srv = await asyncio.start_server(handle, "127.0.0.1", 18080)
    async with srv: await srv.serve_forever()
asyncio.run(main())

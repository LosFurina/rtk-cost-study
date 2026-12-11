"""最小 ACP 客户端：起 `agy acp`，建会话、选模型、发一条 prompt，全程把收发的消息写进 transcript（jsonl）。
用法: python3 acp_client.py <transcript.jsonl> <model_id> <prompt_file> -- <agy acp 命令...>"""
import json, os, subprocess, sys, threading, time
tr_path, model, prompt_file = sys.argv[1], sys.argv[2], sys.argv[3]
cmd = sys.argv[sys.argv.index("--") + 1:]
tr = open(tr_path, "a")
def rec(direction, msg):
    tr.write(json.dumps({"t": time.time(), "dir": direction, "msg": msg}, ensure_ascii=False) + "\n"); tr.flush()

p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=None, text=True, bufsize=1)
pending, nid, lock = {}, [0], threading.Lock()

def send(obj):
    rec("out", obj); p.stdin.write(json.dumps(obj) + "\n"); p.stdin.flush()

def request(method, params):
    with lock:
        nid[0] += 1; i = nid[0]
    ev = threading.Event(); pending[i] = [ev, None]
    send({"jsonrpc": "2.0", "id": i, "method": method, "params": params})
    ev.wait(); return pending.pop(i)[1]

def reader():
    for line in p.stdout:
        line = line.strip()
        if not line: continue
        try: msg = json.loads(line)
        except Exception: rec("raw", line); continue
        rec("in", msg)
        if "id" in msg and ("result" in msg or "error" in msg) and msg["id"] in pending:
            pending[msg["id"]][1] = msg; pending[msg["id"]][0].set()
        elif "method" in msg and "id" in msg:          # 代理向客户端请求：权限一律放行，其余不支持
            if msg["method"] == "session/request_permission":
                opts = msg["params"].get("options", [])
                pick = next((o for o in opts if o.get("kind", "").startswith("allow")), opts[0] if opts else {"optionId": ""})
                send({"jsonrpc": "2.0", "id": msg["id"], "result": {"outcome": {"outcome": "selected", "optionId": pick["optionId"]}}})
            else:
                send({"jsonrpc": "2.0", "id": msg["id"], "error": {"code": -32601, "message": "not supported"}})
        elif msg.get("method") == "session/update":
            u = msg["params"].get("update", {})
            if u.get("sessionUpdate") == "agent_message_chunk":
                c = u.get("content", {}); print(c.get("text", ""), end="", flush=True)
    for v in pending.values(): v[0].set()

threading.Thread(target=reader, daemon=True).start()
init = request("initialize", {"protocolVersion": 1, "clientCapabilities": {"fs": {"readTextFile": False, "writeTextFile": False}, "terminal": False}})
LOAD = os.environ.get("ARENA_ACP_LOAD")   # 赛后采访：接着比赛时那个会话问
if LOAD:
    sess = request("session/load", {"sessionId": LOAD, "cwd": os.getcwd(), "mcpServers": []})
    if "error" in sess: print(f"[acp] load failed: {sess['error']}", file=sys.stderr); p.terminate(); sys.exit(2)
    sess.setdefault("result", {})["sessionId"] = LOAD; sess["result"] = sess["result"] or {"sessionId": LOAD}
else:
    sess = request("session/new", {"cwd": os.getcwd(), "mcpServers": []})
sid = sess["result"]["sessionId"]
models = sess["result"].get("models") or {}
print(f"[acp] session {sid}; models: {[m.get('modelId') for m in models.get('availableModels', [])][:20]} current={models.get('currentModelId')}", file=sys.stderr)
if model and models.get("currentModelId") != model:
    r = request("session/set_model", {"sessionId": sid, "modelId": model})
    print(f"[acp] set_model -> {r.get('error') or 'ok'}", file=sys.stderr)
res = request("session/prompt", {"sessionId": sid, "prompt": [{"type": "text", "text": open(prompt_file).read()}]})
print(f"\n[acp] stop: {res.get('result') or res.get('error')}", file=sys.stderr)
p.terminate()

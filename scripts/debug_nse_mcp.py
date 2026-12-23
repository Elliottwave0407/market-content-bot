"""Standalone debug: can GitHub Actions reach NSE's public MCP servers, and what tools do they offer?
Usage: python3 scripts/debug_nse_mcp.py list            (initialize + tools/list for both servers)
       python3 scripts/debug_nse_mcp.py call SERVER TOOL JSON_ARGS
Read-only. Touches no store. Free, no key."""
import json, sys, time, urllib.request, urllib.error

URLS = {'bhavcopy': 'https://mcp.nseindia.in/bhavcopy/cm/mcp', 'live': 'https://mcp.nseindia.in/cmmkt/mcp'}
UA = 'Mozilla/5.0 (compatible; fingod-research-desk-test)'


class Client:
    def __init__(self, name):
        self.url = URLS[name]
        self.sid = None
        self.n = 0
        self.init()

    def post(self, payload, want_reply=True):
        h = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream', 'User-Agent': UA}
        if self.sid:
            h['Mcp-Session-Id'] = self.sid
        req = urllib.request.Request(self.url, data=json.dumps(payload).encode(), headers=h, method='POST')
        last = None
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=45) as r:
                    sid = r.headers.get('Mcp-Session-Id')
                    if sid:
                        self.sid = sid
                    body = r.read().decode('utf-8', 'replace')
                    ct = r.headers.get('Content-Type', '')
                if not want_reply or not body.strip():
                    return None
                if 'text/event-stream' in ct:
                    msgs = [json.loads(l[5:].strip()) for l in body.splitlines() if l.startswith('data:') and l[5:].strip()]
                    for m in msgs:
                        if m.get('id') == payload.get('id'):
                            return m
                    return msgs[-1] if msgs else None
                return json.loads(body)
            except urllib.error.HTTPError as e:
                last = f'HTTP {e.code} {e.reason}: {e.read()[:200]!r}'
                if e.code in (502, 503, 504):
                    time.sleep(2 * (attempt + 1))
                    continue
                raise RuntimeError(last)
            except Exception as e:
                last = repr(e)
                time.sleep(2)
        raise RuntimeError(last)

    def rpc(self, method, params=None):
        self.n += 1
        p = {'jsonrpc': '2.0', 'id': self.n, 'method': method}
        if params is not None:
            p['params'] = params
        return self.post(p)

    def init(self):
        r = self.rpc('initialize', {'protocolVersion': '2025-03-26', 'capabilities': {}, 'clientInfo': {'name': 'fingod-test', 'version': '1'}})
        print('initialize ->', json.dumps(r)[:300])
        self.post({'jsonrpc': '2.0', 'method': 'notifications/initialized'}, want_reply=False)

    def tools(self):
        r = self.rpc('tools/list')
        return (r.get('result') or {}).get('tools', [])

    def call(self, tool, args):
        r = self.rpc('tools/call', {'name': tool, 'arguments': args})
        return r


def text_of(r):
    res = (r or {}).get('result') or {}
    out = []
    for c in res.get('content', []):
        if c.get('type') == 'text':
            out.append(c['text'])
    return '\n'.join(out) if out else json.dumps(r)[:2000]


if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'list':
        for name in URLS:
            print('=' * 20, name, URLS[name])
            try:
                c = Client(name)
                ts = c.tools()
                print(len(ts), 'tools')
                for t in ts:
                    props = (t.get('inputSchema') or {}).get('properties', {})
                    req = (t.get('inputSchema') or {}).get('required', [])
                    print('-', t['name'], '|', (t.get('description') or '')[:110].replace('\n', ' '), '| args:', {k: (v.get('type'), k in req) for k, v in props.items()})
            except Exception as e:
                print('FAILED', repr(e))
    elif mode == 'call':
        c = Client(sys.argv[2])
        print(text_of(c.call(sys.argv[3], json.loads(sys.argv[4])))[:3000])

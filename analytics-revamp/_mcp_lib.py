"""Known-good MCP helper: POST without -D for calls; separate init to obtain session id."""
import json, re, subprocess
from pathlib import Path
D = Path(__file__).parent
URL = "https://analytics.binabangsaschool.dev/api/metabase-mcp"
TOK = json.loads((D/'_mcp_token.json').read_text(encoding='utf-8'))['access_token']

def _post(payload, sid=None, headers=False):
    cmd = ['curl','-sS','-m','120','-X','POST',URL,
           '-H','Content-Type: application/json','-H','Accept: application/json, text/event-stream',
           '-H',f'Authorization: Bearer {TOK}']
    if sid: cmd += ['-H', f'Mcp-Session-Id: {sid}']
    cmd += ['-d', json.dumps(payload)]
    if headers: cmd += ['-D','-']
    out = subprocess.run(cmd, capture_output=True, text=True).stdout
    return out

def session():
    out = _post({"jsonrpc":"2.0","id":1,"method":"initialize","params":{
        "protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"inv","version":"1"}}}, headers=True)
    head,_,body = out.partition('\r\n\r\n')
    sid = next((l.split(':',1)[1].strip() for l in head.splitlines() if l.lower().startswith('mcp-session-id:')), None)
    _post({"jsonrpc":"2.0","method":"notifications/initialized"}, sid)
    return sid

def parse(out):
    lines=[l[5:].strip() for l in out.splitlines() if l.startswith('data:')]
    return json.loads(lines[-1]) if lines else {'_raw':out[:300]}

def call(name, args, sid):
    r = parse(_post({"jsonrpc":"2.0","id":9,"method":"tools/call","params":{"name":name,"arguments":args}}, sid))
    if 'result' not in r: return {'_error': r}
    txt = r['result']['content'][0]['text']
    m = re.search(r'<data[^>]*>(.*)</data', txt, re.S)
    try: return json.loads(m.group(1)) if m else txt
    except Exception: return txt

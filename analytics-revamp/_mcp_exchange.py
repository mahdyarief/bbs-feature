import json, subprocess
from pathlib import Path
d = Path(__file__).parent
auth = json.loads((d/'_mcp_auth.json').read_text(encoding='utf-8'))
code = json.loads((d/'_mcp_code.json').read_text(encoding='utf-8'))['code']
out = subprocess.run(['curl','-sS','-m','30','-X','POST','https://analytics.binabangsaschool.dev/oauth/token',
  '--data-urlencode','grant_type=authorization_code',
  '--data-urlencode',f'code={code}',
  '--data-urlencode',f"redirect_uri={auth['redirect_uri']}",
  '--data-urlencode',f"client_id={auth['client_id']}",
  '--data-urlencode',f"code_verifier={auth['verifier']}"], capture_output=True, text=True)
print(out.stdout[:400], out.stderr[:200])
try:
    tok = json.loads(out.stdout)
    (d/'_mcp_token.json').write_text(json.dumps(tok, indent=2), encoding='utf-8')
    print('TOKEN keys:', sorted(tok.keys()), 'scope:', tok.get('scope'))
except Exception as e:
    print('parse fail', e)

import base64, hashlib, secrets, urllib.parse, json
from pathlib import Path
SCOPE = "agent:content:read agent:query:run agent:sql:run agent:search"
RESOURCE = "https://analytics.binabangsaschool.dev/api/metabase-mcp"
CLIENT = "2df6b15c-3256-4725-bebe-d4ea5b1fbcb4"
REDIRECT = "http://127.0.0.1:8765/callback"
verifier = base64.urlsafe_b64encode(secrets.token_bytes(48)).rstrip(b"=").decode()
challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
state = secrets.token_urlsafe(12)
params = {"response_type":"code","client_id":CLIENT,"redirect_uri":REDIRECT,"scope":SCOPE,
          "resource":RESOURCE,"state":state,"code_challenge":challenge,"code_challenge_method":"S256"}
url = "https://analytics.binabangsaschool.dev/oauth/authorize?"+urllib.parse.urlencode(params)
Path(__file__).with_name('_mcp_auth.json').write_text(json.dumps(
    {"verifier":verifier,"state":state,"client_id":CLIENT,"redirect_uri":REDIRECT,"scope":SCOPE,"resource":RESOURCE},indent=2),encoding='utf-8')
print(url)

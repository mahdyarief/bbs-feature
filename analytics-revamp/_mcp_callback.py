"""Local callback listener; writes code to _mcp_code.json. Token exchange via curl (TLS bundle issue)."""
import json, sys, time, urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

captured = {}

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        p = urllib.parse.urlparse(self.path)
        if p.path != '/callback':
            self.send_response(204); self.end_headers(); return
        captured.update({k: v[0] for k, v in urllib.parse.parse_qs(p.query).items()})
        self.send_response(200); self.send_header('Content-Type','text/html; charset=utf-8'); self.end_headers()
        self.wfile.write("<h2>Login berhasil. Kembali ke terminal.</h2>".encode())
        self.server.stop_now = True

srv = HTTPServer(('127.0.0.1', 8765), H)
srv.stop_now = False
deadline = time.time() + 1800
while not srv.stop_now and time.time() < deadline:
    srv.timeout = 5; srv.handle_request()
srv.server_close()
Path(__file__).with_name('_mcp_code.json').write_text(json.dumps(captured, indent=2), encoding='utf-8')
print("CAPTURED:", sorted(captured.keys()))

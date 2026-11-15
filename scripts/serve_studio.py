"""Local same-origin frontend/API entrypoint, matching the nginx split."""
import argparse
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import httpx

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--port', type=int, default=8810)
parser.add_argument('--api', default='http://127.0.0.1:8811')
args = parser.parse_args()

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw): super().__init__(*a, directory=str(root / 'dist'), **kw)
    def api(self):
        length = int(self.headers.get('Content-Length', 0))
        if length > 12 * 1024 * 1024: self.send_error(413); return
        try:
            response = httpx.request(self.command, args.api + self.path, content=self.rfile.read(length), headers={'Content-Type': 'application/json'}, timeout=25, follow_redirects=False)
            self.send_response(response.status_code); self.send_header('Content-Type', response.headers.get('content-type', 'application/json')); self.send_header('Content-Length', str(len(response.content))); self.end_headers(); self.wfile.write(response.content)
        except httpx.HTTPError: self.send_error(502, 'Banner Studio adapter unavailable')
    def do_GET(self):
        if self.path.startswith('/api/'): return self.api()
        return super().do_GET()
    def do_POST(self): return self.api() if self.path.startswith('/api/') else self.send_error(404)
    do_PUT = do_POST

print(f'Banner Studio http://127.0.0.1:{args.port}', flush=True)
ThreadingHTTPServer(('127.0.0.1', args.port), Handler).serve_forever()

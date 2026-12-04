"""Local stand-in for Vercel's Python runtime: serves api/price.py's handler on 127.0.0.1:5328.
`npm run dev` starts it beside `next dev`, and next.config.ts proxies /api/* to it."""

import sys
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from api.price import handler  # noqa: E402


class Router(handler):
    def do_POST(self):
        if self.path.split("?")[0] != "/api/price":
            return self._send(404, {"error": {"type": "RequestError", "code": "NOT_FOUND", "message": self.path}})
        super().do_POST()

    def do_GET(self):
        if self.path.split("?")[0] != "/api/price":
            return self._send(404, {"error": {"type": "RequestError", "code": "NOT_FOUND", "message": self.path}})
        super().do_GET()


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5328
    print(f"bondengine API on http://127.0.0.1:{port}/api/price", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Router).serve_forever()

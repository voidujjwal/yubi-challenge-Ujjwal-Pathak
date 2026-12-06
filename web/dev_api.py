"""Local stand-in for Vercel's Python runtime: serves api/price.py's and api/batch.py's handlers
on 127.0.0.1:5328. `npm run dev` starts it beside `next dev`, and next.config.ts proxies /api/* to it."""

import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from api.batch import handler as batch_handler  # noqa: E402
from api.price import handler as price_handler  # noqa: E402

ROUTES = {"/api/price": price_handler, "/api/batch": batch_handler}


class Router(BaseHTTPRequestHandler):
    _send = price_handler._send            # the handlers' shared JSON writer (identical in both files)

    def _route(self, method: str):
        target = ROUTES.get(self.path.split("?")[0])
        if target is None:
            return self._send(404, {"error": {"type": "RequestError", "code": "NOT_FOUND", "message": self.path}})
        getattr(target, method)(self)      # the Vercel handler's method, run on this request

    def do_POST(self):
        self._route("do_POST")

    def do_GET(self):
        self._route("do_GET")


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5328
    print(f"bondengine API on http://127.0.0.1:{port}/api/price and /api/batch", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Router).serve_forever()

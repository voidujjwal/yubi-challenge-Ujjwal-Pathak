"""Vercel Python function: POST /api/batch -> bondengine.price_batch -> the results CSV.

The web form of `python -m bondengine price`: transport only, like api/price.py. The engine
logic, limits and error contract are bondengine/webapi.py (batch_request), which `make test`
covers, including a byte-for-byte check against the CLI's results file.

Each Vercel function is bundled on its own, so this file repeats price.py's few lines that find
the engine (the repository's src/ in a checkout, api/_engine in a deploy).
"""

import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_ENGINE = next(p for p in (_HERE.parents[1] / "src", _HERE / "_engine") if (p / "bondengine").is_dir())
_HOLIDAYS = next(p for p in (_HERE.parents[1] / "data" / "holidays.json", _HERE / "_engine" / "holidays.json")
                 if p.is_file())
sys.path.insert(0, str(_ENGINE))

from bondengine.calendar import load_calendars  # noqa: E402
from bondengine.webapi import BATCH_LIMITS, MAX_BATCH_BODY_BYTES, handle_batch_json  # noqa: E402

CALENDARS = load_calendars(_HOLIDAYS)


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            length = int(self.headers.get("content-length") or 0)
        except ValueError:
            length = 0
        status, payload = handle_batch_json(self.rfile.read(min(max(length, 0), MAX_BATCH_BODY_BYTES + 1)),
                                            CALENDARS)
        self._send(status, payload)

    def do_GET(self):
        """The upload limits, so the page can check a file before sending it."""
        self._send(200, BATCH_LIMITS)

    def _send(self, status: int, payload: dict):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

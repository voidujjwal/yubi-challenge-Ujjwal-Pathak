"""Vercel Python function: POST /api/price -> bondengine -> JSON.

Transport only. Parsing, validation, pricing and the error contract live in
bondengine/webapi.py, which `make test` covers. Standard library only (no Flask), like the engine.

The engine is found in the repository's src/ (a checkout) or in api/_engine, the copy that
`npm run build` makes with scripts/sync-engine.mjs for a deploy whose root is web/.
"""

import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

_HERE = Path(__file__).resolve().parent
# A checkout's own src/ wins, so local runs never use a stale copy; a deploy has only _engine.
_ENGINE = next(p for p in (_HERE.parents[1] / "src", _HERE / "_engine") if (p / "bondengine").is_dir())
_HOLIDAYS = next(p for p in (_HERE.parents[1] / "data" / "holidays.json", _HERE / "_engine" / "holidays.json")
                 if p.is_file())
sys.path.insert(0, str(_ENGINE))

from bondengine.calendar import load_calendars  # noqa: E402
from bondengine.webapi import MAX_BODY_BYTES, handle_json  # noqa: E402

CALENDARS = load_calendars(_HOLIDAYS)


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            length = int(self.headers.get("content-length") or 0)
        except ValueError:
            length = 0
        status, payload = handle_json(self.rfile.read(min(max(length, 0), MAX_BODY_BYTES + 1)), CALENDARS)
        self._send(status, payload)

    def do_GET(self):
        """Discovery: which calendars and conventions the engine accepts (fills the form)."""
        self._send(200, {"calendars": sorted(CALENDARS),
                         "day_counts": ["ACT_ACT_ISMA", "THIRTY_360_US", "ACT_360", "ACT_365F"],
                         "business_day_conventions": ["FOLLOWING", "MODIFIED_FOLLOWING", "PRECEDING",
                                                      "MODIFIED_PRECEDING", "UNADJUSTED"],
                         "coupon_rules": ["ACCRUAL_FRACTION", "FIXED_PER_PERIOD"],
                         "frequencies": [1, 2, 4, 12]})

    def _send(self, status: int, payload: dict):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

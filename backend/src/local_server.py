"""Local HTTP server mirroring AWS API Gateway v2 events for handlers.py."""

from __future__ import annotations

import os
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from handlers import api_handler  # noqa: E402
from storage import Repository  # noqa: E402

SHARED_REPO = Repository()


class LocalApiHandler(BaseHTTPRequestHandler):
    def _dispatch(self, method: str) -> None:
        parsed = urllib.parse.urlparse(self.path)
        query_params = {
            k: v[0] if len(v) == 1 else v[-1]
            for k, v in urllib.parse.parse_qs(parsed.query).items()
        }
        content_len = int(self.headers.get("Content-Length", "0") or 0)
        body = self.rfile.read(content_len).decode("utf-8") if content_len > 0 else ""

        event = {
            "rawPath": parsed.path,
            "queryStringParameters": query_params,
            "requestContext": {"http": {"method": method, "path": parsed.path}},
            "body": body,
        }
        resp = api_handler(event, None, repo=SHARED_REPO)
        status = int(resp.get("statusCode", 200))
        self.send_response(status)
        for k, v in (resp.get("headers") or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write((resp.get("body") or "").encode("utf-8"))

    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_POST(self) -> None:
        self._dispatch("POST")

    def do_DELETE(self) -> None:
        self._dispatch("DELETE")

    def do_OPTIONS(self) -> None:
        self._dispatch("OPTIONS")

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        sys.stdout.write(f"[local-api] {self.address_string()} - {format % args}\n")


def main() -> None:
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("127.0.0.1", port), LocalApiHandler)
    print(f"Clear Air Window local API listening on http://127.0.0.1:{port} (store: {SHARED_REPO.backend_mode})")
    server.serve_forever()


if __name__ == "__main__":
    main()

"""A local stand-in for a failing API: every request gets the same error, and every request is counted."""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT = 8529
STATUS = int(sys.argv[1]) if len(sys.argv) > 1 else 529
RETRY_AFTER = sys.argv[2] if len(sys.argv) > 2 else None


class Handler(BaseHTTPRequestHandler):
    count = 0

    def do_POST(self) -> None:
        Handler.count += 1
        self.rfile.read(int(self.headers.get("content-length", 0)))
        body = json.dumps(
            {"type": "error", "error": {"type": "stub_error", "message": "A made-up failure from the local stub."}}
        ).encode()
        self.send_response(STATUS)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        if RETRY_AFTER is not None:
            self.send_header("retry-after", RETRY_AFTER)
        self.end_headers()
        self.wfile.write(body)
        print(f"request {Handler.count}: answered {STATUS}", flush=True)

    def log_message(self, format: str, *args) -> None:
        pass


if __name__ == "__main__":
    print(f"stub listening on http://127.0.0.1:{PORT}, answering {STATUS}", flush=True)
    HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()

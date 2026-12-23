"""Runs the page and the scanner on this computer, without AWS.

Scans are real (one GET to the target), but nothing is stored: the DynamoDB
write is replaced with a line in the terminal. Development only, never deployed.

Usage: python scripts/preview.py [port]
"""

import sys

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import handler  # noqa: E402  (needs src/ on the path first)


ROUTES = {"GET /", "POST /scan"}


class PreviewHandler(BaseHTTPRequestHandler):
    """Turns HTTP requests into the events API Gateway would send the Lambda."""

    def _handle(self):
        route = f"{self.command} {self.path.partition('?')[0]}"

        if route not in ROUTES:
            self.send_error(404)
            return

        length = int(self.headers.get("Content-Length") or 0)
        event = {
            "routeKey": route,
            "body": self.rfile.read(length).decode("utf-8", "replace"),
        }
        response = handler.lambda_handler(event, None)
        body = response["body"].encode("utf-8")

        self.send_response(response["statusCode"])
        for name, value in response["headers"].items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = _handle
    do_POST = _handle


def main():
    """Start the preview server on localhost only."""
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    handler.save_result = lambda item: print(
        f"Not stored (preview): {item['grade']} {item['url']}"
    )

    print(f"Preview running at http://localhost:{port} (Ctrl+C to stop)")
    try:
        ThreadingHTTPServer(("127.0.0.1", port), PreviewHandler).serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

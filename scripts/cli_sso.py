from __future__ import annotations

import argparse
import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from queue import Queue
from urllib.parse import parse_qs, urlparse

import requests


class CallbackHandler(BaseHTTPRequestHandler):
    queue: Queue[str] | None = None

    def do_GET(self) -> None:  # noqa: N802
        query = parse_qs(urlparse(self.path).query)
        code = query.get("code", [""])[0]
        if self.queue is not None:
            self.queue.put(code)
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(
            b"<html><body><h1>CLI login complete</h1><p>You can return to the terminal.</p></body></html>"
        )

    def log_message(self, format: str, *args: object) -> None:
        return


def main() -> None:
    parser = argparse.ArgumentParser(description="Browser-assisted CLI SAML demo")
    parser.add_argument("--app-base-url", default="https://localhost:5000")
    parser.add_argument("--listen-host", default="127.0.0.1")
    parser.add_argument("--listen-port", type=int, default=8400)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    callback_queue: Queue[str] = Queue(maxsize=1)
    CallbackHandler.queue = callback_queue
    server = HTTPServer((args.listen_host, args.listen_port), CallbackHandler)
    thread = threading.Thread(target=server.handle_request, daemon=True)
    thread.start()

    redirect_uri = f"http://{args.listen_host}:{args.listen_port}/callback"
    login_url = f"{args.app_base_url}/cli/login?redirect_uri={redirect_uri}"

    print(f"Open this URL to sign in: {login_url}")
    if not args.no_browser:
        webbrowser.open(login_url)

    code = callback_queue.get(timeout=180)
    server.server_close()

    response = requests.post(
        f"{args.app_base_url}/api/cli/exchange",
        data={"code": code},
        verify=False,
        timeout=20,
    )
    response.raise_for_status()
    print(json.dumps(response.json(), indent=2))


if __name__ == "__main__":
    main()

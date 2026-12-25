"""Replay the pinned Linux v0.8.0 CLI against a local synthetic catalog."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
from urllib.parse import parse_qs, urlsplit

from .model_catalog_receipt import audit

BINARY_SHA256 = "52a4f0df119bcd2afaac98d6ab68e8dc80b191e0366332522938c871ff234acf"


def model(name):
    return dict(name="models/" + name, displayName=name, description="fixture",
                supportedGenerationMethods=["generateContent"])


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        url = urlsplit(self.path)
        token = parse_qs(url.query).get("pageToken", [""])[0]
        self.server.requests.append((url.path, token))
        page = self.server.pages.get(token)
        if url.path != "/v1beta/models" or page is None:
            self.send_error(404)
            return
        if page == "error":
            page = {"error": {"code": 400, "message": "fixture rejection",
                              "status": "INVALID_ARGUMENT"}}
            self.send_response(400)
        else:
            self.send_response(200)
        body = json.dumps(page).encode()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def run(binary, label, pages, flags, expected):
    with tempfile.TemporaryDirectory() as home, ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.requests, server.pages = [], pages
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            env = {"PATH": os.environ["PATH"], "HOME": home, "XDG_CONFIG_HOME": home,
                   "GEMINI_API_KEY": "offline-fixture", "NO_PROXY": "127.0.0.1,localhost",
                   "LANG": "C.UTF-8"}
            cmd = [binary, "models", "list", "--server-url", f"http://127.0.0.1:{server.server_port}",
                   "--output-format", "json", *flags]
            proc = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=10)
            try:
                receipt, names = audit(proc.stdout.splitlines(), proc.returncode)
                status = 0 if receipt["matches"] else 1
            except ValueError:
                status, names = 2, None
            result = (proc.returncode, len(server.requests), status, len(names or []))
            print(json.dumps(dict(case=label, producer_exit=result[0], requested_pages=result[1],
                                  receipt_exit=result[2], projected_count=result[3])))
            if result != expected or any(path != "/v1beta/models" for path, _ in server.requests):
                raise RuntimeError(f"Unexpected fixture outcome: {label}: {result}")
        finally:
            server.shutdown()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("binary", type=Path)
    binary = p.parse_args().binary.resolve()
    if hashlib.sha256(binary.read_bytes()).hexdigest() != BINARY_SHA256:
        p.exit(2, "Binary does not match the pinned official Linux x86_64 v0.8.0 build.\n")
    p1 = {"models": [model("old-a"), model("old-b")], "nextPageToken": "p2"}
    p2 = {"models": [model("new-c")]}
    two = {"": p1, "p2": p2}
    cases = [
        ("default", two, [], (0, 1, 1, 0)),
        ("all", two, ["--all"], (0, 2, 0, 3)),
        ("default projection", two, ["--jq", ".models[].name"], (0, 1, 2, 0)),
        ("all projection", two, ["--all", "--jq", ".models[].name"], (0, 2, 2, 0)),
        ("bounded projection", two, ["--all", "--max-pages", "1", "--jq", ".models[].name"], (0, 1, 2, 0)),
        ("bounded raw", two, ["--all", "--max-pages", "1"], (0, 1, 1, 0)),
        ("empty intermediate", {"": p1, "p2": {"models": [], "nextPageToken": "p3"}, "p3": p2}, ["--all"], (0, 3, 0, 3)),
        ("repeated", {"": p1, "p2": {"models": [model("new-c")], "nextPageToken": "p2"}}, ["--all"], (1, 2, 1, 0)),
        ("error after partial", {"": p1, "p2": "error"}, ["--all"], (2, 2, 1, 0)),
    ]
    for label, pages, flags, expected in cases:
        run(str(binary), label, pages, flags, expected)


if __name__ == "__main__":
    main()

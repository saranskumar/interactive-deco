"""
server.py — Zero-dependency web server for managing Interactive Deco.

Serves the Web Dashboard at http://localhost:8000 and provides REST endpoints:
  GET  /api/presets  — Read presets.json
  POST /api/presets  — Save presets.json
  GET  /api/session  — Read session.json
  POST /api/session  — Save session.json
  POST /api/launch   — Start/Restart python main.py
"""

import http.server
import json
import os
import subprocess
import sys
from pathlib import Path

PORT = 8000
WEB_DIR = Path(__file__).parent / "web"
PRESETS_FILE = Path(__file__).parent / "presets.json"
SESSION_FILE = Path(__file__).parent / "session.json"

main_process: subprocess.Popen | None = None


class DecoRequestHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB_DIR), **kwargs)

    def log_message(self, format, *args):
        # Clean custom logging
        print(f" [Web] {self.command} {self.path} → {args[1]}")

    def _send_json(self, data, status=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_body_json(self):
        content_length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(content_length)
        return json.loads(raw.decode("utf-8"))

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        if self.path == "/api/presets":
            if PRESETS_FILE.exists():
                data = json.loads(PRESETS_FILE.read_text())
            else:
                data = {"areas": []}
            self._send_json(data)
        elif self.path == "/api/session":
            if SESSION_FILE.exists():
                data = json.loads(SESSION_FILE.read_text())
            else:
                data = {"tiles": []}
            self._send_json(data)
        elif self.path == "/api/status":
            global main_process
            running = main_process is not None and main_process.poll() is None
            self._send_json({"running": running})
        else:
            super().do_GET()

    def do_POST(self):
        global main_process
        if self.path == "/api/presets":
            data = self._read_body_json()
            PRESETS_FILE.write_text(json.dumps(data, indent=2))
            self._send_json({"status": "ok", "message": "Presets saved"})
        elif self.path == "/api/session":
            data = self._read_body_json()
            SESSION_FILE.write_text(json.dumps(data, indent=2))
            self._send_json({"status": "ok", "message": "Session saved"})
        elif self.path == "/api/launch":
            if main_process and main_process.poll() is None:
                main_process.terminate()
            main_process = subprocess.Popen([sys.executable, "main.py"])
            self._send_json({"status": "ok", "message": "App launched"})
        elif self.path == "/api/stop":
            if main_process and main_process.poll() is None:
                main_process.terminate()
                main_process = None
            self._send_json({"status": "ok", "message": "App stopped"})
        else:
            self.send_error(404, "Endpoint Not Found")


def run():
    os.chdir(Path(__file__).parent)
    server_address = ("", PORT)
    httpd = http.server.HTTPServer(server_address, DecoRequestHandler)
    print("=" * 65)
    print(f" 🌐 Interactive Deco Web Dashboard running at:")
    print(f"    http://localhost:{PORT}")
    print("=" * 65)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n Server stopped.")


if __name__ == "__main__":
    run()

"""Serve the local dashboard. Use --ssh USER@HOST for read-only telemetry."""
import argparse
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
from threading import Thread
import time


def poll(host, port, until, history):
    command = ["ssh", "-T", "-oBatchMode=yes", "-oStrictHostKeyChecking=yes", "-oForwardAgent=no",
               "-oConnectTimeout=8", "-p", str(port), host, "cd ~/rq11-4090 && python3 -m server.telemetry"]
    while True:
        try:
            sample = json.loads(subprocess.check_output(command, timeout=22))
            sample["until"] = until
            # Keep full details for the latest sample only.
            fields = ("time", "gpu", "seconds", "tokens", "status", "step")
            history["points"] = (history["points"] + [{k: sample[k] for k in fields}])[-122:]
            history.update(sample=sample, error=None)
        except (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError):
            history["error"] = "SSH telemetry unavailable. Check access and the VM project directory. Retrying."
        time.sleep(30)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ssh", help="SSH destination, e.g. user@host")
    parser.add_argument("--port", type=int, default=22, help="SSH port")
    parser.add_argument("--until", type=datetime.fromisoformat, help="Rental expiry with timezone")
    parser.add_argument("--listen", type=int, default=8765, help="Local port")
    args = parser.parse_args()
    if args.until and args.until.tzinfo is None:
        parser.error("Supply the timezone offset with expiry")
    if args.ssh and args.ssh.startswith("-"):
        parser.error("Invalid SSH destination")
    history = dict(points=[], sample=None, error=None)
    page = Path(__file__).with_name("dashboard.html").read_bytes()
    if args.ssh:
        page = page.replace(b'data-source="demo"', b'data-source="ssh"', 1)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get("Host") not in (f"127.0.0.1:{args.listen}", f"localhost:{args.listen}"):
                return self.send_error(403)
            if self.path == "/":
                payload, kind = page, "text/html"
            elif self.path == "/data" and args.ssh:
                payload, kind = json.dumps(history).encode(), "application/json"
            else:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; "
                             "style-src 'unsafe-inline'; connect-src 'self'; img-src data:; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", args.listen), Handler) as http:
        if args.ssh:
            Thread(target=poll, args=(args.ssh, args.port, args.until.timestamp() if args.until else None,
                                      history), daemon=True).start()
        print(f"Open http://127.0.0.1:{args.listen}/", "SSH" if args.ssh else "Simulation", flush=True)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()

"""Serve the local dashboard. Use --ssh USER@HOST for read-only telemetry."""
import argparse
from contextlib import ExitStack
from ipaddress import IPv4Address, IPv4Interface, IPv4Network
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
from threading import Thread
import time


def poll(host, port, until, history, control=None):
    command = ["ssh", "-T", "-oBatchMode=yes", "-oStrictHostKeyChecking=yes", "-oForwardAgent=no",
               "-oConnectTimeout=8", "-p", str(port), host, "cd ~/rq11-4090 && python3 -m server.telemetry"]
    if control:
        command[1:1] = ["-S", str(control)]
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


def lan_interface(value):
    """Only allow an explicit RFC 1918 address and its local subnet."""
    interface = IPv4Interface(value)
    if "/" not in value or not any(interface.network.subnet_of(IPv4Network(block))
            for block in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")):
        raise argparse.ArgumentTypeError("Supply the local private IPv4 address with prefix, e.g. 192.168.1.5/24")
    if interface.ip in (interface.network.network_address, interface.network.broadcast_address):
        raise argparse.ArgumentTypeError("Expected a usable host address")
    return interface


class LanServer(ThreadingHTTPServer):
    def verify_request(self, request, client_address):
        return IPv4Address(client_address[0]) in self.subnet


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ssh", help="SSH destination, e.g. user@host")
    parser.add_argument("--control", type=Path, help="Reuse an authenticated OpenSSH control socket")
    parser.add_argument("--port", type=int, default=22, help="SSH port")
    parser.add_argument("--until", type=datetime.fromisoformat, help="Rental expiry with timezone")
    parser.add_argument("--listen", type=int, default=8765, help="Local port")
    parser.add_argument("--lan", type=lan_interface, metavar="IP/PREFIX",
                        help="Also serve read-only data to this private LAN over HTTP")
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
            host, port = self.server.server_address
            names = [f"{host}:{port}"]
            if host == "127.0.0.1":
                names.append(f"localhost:{port}")
            if len(self.headers.get_all("Host", [])) != 1 or self.headers["Host"] not in names:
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

    with ExitStack() as stack:
        http = stack.enter_context(ThreadingHTTPServer(("127.0.0.1", args.listen), Handler))
        if args.lan:
            address = str(args.lan.ip)
            lan = stack.enter_context(LanServer((address, args.listen), Handler))
            lan.subnet = args.lan.network
            Thread(target=lan.serve_forever, daemon=True).start()
            stack.callback(lan.shutdown)
            print(f"LAN http://{address}:{args.listen}/ (read-only, {lan.subnet})", flush=True)
        if args.ssh:
            Thread(target=poll, args=(args.ssh, args.port, args.until.timestamp() if args.until else None,
                                      history, args.control), daemon=True).start()
        print(f"Open http://127.0.0.1:{args.listen}/", "SSH" if args.ssh else "Simulation", flush=True)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()

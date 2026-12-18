"""Fetch the two checksum-verified archives for each batch as they become available."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tarfile
import time

from server.collect import sha


def receive(host, opts, folder, name, checksum):
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / name
    marker = folder / (name + ".sha256")
    line = f"{checksum}  {name}\n"
    if marker.is_file() and marker.read_text() == line and dest.is_file():
        return
    tmp = folder / (name + ".part")
    subprocess.run(["scp", *opts, f"{host}:rq11-4090/exports/{folder.name}/{name}", str(tmp)],
                   check=True, timeout=1800)
    if sha(tmp) != checksum:
        raise ValueError("Transfer checksum mismatch")
    if name == "evaluation.tar.gz":
        with tarfile.open(tmp) as archive:
            for file in ("report.md", "paper.csv", "evaluation.json", "targets.csv"):
                entry = archive.getmember(file)
                if not entry.isfile() or entry.size > 2_000_000:
                    raise ValueError("Unexpected report member")
                stage = folder / (file + ".part")
                stage.write_bytes(archive.extractfile(entry).read())
                stage.replace(folder / file)
    tmp.replace(dest)
    marker.write_text(line)
    print("Verified", dest, flush=True)


def collect(host, opts, output):
    command = """cd ~/rq11-4090 || exit 1
for f in exports/batch-*/*.tar.gz.sha256; do
    if [ -f "$f" ]; then echo "$f $(cat "$f")"; fi
done"""
    lines = subprocess.check_output(["ssh", "-T", *opts, host, command], text=True, timeout=30)
    done = set()
    for line in lines.splitlines():
        m = re.fullmatch(r"exports/(batch-[124])/(responses\.tar\.gz|evaluation\.tar\.gz)\.sha256 ([a-f0-9]{64})  \2", line)
        if not m:
            raise ValueError("Unexpected checksum record")
        batch, name, digest = m.groups()
        receive(host, opts, output / batch, name, digest)
        done.add((batch, name))
    return len(done) == 6


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host")
    parser.add_argument("--control", type=Path)
    parser.add_argument("--port", type=int, default=22)
    args = parser.parse_args()
    if args.host.startswith("-"):
        parser.error("Expected SSH destination")
    opts = ["-oBatchMode=yes", "-oStrictHostKeyChecking=yes", "-oForwardAgent=no",
            "-oConnectTimeout=10", f"-oPort={args.port}"]
    if args.control:
        opts += [f"-oControlPath={args.control.resolve()}"]
    os.umask(0o077)
    deadline = time.monotonic() + 60 * 3600
    print("Watching for independent batch exports", flush=True)
    while time.monotonic() < deadline:
        try:
            if collect(args.host, opts, Path("runs/4090-comparison")):
                break
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, ValueError) as exc:
            print("Transfer failed, retrying:", exc, flush=True)
        time.sleep(30)

"""Wait for the VM comparison, then download and verify the reports and raw archive."""
import argparse
import hashlib
from pathlib import Path
import os
import re
import subprocess
import tarfile
import time

REPORTS = ("report.md", "paper.csv", "pairs.csv", "summary.csv", "overall.csv", "evaluation.json")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def unpack(archive, output):
    # Only copy the expected aggregate files and never follow archive paths or links.
    with tarfile.open(archive, "r:gz") as tar:
        for name in REPORTS:
            entry = tar.getmember("comparison/" + name)
            if not entry.isfile() or entry.size > 2_000_000:
                raise ValueError(f"Unexpected report member: {name}")
            tmp = output / (name + ".part")
            tmp.write_bytes(tar.extractfile(entry).read())
            tmp.replace(output / name)


def collect(host, options, output):
    ssh = ["ssh", "-T", *options, host]
    status = """cd ~/rq11-4090 || exit 1
if [ -f rq11-comparisons.tar.gz.sha256 ]; then
    cat rq11-comparisons.tar.gz.sha256
    latest=$(ls -1 rq11-results-*.tar.gz.sha256 | tail -1)
    cat "$latest"
elif tmux has-session -t =rq11-score 2>/dev/null; then
    echo waiting
else
    echo stopped
fi"""
    result = subprocess.check_output(ssh + [status], text=True, timeout=30).strip()
    if result == "waiting":
        return False
    if result == "stopped":
        raise RuntimeError("Scoring stopped before creating an archive. Inspect logs/compare.log on VM.")
    lines = result.splitlines()
    if len(lines) != 2:
        raise ValueError("Unexpected archive list")
    for line, pattern in zip(lines, (r"rq11-comparisons", r"rq11-results-\d{8}T\d{6}Z"), strict=True):
        match = re.fullmatch(r"([a-f0-9]{64})  (" + pattern + r"\.tar\.gz)", line)
        if not match:
            raise ValueError("Invalid checksum record")
        checksum, name = match.groups()
        dest = output / name
        if not dest.exists() or sha(dest) != checksum:
            tmp = output / (name + ".part")
            subprocess.run(["scp", *options, host + ":rq11-4090/" + name, str(tmp)],
                           check=True, timeout=1800)
            if sha(tmp) != checksum:
                raise ValueError("Bad transfer checksum")
            tmp.replace(dest)
        (output / (name + ".sha256")).write_text(line + "\n")
        print("Verified", dest, flush=True)
        if name == "rq11-comparisons.tar.gz":
            unpack(dest, output)
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host")
    parser.add_argument("--control", type=Path)
    parser.add_argument("--port", type=int, default=22)
    parser.add_argument("--wait", action="store_true")
    args = parser.parse_args()
    if args.host.startswith("-"):
        parser.error("Expected SSH destination")
    opts = ["-oBatchMode=yes", "-oStrictHostKeyChecking=yes", "-oForwardAgent=no",
            "-oConnectTimeout=10", f"-oPort={args.port}"]
    if args.control:
        opts += [f"-oControlPath={args.control.resolve()}"]
    os.umask(0o077)
    output = Path("runs/4090-comparison")
    output.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + 60 * 3600
    while True:
        try:
            if collect(args.host, opts, output):
                break
            print("Waiting for all 7,050 scores and the final VM report.", flush=True)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            if not args.wait:
                raise
            print("Could not reach VM. Will retry in five minutes.", flush=True)
        if not args.wait or time.monotonic() >= deadline:
            break
        time.sleep(300)

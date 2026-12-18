"""Stage the pinned safetensors snapshot in a portable Hugging Face cache."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time

from rq11 import study


def valid(path, size, digest):
    if not path.is_file() or path.stat().st_size != size:
        return False
    # Hub LFS objects use SHA-256. Small files use Git blob IDs.
    with path.open("rb") as stream:
        if len(digest) == 64:
            return hashlib.file_digest(stream, "sha256").hexdigest() == digest
        return hashlib.sha1(f"blob {size}\0".encode() + stream.read()).hexdigest() == digest


def stage(root, check=False):
    spec = json.loads(Path(__file__).with_name("model.json").read_bytes())
    if spec["revision"] != study.MODEL_REV:
        raise ValueError("Update the snapshot checksums for this revision")
    folder = root / ("models--" + study.MODEL.replace("/", "--")) / "snapshots" / study.MODEL_REV
    folder.mkdir(parents=True, exist_ok=True)
    for name, (size, digest) in sorted(spec["files"].items(), key=lambda item: item[1][0]):
        path = folder / name
        print(f"Checking {name} ({size:,} bytes)", flush=True)
        if valid(path, size, digest):
            continue
        if check or path.exists():
            raise ValueError(f"Missing or invalid {path}. Move any corrupt file aside and retry.")
        part = path.with_suffix(path.suffix + ".part")
        # Restart curl so each retry uses the current file length and a fresh redirect.
        failures = 0
        while not part.exists() or part.stat().st_size < size:
            offset = part.stat().st_size if part.exists() else 0
            result = subprocess.run([
                "curl", "--http1.1", "--fail", "--silent", "--show-error", "--location",
                "--proto", "=https", "--connect-timeout", "30", "--speed-limit", "1024",
                "--speed-time", "90", "--continue-at", "-", "--output", str(part),
                f"https://huggingface.co/{study.MODEL}/resolve/{study.MODEL_REV}/{name}"])
            if result.returncode == 0:
                break
            saved = part.stat().st_size if part.exists() else 0
            failures = 0 if saved > offset else failures + 1
            if failures >= 12 or result.returncode not in {5, 6, 7, 16, 18, 22, 28, 35, 52, 55, 56, 92}:
                result.check_returncode()
            print(f"Transfer interrupted. Resuming {name} at {saved:,} bytes.", flush=True)
            time.sleep(min(60, 3 * 2**failures))
        if not valid(part, size, digest):
            raise ValueError(f"Bad download. Check or move aside {part} and retry.")
        part.replace(path)
    print("Verified", folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hub", type=Path, default=Path("hub"))
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    stage(args.hub, args.check)

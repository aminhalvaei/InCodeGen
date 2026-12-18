"""Read-only terminal monitor. Run on the rental VM over SSH."""
import argparse
from datetime import datetime, timezone
import fcntl
import json
from pathlib import Path
import shutil
import subprocess
import time

from rq11 import study

TOTALS = {d: n * len(study.PROMPTS) for d, n in study.SIZES.items()}
TOTAL = sum(TOTALS.values())


def duration(seconds):
    minutes = max(0, round(seconds / 60))
    return f"{minutes // 60}h {minutes % 60:02}m"


def active():
    try:
        with Path(".run.lock").open() as lock:
            fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
    except FileNotFoundError:
        return False
    except BlockingIOError:
        return True
    return False


def hardware():
    try:
        result = subprocess.check_output([
            "nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw",
            "--format=csv,noheader,nounits", "-i", "0"], text=True, timeout=4, stderr=subprocess.DEVNULL)
        name, load, used, total, temp, power = result.strip().split(", ")
        return f"{name}   {load}% busy   VRAM {used}/{total} MiB   {temp} C   {power} W"
    except (OSError, ValueError, subprocess.SubprocessError):
        return "GPU unavailable. Check nvidia-smi on the VM."


def progress(folder):
    counts = dict.fromkeys(TOTALS, 0)
    seconds = tokens = bad = 0
    newest = None
    for path in folder.glob("*.json"):
        try:
            row = json.loads(path.read_bytes())
            elapsed, length = float(row["seconds"]), int(row["output_tokens"])
            modified = path.stat().st_mtime
            counts[row["dataset"]] += 1
        except (OSError, KeyError, ValueError, TypeError):
            bad += 1
            continue
        seconds += elapsed
        tokens += length
        newest = max(newest or 0, modified)
    return counts, seconds, tokens, newest, bad


def dashboard(until=None):
    now = time.time()
    print("RQ1.1   |   DeepSeek 6.7B FP16   |  ", datetime.fromtimestamp(now, timezone.utc).strftime("%F %T UTC"))
    state = Path("logs/status")
    running = active()
    step = "idle"
    if state.exists():
        step, start, status, log = state.read_text().split()
        if status == "running":
            status = f"running for {duration(now - float(start))}" if running else "INTERRUPTED (lock released)"
        print(f"Last step: {step}   {status}   |   {log}")
    else:
        print("Waiting for the first step")
    print(hardware())
    mem = Path("/proc/meminfo").read_text().splitlines()
    ram = {s.split(':')[0]: int(s.split()[1]) / 2**20 for s in mem}
    print(f"RAM free {ram['MemAvailable']:.1f}/{ram['MemTotal']:.1f} GiB   Disk free {shutil.disk_usage('.').free / 2**30:.1f} GiB")
    if step == "setup":
        spec = json.loads(Path("server/model.json").read_bytes())
        expected = sum(size for size, _ in spec["files"].values())
        have = sum(p.stat().st_size for p in Path("assets/hub").rglob("*") if p.is_file())
        print(f"Model files on disk: {have / 1e9:.2f}/{expected / 1e9:.2f} GB")
    for path in sorted(Path("runs").glob("*/benchmark.json")):
        report = json.loads(path.read_bytes())
        parts = []
        for trial in report["trials"]:
            result = trial["status"]
            if result == "complete":
                changed = len(trial["changed_responses"])
                result = f"{trial['tokens_per_second']} tok/s, {changed} changed"
            parts.append(f"B{trial['batch_size']} {result}")
        print(path.parent.name, " | ".join(parts))
    counts, seconds, tokens, latest, bad = progress(Path("runs/full/responses"))
    done = sum(counts.values())
    print(f"Saved {done:,}/{TOTAL:,} ({done/TOTAL:.1%})   " +
          "   ".join(f"{d} {n}/{TOTALS[d]}" for d, n in counts.items()))
    if bad:
        print(f"WARNING: {bad} unreadable records. Run verification.")
    remaining = None
    if seconds > 0 and done:
        remaining = max(0, (TOTAL - done) * seconds / done)
        age = int(now - latest)
        print(f"Mean {tokens/seconds:.1f} tok/s   Estimated GPU time left {duration(remaining)}   Last save {age}s ago")
        if running and step in ("start", "full") and age > 600:
            print("CHECK LOG: no new checkpoint in 10 minutes")
    if until:
        left = until.timestamp() - now
        print("Rental time left:", duration(left) if left > 0 else "EXPIRED")
        if remaining is not None and left < remaining + 3600:
            print("WARNING: less than one hour of margin for backup and transfer")
    latest_backup = max(Path(".").glob("rq11-results-*.tar.gz.sha256"), default=None)
    print("Latest server archive:", latest_backup.stem if latest_backup else "none")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--until", type=datetime.fromisoformat, help="Rental expiry with UTC offset")
    parser.add_argument("--watch", action="store_true", help="Refresh every 30 seconds")
    args = parser.parse_args()
    if args.until and args.until.tzinfo is None:
        parser.error("Include the rental timezone offset, for example +03:30")
    while True:
        if args.watch:
            print("\033[2J\033[H", end="")
        try:
            dashboard(args.until)
        except (OSError, ValueError, KeyError) as exc:
            if not args.watch:
                raise
            print("Status read failed:", exc)
        if not args.watch:
            break
        time.sleep(30)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass

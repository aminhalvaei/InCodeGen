"""Follow a running batch-4 job with batch 2 and the paused batch 1."""
import fcntl
import json
import os
from pathlib import Path
import subprocess
import time

from rq11 import generate, score
from server import check, monitor

RUNS = Path("runs")
ACTIVE = RUNS / "full"


def size_of(folder):
    return json.loads((folder / "manifest.json").read_bytes())["batch_size"]


def verify(folder, size):
    check.require(size_of(folder) == size, f"Unexpected configuration in {folder}")
    rows = score.responses(folder, partial=False)
    check.require(all(0 < r["batch_count"] <= size and isinstance(r["response"], str)
                      and 0 < r["output_tokens"] <= 1024 for r in rows), "Bad checkpoint")


def run():
    os.environ["RQ11_COMPARE_BATCHES"] = "1"
    os.environ["RQ11_ACCEPT_MBPP2_DRIFT"] = "1"
    # Match the existing environment before spending time on the other runs.
    if (RUNS / "paused-batch1").exists():
        expected = dict(check.read(RUNS / "capacity/manifest.json"), batch_size=1)
        check.require(check.read(RUNS / "paused-batch1/manifest.json") == expected,
                      "Paused run does not match the baseline")
    for size in (4, 2, 1):
        archived = RUNS / f"batch-{size}"
        if archived.exists():
            verify(archived, size)
            continue
        print(f"Following batch {size}", flush=True)
        if monitor.active():
            check.require(size_of(ACTIVE) == size, "Another run is active")
            while monitor.active():
                time.sleep(15)
            status = Path("logs/status").read_text().split()
            check.require(status[0] == "full" and status[2] == "passed",
                          "Generation stopped before completing the current run")
        else:
            if size == 1 and not ACTIVE.exists() and (RUNS / "paused-batch1").exists():
                (RUNS / "paused-batch1").rename(ACTIVE)
            if ACTIVE.exists():
                check.require(size_of(ACTIVE) == size, "Unexpected active manifest")
            subprocess.run(["bash", "server/run.sh", "full", str(size)], check=True)
        verify(ACTIVE, size)
        if size != 1:
            check.require(not archived.exists(), "Refusing to overwrite an existing batch")
            ACTIVE.rename(archived)
        print(f"Batch {size} complete and verified", flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    with open(".sequence.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            run()
        except Exception as exc:
            generate.save(RUNS / "sequence.json", {"status": "stopped", "reason": str(exc)})
            raise
        generate.save(RUNS / "sequence.json", {"status": "complete", "order": [4, 2, 1]})

"""One read-only snapshot for the laptop. Never transmit prompts, responses or raw logs."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import time

from server import monitor


def gpu():
    fields = "name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw"
    try:
        values = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=" + fields, "--format=csv,noheader,nounits", "-i", "0"],
            timeout=5, text=True, stderr=subprocess.DEVNULL).strip().split(", ")
        return dict(zip(["name", "load", "vram", "capacity", "temp", "power"],
                        [values[0]] + [float(v) if re.fullmatch(r"[0-9.]+", v) else None
                                       for v in values[1:]], strict=True))
    except (OSError, ValueError, subprocess.SubprocessError):
        return {}


def events():
    # Keep only known progress lines. Installer logs may contain credentials.
    result = []
    safe = re.compile(r"Batch \d+(?:/\d+ \| session ETA [0-9.]+ min| \| \d+/\d+)|"
                      r"Checking [\w.-]+ \([\d,]+ bytes\)|Verified [\d,]+ prompts|"
                      r"Verified 2350 response files and prompt hashes|"
                      r"Setup complete\. Inference uses only local files\.|"
                      r"APPS 4727 P_T_CC passed with 1,903 input and 1,024 output tokens")
    if Path("comparison/evaluation.json").is_file():
        generated, scored = [], []
        for batch in (4, 2, 1):
            folder = Path(f"runs/batch-{batch}")
            if not folder.exists():
                folder = Path("runs/paused-batch1" if batch == 1 and Path("runs/paused-batch1").exists() else "runs/full")
            manifest = folder / "manifest.json"
            n = 0
            if manifest.exists() and json.loads(manifest.read_bytes())["batch_size"] == batch:
                n = len(list((folder / "responses").glob("*.json")))
            generated.append(f"B{batch} {n:,}")
            scored.append(f"B{batch} {len(list(Path(f'comparison/batch-{batch}').glob('*.json'))):,}")
        result += ["Generated  ·  " + "  /  ".join(generated), "Scored  ·  " + "  /  ".join(scored)]
        if Path("comparison/report.md").exists():
            result.insert(0, "Batch comparisons and Table 4 report ready")
    for path in sorted(Path("logs").glob("*.log"), reverse=True)[:5]:
        with path.open("rb") as f:
            f.seek(max(0, path.stat().st_size - 16384))
            lines = f.read().decode(errors="replace").splitlines()
        for line in reversed(lines):
            if safe.fullmatch(line):
                result.append(line)
            if len(result) == 40:
                return result
    return result


def snapshot():
    now = time.time()
    state = Path("logs/status")
    step, start, status = "idle", now, "idle"
    if state.exists():
        step, start, status, _ = state.read_text().split()
        if status == "running" and not monitor.active():
            status = "interrupted"
    counts, seconds, tokens, latest, bad = monitor.progress(Path("runs/full/responses"))
    trials = []
    for path in sorted(Path("runs").glob("*/benchmark.json")):
        report = json.loads(path.read_bytes())
        for row in report["trials"]:
            trials.append(dict(limit=report["max_new_tokens"], size=row["batch_size"],
                               speed=row.get("tokens_per_second"), peak=row.get("peak_gib"),
                               changes=len(row.get("changed_responses", [])), status=row["status"],
                               run=path.parent.name))
    manifest = Path("runs/full/manifest.json")
    archive = max(Path(".").glob("rq11-results-*.tar.gz.sha256"), default=None)
    mem = {s.split(":")[0]: int(s.split()[1]) / 2**20
           for s in Path("/proc/meminfo").read_text().splitlines()}
    disk = shutil.disk_usage(".")
    return dict(time=now, step=step, start=float(start), status=status, gpu=gpu(),
                counts=counts, seconds=seconds, tokens=tokens, latest=latest, bad=bad,
                trials=trials, logs=events(), batch=json.loads(manifest.read_bytes())["batch_size"]
                if manifest.exists() else None, ram=[mem["MemTotal"]-mem["MemAvailable"], mem["MemTotal"]],
                disk=[disk.used / 2**30, disk.total / 2**30],
                backup=archive.stem if archive else None,
                downloaded=sum(p.stat().st_size for p in Path("assets/hub").rglob("*") if p.is_file())
                if step == "setup" else None)


if __name__ == "__main__":
    print(json.dumps(snapshot(), allow_nan=False))

"""Publish each verified generation and its scored Table 4 report independently."""
from collections import defaultdict
import csv
import fcntl
import hashlib
import json
import os
from pathlib import Path
import tarfile
import time

from rq11 import generate, score, study

ORDER = (4, 2, 1)
TOTAL = sum(study.SIZES.values()) * len(study.PROMPTS)


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def publish(folder, name, files):
    dest = folder / (name + ".tar.gz")
    tmp = folder / (name + ".part")
    with tarfile.open(tmp, "w:gz") as archive:
        for path, relative in files:
            if not path.is_file() or path.is_symlink():
                raise ValueError(f"Expected regular file {path}")
            archive.add(path, relative, recursive=False)
    tmp.replace(dest)
    tmp.write_text(f"{sha(dest)}  {dest.name}\n")
    tmp.replace(folder / (dest.name + ".sha256"))
    print("Published", dest, flush=True)


def report(size, groups, output):
    score.compare(groups, output / "paper.csv")
    with (output / "paper.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 15 or any(row["complete"] != "True" for row in rows):
        raise ValueError("Incomplete Table 4 comparison")
    def fmt(x):
        return f"{float(x):.2f}" if x else "—"
    def mae(metric):
        deltas = [r[metric + "_delta_pp"] for r in rows]
        return fmt(sum(abs(float(v)) for v in deltas) / len(rows)) if all(deltas) else "—"
    numpy = sum(r["numpy"] for cell in groups.values() for r in cell)
    lines = [f"# Batch {size} vs. ICSE 2026 Table 4", "",
             "DeepSeek-Coder-6.7B-Instruct · FP16 · 2,350 responses · 1,024-token limit", "",
             "Each delta is measured accuracy minus the paper’s rounded percentage, in percentage points.",
             "Test accuracy pools assertion groups. Task accuracy counts fully passing suites.",
             f"Mean absolute error across 15 cells was {mae('test')} pp for tests and {mae('task')} pp for tasks.", "",
             "| Dataset | Prompt | Test % | Paper % | Δ pp | Task % | Paper % | Δ pp |",
             "|---|---|---:|---:|---:|---:|---:|---:|"]
    for row in rows:
        values = [fmt(row[k]) for k in ("test_pct", "test_target", "test_delta_pp",
                                        "task_pct", "task_target", "task_delta_pp")]
        lines.append("| " + " | ".join([row["dataset"], row["prompt"], *values]) + " |")
    lines += ["", f"CPython WASI lacks NumPy. {numpy} extracted blocks mention NumPy or np.",
              f"Timeouts include {sum(int(r['timeouts']) for r in rows)} assertion groups and "
              f"{sum(int(r['suite_timeouts']) for r in rows)} suites.",
              "The authors’ released script sets batch size 32. The paper does not confirm the historical setting."]
    (output / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def process(size, root=Path("runs"), scores=Path("comparison"), exports=Path("exports")):
    folder = exports / f"batch-{size}"
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / "evaluation.tar.gz.sha256").exists():
        return True
    run = root / (f"batch-{size}" if size != 1 else "full")
    if size == 1 and (not (root / "sequence.json").exists()
                      or read(root / "sequence.json")["status"] != "complete"):
        return False
    if not (run / "manifest.json").exists():
        return False
    if read(run / "manifest.json") != dict(read(root / "capacity/manifest.json"), batch_size=size):
        raise ValueError("Manifest mismatch")
    ready = (folder / "responses.tar.gz.sha256").exists()
    scored = scores / f"batch-{size}"
    if ready and len(list(scored.glob("*.json"))) < TOTAL:
        return False
    records = score.responses(run, partial=False)
    files = [generate.filename(r) for r in records]
    if not ready:
        raw = [(run / "responses" / name, "responses/" + name) for name in files]
        raw.extend((run / f, f) for f in ("manifest.json", "batch-decision.json") if (run / f).exists())
        publish(folder, "responses", raw)
    if not all((scored / name).is_file() for name in files):
        return False
    provenance = read(scores / "evaluation.json")
    if (provenance["targets"] != sha(study.ROOT / "targets.csv")
            or provenance["baseline"] != read(root / "capacity/manifest.json")):
        raise ValueError("Evaluation provenance mismatch")
    groups = defaultdict(list)
    for rec, name in zip(records, files, strict=True):
        result = read(scored / name)
        if (result["batch"] != size or generate.key(result) != generate.key(rec)
                or result["file_sha256"] != sha(run / "responses" / name)):
            raise ValueError(f"Stale score {name}")
        groups[rec["dataset"], rec["prompt"]].append(result)
    report(size, groups, folder)
    entries = [(scored / name, "scores/" + name) for name in files]
    entries += [(folder / "report.md", "report.md"), (folder / "paper.csv", "paper.csv"),
                (scores / "evaluation.json", "evaluation.json"), (study.ROOT / "targets.csv", "targets.csv")]
    publish(folder, "evaluation", entries)
    return True


if __name__ == "__main__":
    os.umask(0o077)
    with open(".reports.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        print("Watching batches", ORDER, flush=True)
        while not all([process(s) for s in ORDER]):
            time.sleep(20)

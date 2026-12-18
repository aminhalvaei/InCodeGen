"""Score matched generations in isolated WASI guests and compare with Table 4."""
import argparse
import csv
import fcntl
import json
import os
from collections import defaultdict
from importlib.metadata import version
from itertools import combinations
from pathlib import Path
import re
import time

from . import generate, pilot_wasi, score, study

SIZES = (4, 2, 1)
PAIRS = tuple(combinations(SIZES, 2))


def read(path):
    return json.loads(path.read_bytes())


def write_csv(path, rows):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: round(v, 6) if isinstance(v, float) else v for k, v in row.items()})
    tmp.replace(path)


def difference(a, b):
    return None if a is None or b is None else a - b


def paired(a, b):
    if not a or a.keys() != b.keys():
        raise ValueError("Mismatched task sets")
    result = {"n": len(a)}
    for key in ("response_sha256", "block_sha256", "suite"):
        changed = sum(a[i][key] != b[i][key] for i in a)
        name = key.split("_")[0]
        result[name + "_changes"] = changed
        result[name + "_change_pct"] = changed * 100 / len(a)
    for x, y, label in ((a, b, "a"), (b, a, "b")):
        result[label + "_only_pass"] = sum(x[i]["suite"] == "pass" and y[i]["suite"] != "pass" for i in a)
    return result


def compare(groups, targets, output):
    paper, pairs, timing = [], [], []
    for target in targets:
        d, p = target["dataset"], target["prompt"]
        cells = {s: groups[s][d, p] for s in SIZES}
        if any(len(c) != int(target["tasks"]) for c in cells.values()):
            raise ValueError(f"Incomplete cell {d} {p}")
        stats = {s: score.metrics(list(rows.values())) for s, rows in cells.items()}
        for s in SIZES:
            row = dict(dataset=d, prompt=p, batch=s, **stats[s])
            for metric in ("test", "task"):
                baseline = float(target[metric + "_pct"])
                row[metric + "_paper_pct"] = baseline
                row[metric + "_delta_pp"] = difference(stats[s][metric + "_pct"], baseline)
            row["numpy_mentions"] = sum(r["numpy"] for r in cells[s].values())
            paper.append(row)
        for a, b in PAIRS:
            row = dict(dataset=d, prompt=p, batch_a=a, batch_b=b, **paired(cells[a], cells[b]))
            for metric in ("test", "task"):
                row[metric + "_a_minus_b_pp"] = difference(stats[a][metric + "_pct"], stats[b][metric + "_pct"])
            pairs.append(row)
    all_rows = {s: {(cell, k): r for cell, rows in groups[s].items()
                    for k, r in rows.items()} for s in SIZES}
    for s, rows in all_rows.items():
        seconds = sum(r["seconds"] for r in rows.values())
        tokens = sum(r["output_tokens"] for r in rows.values())
        row = dict(batch=s, requests=len(rows), output_tokens=tokens,
                   generation_hours=seconds / 3600, tokens_per_second=tokens / seconds,
                   peak_allocated_gib=max(r["peak"] for r in rows.values()) / 2**30)
        for metric in ("test", "task"):
            deltas = [r[metric + "_delta_pp"] for r in paper if r["batch"] == s]
            row[metric + "_mae_pp"] = (sum(map(abs, deltas)) / len(deltas)
                                       if None not in deltas else None)
        timing.append(row)
    overall = [dict(batch_a=a, batch_b=b, **paired(all_rows[a], all_rows[b])) for a, b in PAIRS]
    write_csv(output / "paper.csv", paper)
    write_csv(output / "pairs.csv", pairs)
    write_csv(output / "overall.csv", overall)
    write_csv(output / "summary.csv", timing)
    lines = ["# Batch sizes 4, 2 and 1 against ICSE Table 4", "",
             "All runs use FP16 and greedy decoding. Each response was scored independently in CPython WASI.",
             "NumPy is unavailable. See numpy_mentions in paper.csv and the timeout counts.",
             "Test accuracy pools assertion groups. Task accuracy counts fully passing suites.",
             "Deltas are signed percentage points (run minus paper). MAE weights each of 15 cells equally.",
             "Generation hours sum inference times, excluding setup and scoring.", ""]
    def show(value):
        return "—" if value is None else f"{value:.2f}"
    def table(headers, rows, fields):
        lines.extend(["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)])
        for row in rows:
            values = [show(row[f]) if isinstance(row[f], float) or row[f] is None else str(row[f]) for f in fields]
            lines.append("| " + " | ".join(values) + " |")
        lines.append("")
    table(["Batch", "Hours", "Tokens/s", "Peak GiB", "Test MAE (pp)", "Task MAE (pp)"], timing,
          ["batch", "generation_hours", "tokens_per_second", "peak_allocated_gib", "test_mae_pp", "task_mae_pp"])
    table(["A", "B", "Matched", "Responses changed", "Blocks changed", "Only A passed", "Only B passed"],
          overall, ["batch_a", "batch_b", "n", "response_changes", "block_changes", "a_only_pass", "b_only_pass"])
    table(["Dataset", "Prompt", "Batch", "Test %", "Paper %", "Δ pp", "Task %", "Paper %", "Δ pp"],
          paper, ["dataset", "prompt", "batch", "test_pct", "test_paper_pct", "test_delta_pp",
                  "task_pct", "task_paper_pct", "task_delta_pp"])
    (output / "report.md").write_text("\n".join(lines), encoding="utf-8")


def evaluate(runner, setup, record):
    tests, block = score.split_tests(record["response"])
    results = [runner.outcome(setup + test) for test in tests]
    suite = runner.outcome(setup + block) if tests else "empty"
    return dict(tests=results, suite=suite, block_sha256=study.digest(block.encode()),
                numpy=bool(re.search(r"\b(numpy|np)\b", block)), seconds=record["seconds"],
                output_tokens=record["output_tokens"], peak=record["peak_allocated_bytes"])


def sources(root):
    for folder in ("batch-4", "batch-2", "paused-batch1", "full"):
        path = root / folder
        if (path / "manifest.json").exists():
            yield path


def follow(root, output, wasm):
    ref = read(root / "capacity/manifest.json")
    jobs = {generate.filename(j): j for j in study.jobs(study.SIZES)}
    fingerprint = study.digest("\n".join(j["input_sha256"] for j in jobs.values()).encode())
    if (ref["model"], ref["revision"], ref["study_revision"], ref["prompts_sha256"],
        ref["dtype"], ref["max_new_tokens"], ref["do_sample"]) != (
            study.MODEL, study.MODEL_REV, study.REV, fingerprint, "float16", 1024, False):
        raise ValueError("Unexpected baseline")
    provenance = dict(wasm=pilot_wasi.WASM_SHA, wasmtime=version("wasmtime"), baseline=ref,
                      targets=study.digest((study.ROOT / "targets.csv").read_bytes()),
                      code={p.name: study.digest(p.read_bytes()) for p in
                            map(Path, (__file__, pilot_wasi.__file__, score.__file__))})
    manifest = output / "evaluation.json"
    if manifest.exists() and read(manifest) != provenance:
        raise ValueError("Scoring environment changed")
    generate.save(manifest, provenance)
    runner = pilot_wasi.Runner(wasm)
    if runner.outcome("assert False") != "fail" or runner.outcome("assert True") != "pass":
        raise RuntimeError("WASI smoke check failed")
    setups = {(d, r["task_id"]): pilot_wasi.PRELUDE + r["prompt2"] + "\npass\n"
              for d in study.SIZES for r in study.load(d)}
    for key, setup in setups.items():
        if runner.outcome(setup) != "pass":
            raise RuntimeError(f"Canonical setup failed for {key}")
    print("All canonical setups passed", flush=True)
    groups = {s: defaultdict(dict) for s in SIZES}
    done = {s: {} for s in SIZES}
    def progress():
        counts = {s: len(rows) for s, rows in done.items()}
        generate.save(output / "progress.json", counts)
        print(counts, flush=True)
    while True:
        try:
            for folder in sources(root):
                config = read(folder / "manifest.json")
                s = config["batch_size"]
                if s not in SIZES or config != dict(ref, batch_size=s):
                    raise ValueError(f"Incompatible run {folder}")
                for path in sorted((folder / "responses").glob("*.json")):
                    if path.name in done[s]:
                        continue
                    rec = read(path)
                    job = jobs[path.name]
                    if (generate.key(rec) != generate.key(job) or rec["input_sha256"] != job["input_sha256"]
                            or not 0 < rec["batch_count"] <= s or not 0 < rec["output_tokens"] <= 1024):
                        raise ValueError(f"Bad response {path}")
                    digest = study.digest(path.read_bytes())
                    cache = output / f"batch-{s}" / path.name
                    result = read(cache) if cache.exists() else {}
                    if result.get("file_sha256") != digest:
                        d, task, prompt = generate.key(rec)
                        result = dict(evaluate(runner, setups[d, task], rec), file_sha256=digest,
                                      response_sha256=study.digest(rec["response"].encode()),
                                      dataset=d, task_id=task, prompt=prompt, batch=s)
                        generate.save(cache, result)
                    groups[s][rec["dataset"], rec["prompt"]][rec["task_id"]] = result
                    done[s][path.name] = digest
                    if len(done[s]) % 10 == 0:
                        progress()
        except FileNotFoundError as exc:
            # The sequence renames the entire directory between GPU runs.
            if not str(exc.filename).startswith(str(root / "full") + "/"):
                raise
            continue
        progress()
        status = root / "sequence.json"
        if status.exists() and read(status)["status"] == "complete" and all(len(d) == len(jobs) for d in done.values()):
            break
        time.sleep(30)
    for s in SIZES:
        folder = root / ("full" if s == 1 else f"batch-{s}")
        if read(folder / "manifest.json") != dict(ref, batch_size=s):
            raise ValueError("Final manifest mismatch")
        if {p.name: study.digest(p.read_bytes()) for p in (folder / "responses").glob("*.json")} != done[s]:
            raise ValueError("Responses changed during scoring")
    with (study.ROOT / "targets.csv").open() as f:
        targets = list(csv.DictReader(f))
    if len(targets) != 15 or len({(t["dataset"], t["prompt"]) for t in targets}) != 15:
        raise ValueError("Unexpected Table 4 targets")
    compare(groups, targets, output)
    print("Comparison complete", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("runs"))
    parser.add_argument("--output", type=Path, default=Path("comparison"))
    parser.add_argument("--wasm", type=Path, default=Path("python.wasm"))
    args = parser.parse_args()
    os.umask(0o077)
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / ".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        follow(args.root, args.output, args.wasm)

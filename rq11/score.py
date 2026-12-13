"""Check generated tests in disposable Docker containers, then compare against Table 4."""
import argparse
import csv
import json
from pathlib import Path
import subprocess
from collections import defaultdict

from .generate import filename, key, save
from .study import digest, jobs, load, MODEL, MODEL_REV, REV, ROOT, SIZES

IMAGE = "rq11-evaluator:local"


def extract(response):
    for marker in ("```python", "```"):
        if marker in response:
            return response.split(marker, 1)[1].split("```", 1)[0]
    return response


def split_tests(response):
    # Reconstruct divide_tests.py's line grouping. Retain the intact block for suite scoring.
    block = extract(response)
    tests, lines = [], []
    for line in block.split("\n"):
        lines.append(line)
        if "assert" in line:
            tests.append("\n".join(lines))
            lines = []
    return tests, block


def docker_evaluate(image, reference, tests, suite):
    command = ["docker", "run", "--rm", "-i", "--network=none", "--read-only",
               "--cap-drop=ALL", "--security-opt=no-new-privileges", "--pids-limit=32",
               "--cpus=1", "--memory=512m", "--memory-swap=512m", "--user=65534:65534", image]
    payload = {"reference": reference, "tests": tests, "suite": suite}
    result = subprocess.run(command, input=json.dumps(payload).encode(),
                            stdout=subprocess.PIPE, check=True, timeout=30 + 6 * len(tests))
    record = json.loads(result.stdout)
    statuses = {"pass", "fail", "timeout"}
    if (len(record["tests"]) != len(tests) or set(record["tests"]) - statuses
            or record["suite"] not in (statuses if tests else {"empty"})):
        raise ValueError("Invalid evaluator response")
    return record


def metrics(records):
    total = sum(len(row["tests"]) for row in records)
    passed = sum(row["tests"].count("pass") for row in records)
    empty = sum(not row["tests"] for row in records)
    no_pass = sum("pass" not in row["tests"] for row in records)
    solved = sum(row["suite"] == "pass" for row in records)
    return {
        "n": len(records), "assertions": total, "passed": passed, "empty": empty,
        "zero_pass": no_pass, "suites_passed": solved,
        "timeouts": sum(r["tests"].count("timeout") for r in records),
        "suite_timeouts": sum(r["suite"] == "timeout" for r in records),
        "test_pct": passed * 100 / total if total else None,
        "macro_pct": 100 * sum(r["tests"].count("pass") / max(1, len(r["tests"]))
                               for r in records) / len(records),
        "task_pct": 100 * solved / len(records),
        # Sensitivity to the upstream placeholder counted as a pass when zero tests passed.
        "placeholder_pct": 100 * (passed + no_pass) / (total + no_pass),
    }


def compare(groups, output):
    with (ROOT / "targets.csv").open(encoding="utf-8") as f:
        targets = list(csv.DictReader(f))
    rows = []
    for target in targets:
        dataset, prompt = target["dataset"], target["prompt"]
        if (dataset, prompt) not in groups:
            continue
        stats = metrics(groups[dataset, prompt])
        full = stats["n"] == int(target["tasks"])
        row = dict(dataset=dataset, prompt=prompt, complete=full, **stats)
        for level in ("test", "task"):
            value = stats[level + "_pct"]
            goal = float(target[level + "_pct"])
            row[level + "_target"] = goal
            row[level + "_delta_pp"] = value - goal if full and value is not None else None
        rows.append({k: round(v, 5) if isinstance(v, float) else v for k, v in row.items()})
    if not rows:
        raise ValueError("No matching observations")
    with output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def responses(run, partial):
    manifest = json.loads((run / "manifest.json").read_bytes())
    if (manifest["model"], manifest["revision"], manifest["study_revision"]) != (MODEL, MODEL_REV, REV):
        raise ValueError("Wrong model or data revision")
    expected = {filename(job): job for job in jobs(SIZES)}
    paths = sorted((run / "responses").glob("*.json"))
    if not paths or (not partial and len(paths) != len(expected)):
        raise ValueError(f"Found {len(paths)} of {len(expected)} responses. For a pilot use --partial.")
    items = []
    for path in paths:
        job = expected[path.name]
        record = json.loads(path.read_bytes())
        if key(record) != key(job) or record["input_sha256"] != job["input_sha256"]:
            raise ValueError(f"Stale or mismatched response {path}")
        items.append(record)
    return items


def score(run, partial):
    records = responses(run, partial)
    image = subprocess.check_output(["docker", "image", "inspect", "--format={{.Id}}", IMAGE],
                                    text=True).strip()
    version = digest(Path(__file__).read_bytes())
    reference = {(d, r["task_id"]): r["prompt2"] for d in SIZES for r in load(d)}
    groups = defaultdict(list)
    for i, record in enumerate(records, 1):
        dataset, task, prompt = key(record)
        path = run / "scores" / filename(record)
        provenance = {"image": image, "scorer": version,
                      "response_sha256": digest(record["response"].encode())}
        result = json.loads(path.read_bytes()) if path.exists() else {}
        if result.get("provenance") != provenance:
            tests, suite = split_tests(record["response"])
            result = docker_evaluate(image, reference[dataset, task], tests, suite)
            result.update(dataset=dataset, task_id=task, prompt=prompt, provenance=provenance)
            save(path, result)
        groups[dataset, prompt].append(result)
        print(i, "/", len(records), key(record), result["suite"], flush=True)
    compare(groups, run / ("partial.csv" if partial else "comparison.csv"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--partial", action="store_true", help="Allow incomplete runs, suppress partial deltas")
    args = parser.parse_args()
    score(args.run, args.partial)

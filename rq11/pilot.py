"""Static review of the three pilot tasks. Never run any supplied Python."""
import argparse
import ast
from collections import Counter
import csv
import json
from pathlib import Path

from . import generate, score, study


def check_value(dataset, a, b):
    """Independent calculations for HumanEval/0, MBPP 2 and APPS 4801 only."""
    if dataset == "humaneval":
        return any(abs(x - y) < b for i, x in enumerate(a) for y in a[i+1:])
    if dataset == "mbpp":
        return tuple(set(a) & set(b))
    if dataset == "apps":
        if not isinstance(a, int) or not 0 <= a <= len(b):
            raise ValueError("Invalid N")
        # The supplied implementation considers only the first N items.
        maxima = []
        for x in b[:a]:
            if not maxima or x > maxima[-1]:
                maxima.append(x)
        return len(maxima), maxima
    raise ValueError("Unexpected dataset")


def unwrap(node):
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id == "set" and len(node.args) == 1 and not node.keywords):
        return node.args[0], True
    return node, False


def inspect_assertion(text, dataset, entry):
    """Recognize only single equality assertions with literal arguments."""
    try:
        body = ast.parse(text).body
    except SyntaxError:
        return "syntax"
    if len(body) != 1 or not isinstance(body[0], ast.Assert):
        return "unsupported"
    test = body[0].test
    if not (isinstance(test, ast.Compare) and len(test.ops) == 1
            and isinstance(test.ops[0], ast.Eq)):
        return "unsupported"
    left, as_set = unwrap(test.left)
    right, expected_set = unwrap(test.comparators[0])
    if not isinstance(left, ast.Call) or not isinstance(left.func, ast.Name):
        return "unsupported"
    if left.func.id != entry:
        return "other_function"
    if len(left.args) != 2 or left.keywords:
        return "unsupported"
    try:
        args = [ast.literal_eval(arg) for arg in left.args]
        actual = check_value(dataset, *args)
        expected = ast.literal_eval(right)
        if as_set:
            actual = set(actual)
        if expected_set:
            expected = set(expected)
    except (TypeError, ValueError, ArithmeticError):
        return "unsupported"
    return "agree" if actual == expected else "disagree"


def leading_block(text):
    """Diagnostic only. Preserve even malformed final assert lines."""
    lines = []
    for line in text.lstrip().splitlines():
        if not line.startswith("assert "):
            break
        lines.append(line)
    return "\n".join(lines) if lines else text


def review(run, leading=False):
    manifest = json.loads((run / "manifest.json").read_bytes())
    if manifest["generator_sha256"] != study.digest(Path(generate.__file__).read_bytes()):
        raise ValueError("Generator has changed since this run")
    records = {generate.key(r): r for r in score.responses(run, partial=True)}
    planned = [generate.key(j) for j in study.jobs(study.SIZES, 1)]
    if set(planned) != set(records):
        raise ValueError("Expected the complete first-task pilot")
    tasks = {"humaneval": "HumanEval/0", "mbpp": "2", "apps": "4801"}
    entries = {d: study.load(d)[0]["entry_point"] for d in tasks}
    for dataset, task, prompt in planned:
        if task != tasks[dataset]:
            raise ValueError("Wrong pilot task")
        record = records[dataset, task, prompt]
        text = record["response"]
        tests, suite = score.split_tests(leading_block(text) if leading else text)
        counts = Counter(inspect_assertion(t, dataset, entries[dataset]) for t in tests)
        try:
            ast.parse(suite)
            parses = True
        except SyntaxError:
            parses = False
        yield dict(dataset=dataset, task_id=task, prompt=prompt,
                   seconds=record["seconds"], input_tokens=record["input_tokens"],
                   output_tokens=record["output_tokens"], at_cap=record["at_cap"],
                   peak_gib=round(record["peak_allocated_bytes"] / 2**30, 3),
                   suite_parses=parses, groups=len(tests), agree=counts["agree"],
                   disagree=counts["disagree"], other_function=counts["other_function"],
                   syntax=counts["syntax"], unsupported=counts["unsupported"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=Path("runs/pilot"))
    parser.add_argument("--leading", action="store_true", help="Diagnostic leading assertion rule")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output is None:
        args.output = Path("reports/pilot_leading.csv" if args.leading else "reports/pilot_static.csv")
    rows = list(review(args.run, args.leading))
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with args.output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print("Static review only:", args.output)
    for field in ("groups", "agree", "disagree", "syntax", "other_function", "unsupported"):
        print(field, sum(row[field] for row in rows))
    hours = sum(row["seconds"] * study.SIZES[row["dataset"]] for row in rows) / 3600
    print(f"Projected GPU hours at observed rates: {hours:.2f}")

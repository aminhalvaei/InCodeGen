"""Pin inputs and construct the five paper conditions without importing upstream code."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import urllib.request
import warnings

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
REV = "15d0fde535bb7ba85881cf7c5408e3dee385aac4"
RAW = f"https://raw.githubusercontent.com/huangd1999/EmpiricalStudyofTestGeneration/{REV}"
MODEL = "deepseek-ai/deepseek-coder-6.7b-instruct"
MODEL_REV = "e5d64addd26a6a1db0f9b863abf6ee3141936807"
SIZES = {"humaneval": 85, "mbpp": 213, "apps": 172}
PROMPTS = ("P_T", "P_T_CC", "P_T_IC", "P_CC", "P_IC")
SCRIPT = "open_test_case_generation.py"
HASHES = {
    SCRIPT: "6bc868a8dab91ce6d543b29d33acbb3392b6f4bf93bcd7e056ee35ae6a77377e",
    "prepare/humaneval_update.json": "f5cb42aa9f2e3f3e03b93df3f0f34f11f478ccfae8070bba90ee8f4c5edea3c0",
    "prepare/mbpp_update.json": "b154e988c5f3ef5072420ab083536fdb578a569008566a23fca51d32f0c09069",
    "prepare/apps_update.json": "3a4dea2f88409e29a59b03121004249cfbfd9e8c99d184ca47b7513607ca7864",
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(name, fetch=False, source=None):
    path = DATA / name
    if source:
        raw = (source / name).read_bytes()
    elif path.exists():
        raw = path.read_bytes()
    elif fetch:
        with urllib.request.urlopen(f"{RAW}/{name}", timeout=60) as response:
            raw = response.read()
    else:
        raise FileNotFoundError("Run python -m rq11.study to prepare the inputs first.")
    if digest(raw) != HASHES[name]:
        raise ValueError(f"SHA-256 mismatch for {name}. Check revision and line endings.")
    if source or not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    return raw


def instructions():
    # Read only string literals, never import or run the upstream script.
    tree = ast.parse(read(SCRIPT))
    texts = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant)
             and isinstance(n.value, str) and "assert function_name(input1)" in n.value]
    return {kind: next(s for s in texts if f"the {kind} function" in s)
            for kind in ("uncomplete", "completed")}


def load(dataset):
    rows = json.loads(read(f"prepare/{dataset}_update.json"))
    if len(rows) != SIZES[dataset] or len({r["task_id"] for r in rows}) != len(rows):
        raise ValueError(f"Unexpected task count or duplicate ID in {dataset}")
    for r in rows:
        if (r["dataset"] != dataset or r["prompt1"] != r["prompt"]
                or r["prompt2"] != r["prompt"] + r["canonical_solution"]
                or r["prompt3"] != r["prompt"] + r["incorrect_completion"]):
            raise ValueError(f"Unexpected fields in {dataset} {r['task_id']}")
    return rows


def parse(code):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", (SyntaxWarning, DeprecationWarning))
        return ast.parse(code)


def bodies(row):
    # The last function in the stub is the target. Preserve imports and helper code.
    stub = row["prompt1"]
    fn = parse(stub).body[-1]
    if (not isinstance(fn, ast.FunctionDef) or fn.name != row["entry_point"]
            or len(fn.body) != 1 or not ast.get_docstring(fn)):
        raise ValueError(f"Unexpected stub for {row['task_id']}")
    # HumanEval stores indented bodies. MBPP and APPS provide standalone functions.
    head = "".join(stub.splitlines(keepends=True)[:fn.body[0].lineno - 1])
    if row["dataset"] != "humaneval":
        head = ""
    return {"P_T": stub, "P_T_CC": row["prompt2"], "P_T_IC": row["prompt3"],
            "P_CC": head + row["canonical_solution"], "P_IC": head + row["incorrect_completion"]}


def jobs(datasets, limit=None):
    texts = instructions()
    for dataset in datasets:
        for row in load(dataset)[:limit]:
            for label, body in bodies(row).items():
                instruction = texts["uncomplete" if label == "P_T" else "completed"]
                text = f"{instruction}\n### Input:\n{body}\n### TestCase:\n"
                yield {"dataset": dataset, "task_id": row["task_id"], "prompt": label,
                       "input_sha256": digest(text.encode()), "text": text}


def audit():
    report = {}
    for dataset in SIZES:
        rows = load(dataset)
        flags = {"blank_incorrect": [], "identical_to_canonical": [], "syntax_error_prompt3": []}
        for row in rows:
            variants = bodies(row)
            parse(variants["P_T_CC"])
            parse(variants["P_CC"])
            if not row["incorrect_completion"].strip():
                flags["blank_incorrect"].append(row["task_id"])
            if row["prompt2"] == row["prompt3"]:
                flags["identical_to_canonical"].append(row["task_id"])
            try:
                parse(row["prompt3"])
            except SyntaxError:
                flags["syntax_error_prompt3"].append(row["task_id"])
        report[dataset] = {"tasks": len(rows), **flags}
    hashes = [job["input_sha256"] for job in jobs(SIZES)]
    return {"upstream": REV, "requests": len(hashes),
            "ordered_prompts_sha256": digest("\n".join(hashes).encode()), "datasets": report}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Local author checkout with original LF bytes")
    parser.add_argument("--audit", type=Path, help="Write an audit containing IDs and hashes only")
    args = parser.parse_args()
    for filename in HASHES:
        read(filename, fetch=True, source=args.source)
    result = audit()
    for name, stats in result["datasets"].items():
        print(name, {k: len(v) if isinstance(v, list) else v for k, v in stats.items()})
    print(result["requests"], "requests", result["ordered_prompts_sha256"])
    if args.audit:
        args.audit.parent.mkdir(parents=True, exist_ok=True)
        args.audit.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")

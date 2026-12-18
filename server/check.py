"""Verify the rented machine and gate each step on real experiment evidence."""
import argparse
import json
import os
from pathlib import Path

from rq11 import batch, generate, score, study

RUNS = Path("runs")
CAPACITY = RUNS / "capacity"
FULL = RUNS / "full"


def read(path):
    return json.loads(path.read_bytes())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def data():
    report = study.audit()
    require(report == read(Path("reports/audit.json")), "Study audit mismatch")
    print(f"Verified {report['requests']} prompts")


def gpu():
    import torch
    require(torch.cuda.is_available(), "CUDA unavailable. Check nvidia-smi and the installed driver.")
    props = torch.cuda.get_device_properties(0)
    free, total = torch.cuda.mem_get_info()
    print(props.name, f"{free/2**30:.1f} GiB free of {total/2**30:.1f}")
    require("4090" in props.name and total >= 22 * 2**30, "Check the rented GPU allocation")
    x = torch.ones((16, 16), device="cuda:0", dtype=torch.float16)
    require((x @ x)[0, 0].item() == 16, "FP16 check failed")


def tokens():
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(study.MODEL, revision=study.MODEL_REV,
                                        local_files_only=True, trust_remote_code=False)
    plan = generate.plan(tok, study.jobs(study.SIZES))
    require(plan == read(Path("reports/token_plan.json")), "Token plan mismatch")
    print("Verified input token counts")


def capacity():
    ref = read(Path("reports/t4-capacity.json"))
    records = score.responses(CAPACITY, partial=True)
    require(len(records) == 1, "Expected exactly one capacity record")
    row = records[0]
    require(all(row[k] == ref[k] for k in ("dataset", "task_id", "prompt", "input_sha256", "input_tokens"))
            and row["output_tokens"] == generate.MAX_NEW and row["at_cap"],
            "Longest request did not reach 1,024 tokens. Inspect capacity before continuing.")
    print("APPS 4727 P_T_CC passed with 1,903 input and 1,024 output tokens")


def approve(report, size, limit, environment, accepted=None):
    require(report["environment"] == environment and report["max_new_tokens"] == limit
            and report["sample_size"] == 16 and report["longest_input"] == 1903,
            "Unexpected benchmark configuration")
    trials = {trial["batch_size"]: trial for trial in report["trials"]}
    for n in {1, size}:
        trial = trials.get(n, {})
        expected = accepted if n == size and n != 1 and limit == 1024 and accepted else []
        require(trial.get("status") == "complete" and trial["changed_responses"] == expected
                and trial["changed_blocks"] == expected, f"Batch {n} failed or changed outputs at {limit} tokens")
    seconds = trials[size]["seconds"]
    print(f"Size {size}, {limit} tokens: {seconds}s for 16 requests")
    if limit == generate.MAX_NEW:
        print(f"Rough projection: {seconds * 2350 / 16 / 3600:.1f} GPU hours excluding setup")


def gate(size, step):
    capacity()
    config = read(CAPACITY / "manifest.json")
    environment = {k: v for k, v in config.items() if k not in ("batch_size", "datasets", "max_new_tokens")}
    require(config["batch_size"] == 1 and config["max_new_tokens"] == generate.MAX_NEW
            and config["datasets"] == list(study.SIZES), "Invalid capacity manifest")
    approve(read(RUNS / "screen/benchmark.json"), size, 128, environment)
    accepted = []
    if step == "full" and size == 4 and os.getenv("RQ11_ACCEPT_MBPP2_DRIFT") == "1":
        accepted = [["mbpp", "2", "P_T_IC"]]
    if step == "full" and size == 2 and os.getenv("RQ11_COMPARE_BATCHES") == "1":
        accepted = [["humaneval", "HumanEval/0", "P_T_IC"], ["apps", "4801", "P_CC"]]
    if step != "screen":
        approve(read(RUNS / f"length-{size}/benchmark.json"), size, generate.MAX_NEW, environment, accepted)
    if step == "full":
        # Reuse the generator's own environment check before it writes any responses.
        batch.manifest(FULL, dict(config, batch_size=size))
        if accepted:
            print(f"Batch {size} selected for comparison with known output drift:", accepted)
            generate.save(FULL / "batch-decision.json", dict(
                benchmark=f"length-{size}", changed_responses=accepted, changed_blocks=accepted,
                rationale="Compare batch sizes 4, 2 and 1 independently, including output changes."))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["data", "gpu", "tokens", "capacity", "screen", "length", "full", "verify"])
    parser.add_argument("size", type=int, nargs="?", choices=[1, 2, 4], default=1)
    args = parser.parse_args()
    if args.step in ("screen", "length", "full"):
        gate(args.size, args.step)
    elif args.step == "verify":
        records = score.responses(FULL, partial=False)
        require(all(isinstance(r["response"], str) and 0 < r["output_tokens"] <= generate.MAX_NEW
                    for r in records), "Invalid response")
        print(f"Verified {len(records)} response files and prompt hashes")
    else:
        {"gpu": gpu, "tokens": tokens, "data": data, "capacity": capacity}[args.step]()


if __name__ == "__main__":
    main()

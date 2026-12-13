"""Generate raw responses only. This module never executes model outputs."""
import argparse
from collections import Counter
import json
from pathlib import Path
import platform
import time

from .study import digest, jobs, MODEL, MODEL_REV, REV, SIZES

MAX_NEW = 1024


def key(job):
    return job["dataset"], job["task_id"], job["prompt"]


def filename(job):
    return digest(json.dumps(key(job)).encode()) + ".json"


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def pending(folder, requests):
    for job in requests:
        path = folder / filename(job)
        if path.exists():
            old = json.loads(path.read_bytes())
            if (key(old) != key(job) or old["input_sha256"] != job["input_sha256"]
                    or not isinstance(old["response"], str)):
                raise ValueError(f"Incompatible checkpoint {path}")
        else:
            yield job


def plan(tokenizer, requests):
    counts = Counter()
    longest = {}
    for job in requests:
        n = len(tokenizer(job["text"], truncation=False)["input_ids"])
        dataset = job["dataset"]
        counts[dataset, "requests"] += 1
        counts[dataset, "tokens"] += n
        counts[dataset, "over_1024"] += int(n > 1024)
        longest[dataset] = max(longest.get(dataset, 0), n)
    return {d: {"requests": counts[d, "requests"], "input_tokens": counts[d, "tokens"],
                "longest": longest[d], "over_1024": counts[d, "over_1024"]} for d in longest}


def run(args):
    from transformers import AutoTokenizer
    requests = list(jobs(args.dataset or SIZES, args.limit))
    raw = args.run / "responses"
    if not args.plan:
        requests = list(pending(raw, requests))
        if not requests:
            print("All requested outputs already exist.")
            return
        requests = requests[:args.budget]
    tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=MODEL_REV, trust_remote_code=False)
    if args.plan:
        print(json.dumps(plan(tokenizer, requests), indent=2))
        return

    import torch
    import transformers
    from transformers import AutoModelForCausalLM
    if not torch.cuda.is_available():
        raise RuntimeError("Enable a CUDA GPU, or use --plan for a CPU token count.")
    config = {"study_revision": REV, "model": MODEL, "revision": MODEL_REV, "dtype": "float16",
              "do_sample": False, "num_beams": 1, "max_new_tokens": MAX_NEW,
              "batch_size": 1, "chat_template": False, "truncation": False,
              "torch": str(torch.__version__), "transformers": transformers.__version__,
              "python": platform.python_version(), "cuda": torch.version.cuda,
              "gpu": torch.cuda.get_device_name(0),
              "generator_sha256": digest(Path(__file__).read_bytes())}
    manifest = args.run / "manifest.json"
    if manifest.exists():
        if json.loads(manifest.read_bytes()) != config:
            raise ValueError("Environment or generator changed. Choose a new --run directory.")
    elif any(raw.glob("*.json")):
        raise ValueError("Restore the run manifest before resuming.")
    save(manifest, config)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL, revision=MODEL_REV, use_safetensors=True, trust_remote_code=False,
        torch_dtype=torch.float16, device_map={"": 0}
    ).eval()
    with torch.inference_mode():
        for i, job in enumerate(requests, 1):
            inputs = tokenizer(job["text"], return_tensors="pt", truncation=False).to("cuda:0")
            n = inputs.input_ids.shape[1]
            if n + MAX_NEW > model.config.max_position_embeddings:
                raise ValueError(f"Context overflow for {key(job)}")
            torch.cuda.reset_peak_memory_stats()
            start = time.perf_counter()
            # Greedy decoding disables temperature, top-p and top-k sampling.
            tokens = model.generate(**inputs, do_sample=False, num_beams=1,
                                    max_new_tokens=MAX_NEW, pad_token_id=tokenizer.eos_token_id)
            output = tokens[0, n:].tolist()
            result = {k: v for k, v in job.items() if k != "text"}
            result.update(response=tokenizer.decode(output, skip_special_tokens=True),
                          input_tokens=n, output_tokens=len(output), at_cap=len(output) == MAX_NEW,
                          seconds=round(time.perf_counter() - start, 3),
                          peak_allocated_bytes=torch.cuda.max_memory_allocated())
            save(raw / filename(job), result)
            print(i, "/", len(requests), key(job), result["seconds"], "s", flush=True)


def positive(value):
    if int(value) < 1:
        raise argparse.ArgumentTypeError("Use a positive integer.")
    return int(value)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=SIZES, action="append")
    parser.add_argument("--limit", type=positive, help="First N tasks per dataset, all five conditions")
    parser.add_argument("--budget", type=positive, help="Stop after N new responses this session")
    parser.add_argument("--run", type=Path, default=Path("runs/pilot"))
    parser.add_argument("--plan", action="store_true", help="Count input tokens without model weights")
    args = parser.parse_args()
    if not args.plan and not args.limit and args.run == Path("runs/pilot"):
        parser.error("Choose --limit for a pilot or set --run runs/full for all tasks.")
    run(args)

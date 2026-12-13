"""Benchmark and generate in fixed, length-sorted batches on a single GPU."""
import argparse
import gc
import json
from pathlib import Path
import platform
import time

from . import generate, score, study


def encode_jobs(tokenizer, datasets):
    result = []
    for job in study.jobs(datasets):
        ids = tokenizer(job["text"], truncation=False)["input_ids"]
        result.append(({k: v for k, v in job.items() if k != "text"}, ids))
    return result


def sample(items):
    # The pilot plus a context-length stress test. Avoid duplicating the longest.
    longest = max(items, key=lambda x: len(x[1]))
    keys = {generate.key(job) for job in study.jobs(study.SIZES, 1)}
    keys.add(generate.key(longest[0]))
    return [pair for pair in items if generate.key(pair[0]) in keys]


def batches(items, size):
    ordered = sorted(items, key=lambda pair: len(pair[1]), reverse=True)
    for start in range(0, len(ordered), size):
        yield ordered[start:start + size]


def trim(tokens, eos):
    return tokens[:tokens.index(eos) + 1] if eos in tokens else tokens


def decode(model, tokenizer, batch, limit, device="cuda:0"):
    import torch

    if tokenizer.padding_side != "left":
        raise ValueError("Decoder-only generation requires left padding")
    inputs = tokenizer.pad({"input_ids": [ids for _, ids in batch]},
                           padding=True, return_attention_mask=True, return_tensors="pt").to(device)
    width = inputs["input_ids"].shape[1]
    if width + limit > model.config.max_position_embeddings:
        raise ValueError("Context limit exceeded")
    eos = tokenizer.eos_token_id
    with torch.inference_mode():
        generated = model.generate(**inputs, do_sample=False, num_beams=1, max_new_tokens=limit,
                                   pad_token_id=eos, eos_token_id=eos)
    # Strip the entire padded prefix and remove padding after each row's own EOS.
    return [trim(row, eos) for row in generated[:, width:].tolist()]


def infer(model, tokenizer, batch, limit):
    import torch

    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()
    start = time.perf_counter()
    outputs = decode(model, tokenizer, batch, limit)
    seconds = time.perf_counter() - start
    peak = torch.cuda.max_memory_allocated()
    results = []
    for (job, ids), tokens in zip(batch, outputs, strict=True):
        results.append(dict(job, response=tokenizer.decode(tokens, skip_special_tokens=True),
                            input_tokens=len(ids), output_tokens=len(tokens),
                            at_cap=len(tokens) == limit, seconds=seconds / len(batch),
                            batch_seconds=seconds, batch_count=len(batch),
                            peak_allocated_bytes=peak))
    return results


def benchmark(folder, model, tokenizer, items, sizes, limit, config):
    import torch

    subset = sample(items)
    baseline = {}
    report = dict(environment=config, max_new_tokens=limit, sample_size=len(subset),
                  longest_input=max(len(ids) for _, ids in subset), trials=[])
    # Warm up on the shortest prompt without saving a generation.
    infer(model, tokenizer, [min(subset, key=lambda p: len(p[1]))], 8)
    for size in dict.fromkeys([1, *sizes]):
        trial = {"batch_size": size}
        try:
            records = []
            for group in batches(subset, size):
                records.extend(infer(model, tokenizer, group, limit))
                print(f"Batch {size} | {len(records)}/{len(subset)}", flush=True)
            responses = {generate.key(r): r["response"] for r in records}
            if size == 1:
                baseline = responses
            seconds = sum(r["seconds"] for r in records)
            tokens = sum(r["output_tokens"] for r in records)
            trial.update(status="complete", seconds=round(seconds, 3), output_tokens=tokens,
                         tokens_per_second=round(tokens / seconds, 2),
                         peak_gib=round(max(r["peak_allocated_bytes"] for r in records)/2**30, 3),
                         changed_responses=[k for k, v in responses.items() if baseline[k] != v],
                         changed_blocks=[k for k, v in responses.items()
                                         if score.extract(baseline[k]) != score.extract(v)])
        except torch.cuda.OutOfMemoryError:
            trial.update(status="out_of_memory")
        report["trials"].append(trial)
        generate.save(folder / "benchmark.json", report)
        print(json.dumps(trial), flush=True)
        if trial["status"] != "complete":
            gc.collect()
            torch.cuda.empty_cache()
            break


def remaining(folder, items, size, budget):
    for group in batches(items, size):
        if any(generate.pending(folder / "responses", [job for job, _ in group])):
            # Recreate the same padding and batch membership after interruption.
            yield group
            if budget is not None:
                budget -= 1
                if not budget:
                    break


def manifest(folder, config):
    path = folder / "manifest.json"
    if path.exists():
        if json.loads(path.read_bytes()) != config:
            raise ValueError("Environment or batch plan changed. Use a new run directory.")
    elif folder.exists() and any(folder.iterdir()):
        raise ValueError("Select an empty folder or restore the original manifest.")
    else:
        generate.save(path, config)


def run(args):
    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if not torch.cuda.is_available():
        raise RuntimeError("Enable a CUDA GPU first.")
    kwargs = dict(revision=study.MODEL_REV, trust_remote_code=False)
    tokenizer = AutoTokenizer.from_pretrained(study.MODEL, **kwargs)
    tokenizer.padding_side = "left"
    tokenizer.pad_token = tokenizer.eos_token
    datasets = list(study.SIZES)
    items = encode_jobs(tokenizer, datasets)
    config = dict(model=study.MODEL, revision=study.MODEL_REV, study_revision=study.REV,
                  gpu=torch.cuda.get_device_name(0), cuda=torch.version.cuda,
                  torch=str(torch.__version__), transformers=transformers.__version__,
                  python=platform.python_version(), dtype="float16", do_sample=False,
                  num_beams=1, chat_template=False, truncation=False, padding_side="left",
                  generator_sha256=study.digest(Path(__file__).read_bytes()),
                  prompts_sha256=study.digest("\n".join(j["input_sha256"] for j, _ in items).encode()))
    if args.command == "generate":
        config.update(datasets=datasets, batch_size=args.batch_size, max_new_tokens=generate.MAX_NEW)
        manifest(args.run, config)
        groups = list(remaining(args.run, items, args.batch_size, args.batches))
        if not groups:
            print("All requested generations already exist.")
            return
    elif (args.run / "manifest.json").exists() or (args.run / "responses").exists():
        raise ValueError("Keep the benchmark separate from generation runs.")
    model = AutoModelForCausalLM.from_pretrained(
        study.MODEL, **kwargs, torch_dtype=torch.float16, device_map={"": 0},
        use_safetensors=True).eval()
    if args.command == "benchmark":
        benchmark(args.run, model, tokenizer, items, args.sizes, args.tokens, config)
        return
    start = time.perf_counter()
    for i, group in enumerate(groups, 1):
        for record in infer(model, tokenizer, group, generate.MAX_NEW):
            path = args.run / "responses" / generate.filename(record)
            if not path.exists():
                generate.save(path, record)
        eta = (time.perf_counter() - start) * (len(groups) - i) / i
        print(f"Batch {i}/{len(groups)} | session ETA {eta/60:.1f} min", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="command", required=True)
    bench = modes.add_parser("benchmark", help="Compare the same prompts with batch size one")
    bench.add_argument("--run", type=Path, default=Path("runs/benchmark"))
    bench.add_argument("--sizes", nargs="+", type=generate.positive, default=[2, 4])
    bench.add_argument("--tokens", type=generate.positive, default=128)
    full = modes.add_parser("generate", help="Generate full-length responses with checkpointing")
    full.add_argument("--run", type=Path, required=True)
    full.add_argument("--batch-size", type=generate.positive, required=True)
    full.add_argument("--batches", type=generate.positive, help="Maximum new batches this session")
    run(parser.parse_args())

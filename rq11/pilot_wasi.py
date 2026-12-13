"""Execute the 15-response pilot in isolated CPython WebAssembly instances."""
import argparse
import csv
from pathlib import Path
from threading import Timer

from . import generate, pilot, score, study

WASM_SHA = "e5dc5a398b07b54ea8fdb503bf68fb583d533f10ec3f930963e02b9505f7a763"
# These three tasks need no third-party libraries. NumPy is absent in WASI.
PRELUDE = """import math, re, sys, copy, datetime, itertools, collections, heapq, statistics
import functools, hashlib, string
from typing import *
from collections import *
"""


class Runner:
    """One engine, one fresh guest per invocation. Use sequentially."""
    def __init__(self, path):
        import wasmtime as w
        raw = path.read_bytes()
        if study.digest(raw) != WASM_SHA:
            raise ValueError("Unexpected Python WASM checksum")
        config = w.Config()
        config.epoch_interruption = True
        self.engine = w.Engine(config)
        self.module = w.Module(self.engine, raw)
        self.linker = w.Linker(self.engine)
        self.linker.define_wasi()

    def outcome(self, program):
        import wasmtime as w
        # Default WASI has no preopened files, inherited env, streams or sockets.
        cfg = w.WasiConfig()
        cfg.argv = ["python", "-I", "-B", "-c", program]
        with w.Store(self.engine) as store:
            store.set_wasi(cfg)
            store.set_limits(memory_size=256 * 1024**2)
            store.set_epoch_deadline(1)
            start = self.linker.instantiate(store, self.module).exports(store)["_start"]
            timer = Timer(5, self.engine.increment_epoch)
            timer.start()
            try:
                start(store)
            except w.ExitTrap as exc:
                return "fail" if exc.code else "pass"
            except w.Trap as exc:
                if exc.trap_code == w.TrapCode.INTERRUPT:
                    return "timeout"
                raise
            finally:
                timer.cancel()
                timer.join()
        return "pass"


def evaluate(run, wasm, output):
    # Check all prompt hashes, the original generator and pilot identities first.
    audits = {mode: list(pilot.review(run, leading=mode)) for mode in (False, True)}
    records = {generate.key(r): r for r in score.responses(run, partial=True)}
    runner = Runner(wasm)
    if runner.outcome("assert False") != "fail" or runner.outcome("assert True") != "pass":
        raise RuntimeError("WASI assertion smoke test failed")
    setups = {}
    for d in study.SIZES:
        # Match the explicit module-level boundary in evaluator/worker.py.
        setup = PRELUDE + study.load(d)[0]["prompt2"] + "\npass\n"
        if runner.outcome(setup) != "pass":
            raise RuntimeError(f"Canonical setup failed for {d}")
        setups[d] = setup

    rows = []
    for leading, audit in audits.items():
        mode = "leading" if leading else "primary"
        outcomes = []
        for static in audit:
            dataset, task, prompt = generate.key(static)
            record = records[dataset, task, prompt]
            text = record["response"]
            tests, suite = score.split_tests(pilot.leading_block(text) if leading else text)
            setup = setups[dataset]
            results = [runner.outcome(setup + test) for test in tests]
            suite_result = runner.outcome(setup + suite) if tests else "empty"
            result = dict(tests=results, suite=suite_result)
            generate.save(run / "wasi" / mode / generate.filename(record),
                          dict(**result, wasm_sha256=WASM_SHA, response_sha256=study.digest(text.encode())))
            outcomes.append(result)
            rows.append(dict(rule=mode, dataset=dataset, task_id=task, prompt=prompt,
                             passed=results.count("pass"), total=len(tests), suite=suite_result,
                             timeouts=results.count("timeout") + int(suite_result == "timeout"),
                             static_agree=static["agree"]))
        print(mode, score.metrics(outcomes), flush=True)
    output.parent.mkdir(exist_ok=True, parents=True)
    with output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=Path("runs/pilot"))
    parser.add_argument("--wasm", type=Path, default=Path("tmp/python.wasm"))
    parser.add_argument("--output", type=Path, default=Path("reports/pilot_execution.csv"))
    args = parser.parse_args()
    evaluate(args.run, args.wasm, args.output)

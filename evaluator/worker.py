"""Container entry point. Do not execute it on the networked notebook or host."""
import json
import subprocess
import sys
from pathlib import Path

# Python import environment used by the referenced CodeGeeX benchmark.
PRELUDE = """
import math, re, sys, copy, datetime, itertools, collections, heapq, statistics
import functools, hashlib, numpy, string
import numpy as np
from typing import *
from collections import *
"""


def outcome(program):
    try:
        result = subprocess.run([sys.executable, "-I", "-B", "-c", program],
                                timeout=5, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return "timeout"
    return "pass" if result.returncode == 0 else "fail"


if __name__ == "__main__":
    if not Path("/.dockerenv").exists():
        raise SystemExit("Use the Docker evaluator via python -m rq11.score.")
    job = json.load(sys.stdin)
    # End the reference's indentation scope. Otherwise a malformed indented
    # assertion can silently become unreachable code after the last return.
    setup = PRELUDE + job["reference"] + "\npass\n"
    if outcome(setup) != "pass":
        raise RuntimeError("Canonical solution or import setup failed")
    results = [outcome(setup + test) for test in job["tests"]]
    suite = outcome(setup + job["suite"]) if results else "empty"
    print(json.dumps({"tests": results, "suite": suite}))

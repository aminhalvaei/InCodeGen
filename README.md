# Reproducing DeepSeek test generation accuracy

**ICSE 2026 · Table 4 · RQ1.1**

Huang, Zhang, Harman, Du and Cui, [Measuring the Influence of Incorrect Code on Test Generation](https://doi.org/10.1145/3744916.3764532), pp. 156–168.

**Current status** — [Pilot scored](reports/pilot.md). The [longest prompt](reports/t4-capacity.json) exhausted Colab T4 memory during generation at batch size one. The next step is a [capacity and batching check on a larger GPU](ROADMAP.md#batch-benchmark). Full inference is pending. The numbers below are published targets. See the [audit](docs/AUDIT.md) and [progress log](PROGRESS.md).

## Target row

The model is [DeepSeek-Coder-6.7B-Instruct](https://huggingface.co/deepseek-ai/deepseek-coder-6.7b-instruct). Each entry gives test-level accuracy followed by task-level accuracy, both in percent. The machine-readable reference is [targets.csv](targets.csv).

| Dataset | Tasks | P_T | P_T_CC | P_T_IC | P_CC | P_IC |
|---|---:|---:|---:|---:|---:|---:|
| HumanEval | 85 | 79.8 / 48.2 | 71.8 / 38.8 | 54.9 / 20.0 | 59.6 / 14.1 | 58.0 / 23.5 |
| MBPP | 213 | 74.2 / 58.2 | 62.3 / 11.3 | 47.9 / 16.9 | 56.8 / 7.0 | 46.5 / 21.6 |
| APPS | 172 | 72.3 / 32.0 | 53.2 / 9.9 | 29.1 / 6.4 | 41.2 / 4.1 | 30.3 / 6.4 |

T means task description, CC correct code, and IC the supplied incorrect attempt. Each task appears under all five conditions. **All generated tests are checked against the canonical solution**, even when the prompt contains incorrect code.

## RTX 4090 rental

Use the [Ubuntu 24.04 server guide](server/README.md) to build the private upload, optionally stage dependencies and model files, benchmark, resume generation and verify backups.

## Start here

From the repository root with Python 3.11 or 3.12, run the CPU checks. No extra packages or paid API are required. The first command downloads four files from the [authors' pinned revision](https://github.com/huangd1999/EmpiricalStudyofTestGeneration/tree/15d0fde535bb7ba85881cf7c5408e3dee385aac4) and verifies their SHA-256 hashes. Subsequent runs use the local cache.

```sh
python -m rq11.study
python -m unittest discover -s tests -v
git archive --format=zip --output=rq11-project.zip HEAD
```

On this Windows machine, run `.\check.cmd` in PowerShell for the first two commands. It can use the bundled Codex Python if no system interpreter is on PATH. The [notebook](notebooks/pilot.ipynb) and ZIP can also be used directly on a hosted GPU. The Docker check is opt-in. The [CI workflow](.github/workflows/checks.yml) enables it on synthetic examples.

1. Open `notebooks/pilot.ipynb` in a private Colab or Kaggle session. Upload `rq11-project.zip` as described in the notebook.
2. Run the default **15-response pilot**. Save the archive, including its manifest, before your session ends.
3. Use the [separate evaluation steps](ROADMAP.md#3-evaluate-the-pilot) before scaling up. Keep raw completions and third-party data out of Git.

## Evidence and scope

- [Data audit](reports/audit.json) records input anomalies, IDs and the fingerprint of all 2,350 constructed prompts.
- [Token plan](reports/token_plan.json) contains measured input sizes, with a total of 827,485 tokens.
- [Study design](docs/AUDIT.md) explains why exact numerical agreement cannot be assumed. The released scripts are incomplete and the original DeepSeek result files were absent from the checked history.
- The deliverable is 15 paired comparisons, 30 signed differences in percentage points, and an explanation of mismatches. Other models, coverage, bug detection and training are outside this experiment.

# First Colab pilot · DeepSeek-Coder-6.7B-Instruct

**Decision** — Benchmark batching on the intended GPU before launching 2,350 requests. The three selected tasks validate the pipeline. Their accuracy cannot predict full Table 4 results.

## Execution results

| Primary rule | Passing assertion groups | Passing suites |
|---|---:|---:|
| HumanEval/0 | 24/31 (77.42%) | 0/5 |
| MBPP 2 | 22/30 (73.33%) | 1/5 |
| APPS 4801 | 47/79 (59.49%) | 0/5 |
| Pooled pilot | **93/140 (66.43%)** | **1/15 (6.67%)** |

These counts pool five prompt conditions per task. The only passing primary suite was MBPP P_T, which reproduced three examples already in the prompt. APPS P_T yielded no assertions and counted as a failed suite. There were no timeouts. All 15 individual pass counts agree with the static review.

The [per-response results](pilot_execution.csv) keep the exploratory leading-assertion rule separate. It yielded 92/128 groups (71.88%) and 2/15 suites (13.33%). Its additional passing suite was APPS P_T, also copied from the prompt. The higher percentage comes with a smaller denominator and fewer passing groups.

**Scoring correction.** The first execution returned 96 apparent passes. Three indented APPS P_T_CC assertions became part of the preceding function body after its return statement. No assertion executed in those cases. A module-level `pass` between the canonical implementation and each test now ends that indentation scope in both evaluators. The entire pilot was rerun after the fix. For the Docker evaluator, rebuild the image before scoring.

**Environment.** Docker Desktop's Linux engine failed to start on the local Windows host. We used CPython 3.12.0 under Wasmtime 51.0.0, with a fresh guest per assertion group and per nonempty suite. Each guest has a 256 MiB memory limit and a five-second interruption timer. The guest receives no host directories, environment, streams or sockets. The three reference solutions use standard Python only, so the import prelude omits NumPy. Docker parity remains unverified. Use the Docker evaluator for the wider dataset.

## Run and budget

The archive contained all five conditions for HumanEval/0, MBPP 2 and APPS 4801. Filenames, task IDs, prompt hashes, study revision, model revision and generator hash matched. This was the first task in each file, selected for a mechanical check. The three tasks cannot establish dataset accuracy.

| Dataset | Seconds for 5 responses | Mean seconds | Full grid requests | Projected GPU hours |
|---|---:|---:|---:|---:|
| HumanEval | 443.390 | 88.68 | 425 | 10.47 |
| MBPP | 472.558 | 94.51 | 1,065 | 27.96 |
| APPS | 450.232 | 90.05 | 860 | 21.51 |
| Total | 1,366.180 | 91.08 | 2,350 | 59.94 |

Generation averaged 11.24 output tokens per second. The pilot used 5,020 input tokens and generated 15,360 tokens. All 15 responses reached 1,024 output tokens. Several continued with explanations or unrelated problems after a complete test block. Reaching the cap alone does not establish that the extracted tests were incomplete.

The projection multiplies each dataset's mean seconds per response by its request count. It excludes model download, loading, interruptions and CPU scoring. Shorter generations would reduce it. The longest pilot input was 911 tokens, compared with 1,903 in the full grid. The 13.55 GiB peak measures allocated PyTorch memory, excluding other GPU reservations.

## Static review

The review uses the existing assertion grouping logic and independent calculations for the three tasks. It reads literal arguments and expected values from Python syntax trees. It never executes model output. Each repeated assertion counts separately. Matching values can include copied examples and inputs outside the problem specification. The official execution-based metrics are still pending.

| Extraction | Groups | Values agree | Values disagree | Other function | Syntax error | Suites that fail to parse |
|---|---:|---:|---:|---:|---:|---:|
| [Primary](pilot_static.csv) | 140 | 93 | 28 | 9 | 10 | 5 |
| [Leading assertions](pilot_leading.csv) | 128 | 92 | 27 | 6 | 3 | 3 |

The primary rule prefers the first Python fence. The exploratory rule takes consecutive single-line assertions at the beginning of a response when present, preserving incomplete lines. It falls back to the primary rule otherwise. The diagnostic changes the denominator and was designed after observing this pilot. Keep the two analyses separate.

- **HumanEval/0** — One test expects no close pair at a threshold of 0.6, even though 2.8 and 3.0 differ by about 0.2. This is a genuine expected-value error.
- **MBPP 2** — P_T reproduces all three examples. P_T_IC selects two template assertions from a later question. P_IC calls a palindrome function. The supplied incorrect fragment requests console input without defining the target function.
- **APPS 4801** — P_T starts with three example assertions. The first Python fence contains a replacement solution, so the primary rule finds zero assertions there. The alternate rule recovers all three. Other responses include unrelated text or an incomplete final assertion.

## Reproducibility

The manifest records Tesla T4, FP16, greedy decoding, batch size one, no input truncation or chat template, Python 3.13.18, PyTorch 2.14.1+cu130, CUDA 13.0 and Transformers 4.52.4. The source and model pins are in [study.py](../rq11/study.py).

Archive SHA-256 is `648d6b4e6e604657caf729d1f9c945c88e33715c33c263d088ea032ca441ea11`. The unmodified manifest and response files stay in the ignored local directory `runs/pilot/`. From a checkout with those inputs, run the following.

```sh
python -m rq11.study
python -m rq11.pilot
python -m rq11.pilot --leading
```

To repeat execution, install the optional Wasmtime library in your project environment and download the [CPython WASI build](https://github.com/vmware-labs/webassembly-language-runtimes/releases/tag/python%2F3.12.0%2B20231211-040d5a6). The pilot runner verifies the binary's pinned SHA-256 before use. From the project root on Windows run the following.

```powershell
python -m pip install wasmtime==51.0.0
New-Item -ItemType Directory -Force tmp | Out-Null
curl.exe -fsSL "https://github.com/vmware-labs/webassembly-language-runtimes/releases/download/python/3.12.0%2B20231211-040d5a6/python-3.12.0.wasm" -o tmp/python.wasm
python -m rq11.pilot_wasi
```

The [GPU benchmark](../notebooks/benchmark.ipynb) is the next experiment.

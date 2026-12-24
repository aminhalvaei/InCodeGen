# Supervisor progress log

## 2026-12-21 · RQ1.1 analysis complete

Completed three RTX 4090 baseline runs and the batch-4 prompt study. Evaluated 16 scoring configurations and compared 128 prompt and scoring combinations at batch 4. The [final report](reports/final-report.md) documents the remaining APPS and code-only discrepancies.

## 2026-12-13 · Project initialization

**Question.** How closely does DeepSeek-Coder-6.7B-Instruct reproduce the 30 accuracy percentages reported in ICSE 2026 Table 4?

**Completed.** Matched the PDF's repository link to the public release. Checked all 15 target pairs against the PDF. Downloaded and verified the three prepared files and generator, reconstructed 2,350 inputs and counted tokens using the pinned tokenizer. Built a resumable inference notebook and evaluator. See [audit](docs/AUDIT.md), [task flags](reports/audit.json), [token counts](reports/token_plan.json) and [tests](tests/test_study.py).

**Findings.** The source includes the expected 85, 213 and 172 unique tasks within datasets. There are 43 blank incorrect attempts, five identical to canonical code and 84 prompts longer than the release's input limit. Preserve these rows, document differences and request historical outputs.

**Validation.** Local CPU checks passed. Docker integration awaits CI or a Docker host. No GPU inference or generated test evaluation has been performed. No measured DeepSeek accuracy is claimed.

**Next evidence.** Record the GitHub checks, any author clarification, 15 pilot responses, extraction review and a measured estimate of full-run cost.

## 2026-12-13 · Colab pilot

Completed 15 generations on a Tesla T4 with the generator in commit `1f54a94`. All expected input hashes matched. Generation took 22 minutes 46 seconds and peaked at 13.55 GiB of allocated GPU memory. All 15 responses reached the 1,024-token cap. The full grid would take about 60 GPU hours at these observed rates.

The [pilot review](reports/pilot.md) compares two extraction rules on identical responses. Isolated evaluation of the original suites is the next step. Keep the primary rule unchanged for comparability and report the leading-assertion variant separately. No full-grid accuracy result is available yet.

## 2026-12-13 · Pilot execution and preparation for batching

Ran both extraction rules on the saved outputs in isolated CPython WebAssembly guests. The first run exposed three false passes caused by indentation after a return. Fixed the boundary in the Docker and WebAssembly evaluators and repeated the evaluation. The primary rule passed 93/140 assertion groups and 1/15 suites, with zero timeouts. See the [analysis](reports/pilot.md) and [per-response CSV](reports/pilot_execution.csv).

Prepared a separate batched generator and a benchmark comparing greedy decoding against batch size one. The original pilot generator remains unchanged. A tiny CPU model gave identical token sequences across single and batched inference. Eighteen tests passed and the Docker integration check was skipped. Next, measure output agreement, peak memory and throughput on a GPU. The local Docker engine failed to start, so the Docker integration check remains open.

## 2026-12-15 · Colab T4 throughput and memory

Verified the [Colab report](reports/benchmark-128-t4.json) against the generator hash, study and model revisions, and the ordered fingerprint of 2,350 prompts. With FP16 greedy decoding at batch size one, all 16 requests reached 128 new tokens. The run generated 2,048 tokens in 131.067 seconds (15.63 tokens/s) with 13.669 GiB peak allocation. The longest input contained 1,903 tokens.

Batch size two exhausted GPU memory. The report does not identify which pair failed. No speedup or cross-batch agreement could be measured. The baseline's empty change lists compare the baseline with itself. Keep the 1,024-token generation cap for the reproduction. Use the longer pilot's roughly 60 GPU hours as a planning estimate until more full-length timings are available.

### Longest input at the paper's output limit

The [capacity check](reports/t4-capacity.json) matched the APPS 4727 P_T_CC prompt hash, model and study revisions, and the previous Colab environment. On a Tesla T4 with 14.56 GiB, the FP16 model loaded but ran out of memory during generation with a single 1,903-token prompt and a 1,024-token output limit. PyTorch reported 13.96 GiB peak allocation and 14.42 GiB peak reservation. The failure point in generated tokens is unknown. This is a hardware feasibility test and contributes no observation to accuracy.

Next, repeat this request with more GPU memory and benchmark batching on that device. Keep the original precision, prompts and output limit. The earlier 60-hour estimate concerns throughput only and assumes that every request can finish.

## Template for the next update

- Date, milestone, code commit and run identifier
- Scope and number of complete requests by dataset
- Environment, elapsed time, cost and archive checksum
- Measured results, anomalies and links to aggregate reports
- Protocol changes and why they were necessary
- Next action and any question for the supervisor

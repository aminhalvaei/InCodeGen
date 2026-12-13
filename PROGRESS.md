# Supervisor progress log

## 2026-12-13 · Project initialization

**Question.** How closely does DeepSeek-Coder-6.7B-Instruct reproduce the 30 accuracy percentages reported in ICSE 2026 Table 4?

**Completed.** Matched the PDF's repository link to the public release. Checked all 15 target pairs against the PDF. Downloaded and verified the three prepared files and generator, reconstructed 2,350 inputs and counted tokens using the pinned tokenizer. Built a resumable inference notebook and evaluator. See [audit](docs/AUDIT.md), [task flags](reports/audit.json), [token counts](reports/token_plan.json) and [tests](tests/test_study.py).

**Findings.** The source includes the expected 85, 213 and 172 unique tasks within datasets. There are 43 blank incorrect attempts, five identical to canonical code and 84 prompts longer than the release's input limit. Preserve these rows, document differences and request historical outputs.

**Validation.** Local CPU checks passed. Docker integration awaits CI or a Docker host. No GPU inference or generated test evaluation has been performed. No measured DeepSeek accuracy is claimed.

**Next evidence.** Record the GitHub checks, any author clarification, 15 pilot responses, extraction review and a measured estimate of full-run cost.

## Template for the next update

- Date, milestone, code commit and run identifier
- Scope and number of complete requests by dataset
- Environment, elapsed time, cost and archive checksum
- Measured results, anomalies and links to aggregate reports
- Protocol changes and why they were necessary
- Next action and any question for the supervisor

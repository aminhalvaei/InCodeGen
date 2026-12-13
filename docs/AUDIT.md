# What the paper and release establish

## Provenance

The supplied ICSE version has SHA-256 `bc9d436cc5cdbc646adcade4fff101054caffcfe3c0014e348e933527578cc0d`. Page 166 (PDF page 11), immediately before Acknowledgments, links to [huangd1999/EmpiricalStudyofTestGeneration](https://github.com/huangd1999/EmpiricalStudyofTestGeneration). This direct link establishes provenance despite the earlier title in the README. The [conference listing](https://conf.researchr.org/details/icse-2026/icse-2026-research-track/15/Measuring-the-Influence-of-Incorrect-Code-on-Test-Generation) confirms the final title and authors.

**Assessment** — Use the pinned release as the primary source for task selection and prompt material. It lacks enough information for an exact replay. The checked main branch, revision `15d0fde535bb7ba85881cf7c5408e3dee385aac4`, had five commits. No Table 4 DeepSeek output files appeared in that history. The prepared files contain old `test_case` and `model` fields associated with other models. They are excluded from scoring. The repository has no obvious root license, so this project fetches the data and reads the instruction strings locally without republishing the upstream files.

| Question | Evidence | Replication decision |
|---|---|---|
| Which tasks? | Paper Tables 1–2 and Section 4.2, [prepare/](https://github.com/huangd1999/EmpiricalStudyofTestGeneration/tree/15d0fde535bb7ba85881cf7c5408e3dee385aac4/prepare) | Preserve task IDs, file order, converted APPS functions, MBPP subset and paired incorrect attempts. Skip random re-selection. |
| Which checkpoint? | Section 4.3.1 and [open generator](https://github.com/huangd1999/EmpiricalStudyofTestGeneration/blob/15d0fde535bb7ba85881cf7c5408e3dee385aac4/open_test_case_generation.py) | Use [revision e5d64add](https://huggingface.co/deepseek-ai/deepseek-coder-6.7b-instruct/tree/e5d64addd26a6a1db0f9b863abf6ee3141936807) of the stated model for this study. The authors' historical weights revision is unknown. Use FP16, as in their script. |
| Which decoding settings? | Section 4.4 sets temperature 0, top-p 1, top-k 0 and max_new_tokens 1,024. The open generator sets an input limit of 1,024 and output limit of 512. | Primary run uses greedy decoding with sampling disabled and one beam. Sampling parameters have no effect. Set 1,024 new tokens and preserve the full input. Use raw prompts with no chat template, batch size one and decode only newly generated tokens. Log any hits at the output limit. |
| Can the script run unchanged? | [Open generator](https://github.com/huangd1999/EmpiricalStudyofTestGeneration/blob/15d0fde535bb7ba85881cf7c5408e3dee385aac4/open_test_case_generation.py#L29-L89) uses a global `prompt` before assignment, lacks prompt 1 and 2 branches, duplicates description text in prompt 3, appends unrelated `completion` fields and leaves closing quotes in code-only prompts. [divide_tests.py](https://github.com/huangd1999/EmpiricalStudyofTestGeneration/blob/15d0fde535bb7ba85881cf7c5408e3dee385aac4/divide_tests.py) loops only over prompts 3–5. | Build all five conditions independently. Never convert inference failures to empty responses. The original CodeGeeX gitlink lacks a matching .gitmodules entry in the checked tree. |

## Prompt reconstruction

Use the verified instruction literals and Input/TestCase headings from the open generator. Use its incomplete-function wording for P_T and completed-function wording for the other four conditions. In every row `prompt1 == prompt`, `prompt2 == prompt + canonical_solution` and `prompt3 == prompt + incorrect_completion`.

| Condition | Body |
|---|---|
| P_T | Released `prompt1`, including the task signature and examples |
| P_T_CC | Released `prompt2` |
| P_T_IC | Released `prompt3` |
| P_CC | Canonical solution alone, with required HumanEval function header and helpers restored |
| P_IC | Same construction using the paired incorrect attempt |

For HumanEval remove the target function docstring, retaining the preceding helper definitions. MBPP and APPS supply standalone canonical functions. In those datasets code-only prompts use the corresponding solution field directly, even when it is a fragment. Ignore the pre-existing `prompt4` field because it can contain a different solution and assertions. These choices implement Table 1 and the [README pairing rule](https://github.com/huangd1999/EmpiricalStudyofTestGeneration/blob/15d0fde535bb7ba85881cf7c5408e3dee385aac4/README.md). Exact historical prompt bytes remain unknown.

| Dataset | Blank incorrect field after stripping | Identical to canonical | P_T_IC body fails Python parsing | Inputs over 1,024 tokens |
|---|---:|---:|---:|---:|
| HumanEval | 1 | 0 | 16 | 0 |
| MBPP | 5 | 2 | 21 | 1 |
| APPS | 37 | 3 | 8 | 83 |
| Total | 43 | 5 | 45 | 84 |

The first three columns count tasks and can overlap. The last counts requests. Blank fields leave 42 P_IC bodies with only whitespace and one with a HumanEval header. All canonical prompt bodies parse. Parsing cannot establish semantic correctness. Preserve all rows for the main analysis, then separately report sensitivity to questionable inputs. Review [the flagged IDs](../reports/audit.json) before interpreting the incorrect-code effect.

## How to interpret scores

1. **Extraction.** Take the first Python fence, else the first generic fence, else raw text. Match the release's line-based grouping through each line containing `assert`. This can miscount comments and multiline assertions. Keep raw output for review. The suite uses the entire extracted block, including trailing lines.
2. **Execution.** Construct the reference from `prompt2` with the [CodeGeeX Python imports](https://github.com/THUDM/CodeGeeX/blob/e64e88e40a73358bb4ad60ef24114355e7141880/codegeex/benchmark/utils.py). Run each group independently, then the suite together in original order, with five seconds per invocation. [Upstream task scoring](https://github.com/huangd1999/EmpiricalStudyofTestGeneration/blob/15d0fde535bb7ba85881cf7c5408e3dee385aac4/rq12_correctness.py#L189-L204) instead concatenates passing and failing groups and can repeat HumanEval stubs. Shared setup can change outcomes. No assertion means task failure. Timeouts fail and are counted. Infrastructure failures stop scoring.
3. **Primary test percentage.** Pool passing assertion groups over all extracted groups per dataset and condition, following the counting approach in [the results producer](https://github.com/huangd1999/EmpiricalStudyofTestGeneration/blob/15d0fde535bb7ba85881cf7c5408e3dee385aac4/rq1_correcttestcase_correctness.py). An empty response contributes zero groups. No groups in a cell leaves this value undefined. **Task percentage** is passing nonempty suites divided by all tasks. A script that terminates early or contains irrelevant assertions can distort both measures. Inspect suspicious outputs manually.
4. **Sensitivity.** The paper's Section 3.4.1 gives a per-task example without fully specifying aggregation. `macro_pct` averages task pass fractions, scoring empty tasks zero. The release replaces a zero-pass list with `assert RaisesError`, later counted in the passing column. `placeholder_pct` shows the arithmetic effect of adding one pass and one total for each such task. This diagnostic cannot establish the historical calculation.
5. **Comparison.** Compute signed differences as observed minus published, in percentage points. Retain unrounded counts and display percentages to one decimal when comparing. No incomplete cell gets a delta. Never change the primary protocol after seeing results solely to reduce the discrepancy.

The evaluator is a research approximation. Containers share a kernel, and passing arbitrary generated Python is an imperfect correctness oracle. Use a disposable offline VM with no credentials for real scoring. The notebook and CI never execute generated outputs.

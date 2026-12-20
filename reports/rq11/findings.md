# RQ1.1 replication findings

We compared DeepSeek-Coder-6.7B-Instruct with [Table 4 of the ICSE study](https://doi.org/10.1145/3744916.3764532) across HumanEval, MBPP and APPS. Each batch size used the same 470 tasks and five prompt conditions. The 7,050 generations represent three paired runs. See the [complete aggregate results](results.md).

## Batch size and throughput

Batch 4 generated 132.94 tokens per second, about 3.38 times the throughput of batch 1. Between 20.38% and 22.21% of response strings differed across pairs of runs. Only 20 to 25 of the 2,350 matched prompts per pair changed whether the whole suite passed. Across the 15 conditions, mean absolute differences from the paper ranged from 8.31 to 8.94 percentage points for test accuracy and from 7.37 to 7.42 for task accuracy.

## Scoring sensitivity

APPS with task descriptions alone produced the largest discrepancy. Test accuracy was 22.15% to 23.06% across runs, compared with 72.3% in the paper. Removing common indentation from each test group raised accuracy to 43.73% to 44.64%.

A separate reconstruction of the [released grouping rule](https://github.com/huangd1999/EmpiricalStudyofTestGeneration/blob/15d0fde535bb7ba85881cf7c5408e3dee385aac4/divide_tests.py#L84-L138) yielded 69.26% to 71.48% on the same outputs. All 5,142 additional group passes across the three runs involved assertions nested inside a function without a new top-level call. The numerical agreement therefore overstates successful test execution. The original Table 4 outputs were unavailable to us, so this finding cannot establish which assertions ran in the published experiment.

## Limitations

Our reconstruction produced syntactically invalid code in all 85 HumanEval incorrect-code-only inputs. Other conditions were sensitive to copied examples, extraction and output length. The code-only task accuracy gaps for HumanEval and MBPP remain unresolved. These findings support validating prompt construction and checking that assertions exercise the intended reference implementation before interpreting differences as model effects.

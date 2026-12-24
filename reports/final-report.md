# Replicating DeepSeek test generation accuracy

## Research question and scope

How closely can we reproduce the DeepSeek-Coder-6.7B-Instruct row in Table 4 of Huang et al., [Measuring the Influence of Incorrect Code on Test Generation](https://doi.org/10.1145/3744916.3764532)? We studied Python test generation accuracy under RQ1.1 and examined how batch size, prompt construction and scoring affected agreement.

We achieved a partial replication. With the original prompts at batch size 4, revising the scoring rules reduced mean absolute error from 8.45 to 7.51 percentage points for test accuracy and from 7.37 to 7.00 for task accuracy. The test-level improvement depended heavily on one APPS condition.

## Experimental design

We used 85 HumanEval, 213 MBPP and 172 APPS tasks. Each task had five inputs covering the description alone, the description with correct or incorrect code, and correct or incorrect code alone. We checked the [published targets](../targets.csv) and [prepared inputs](../docs/AUDIT.md) before generation.

Each run used an RTX 4090, FP16, greedy decoding, left padding and a 1,024-token generation limit. Batch sizes 4, 2 and 1 produced 2,350 responses each. These paired runs share task IDs. We ran generated tests against the reference implementations in isolated CPython WebAssembly guests.

Test accuracy divides passing assertion groups by all extracted groups within a condition. Task accuracy measures the fraction of tasks with a passing suite. We averaged absolute differences from the paper across 15 equally weighted dataset and prompt combinations. This prevents positive and negative differences from cancelling.

## Results

### Batch size

Batch 4 generated 132.94 tokens per second and completed inference in 4.96 hours. Batch 1 generated 39.35 tokens per second and took 16.75 hours. Across pairs of runs, roughly one in five responses changed, while only 20 to 25 of the 2,350 matched inputs changed suite pass status. Test accuracy MAE ranged from 8.31 to 8.94 points. See the [baseline results](rq11/results.md).

### Prompt construction

We used batch 4 for paired replays and generated 1,148 distinct changed inputs. Merging duplicate headers produced the largest task-level increase on MBPP with a description and correct code. Task accuracy rose by 14.08 points from a baseline already above the paper. All three prompt changes together raised mean task accuracy by 2.72 points and widened task MAE to 10.60. See the [prompt comparisons](rq11/prompt-sensitivity.md).

### Scoring and interactions

The four scoring changes together reduced both errors on all three original batches. On batch 4, APPS description-only test accuracy rose from 22.77% to 43.87%, compared with 72.30% published. Task accuracy rose from 6.40% to 11.63%, compared with 32.00%. Removing this condition from a secondary comparison increased test MAE under revised scoring from 5.52 to 6.02 points across the remaining 14 conditions.

Applying both prompt and scoring changes yielded test MAE of 8.03 and task MAE of 9.01 points. The resulting task accuracy for correct code alone remained high on HumanEval (34.12% versus 14.10%) and MBPP (21.60% versus 7.00%). See the [scoring comparisons](rq11/evaluation-sensitivity.md) and [joint results](rq11/combined-analysis.md).

## Interpretation and limitations

A separate reconstruction of the released grouping rule produced APPS description-only test accuracy near the published figure. Across three batches, 5,142 additional group passes involved assertions nested inside a function without a new top-level call. Successful program exit can therefore overstate assertion execution. The [grouping analysis](rq11/findings.md) describes the evidence. The authors’ historical prompts, outputs and runtime remain unavailable to us, so the cause of the published scores remains uncertain.

The five-second timeout, lack of NumPy in the guest, malformed supplied implementations and truncated outputs can affect scores. Requiring a reference call during an assertion may reject valid precomputed values. Recovering a complete prefix may accept part of an unfinished suite. Batch companions stayed fixed during replays, although changed input lengths could alter padding. These experiments measure sensitivity to specific choices.

## Conclusion

Batch 4 offered the highest throughput in our setting. Scoring explained part of the APPS discrepancy, while prompt changes had their largest effects on suite success. The unresolved code-only differences limit claims of numerical replication. Future work includes obtaining historical inputs, validating precomputed assertions and extending the study to C.

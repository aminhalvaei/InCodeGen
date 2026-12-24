# How prompt construction affected test generation

We changed one input per replay, keeping its original slot and three batch companions. Four control batches reproduced all 16 archived responses. Identical prompt variants shared a generation. The seven combinations required 1,148 distinct changed inputs. We used the original scoring method throughout.

- **P1** merges a documented stub with its implementation and removes orphan function headers from code-only inputs.
- **P2** normalizes indentation while checking that the parsed syntax tree stays equivalent.
- **P3** aligns documentation and imports across paired inputs. Its effect includes both edits.

Δ is the change from the original run at the same batch size. Mean absolute error (MAE) measures distance from Table 4 across 15 equally weighted conditions. Both use percentage points. Digits identify the changes applied together.

|Batch|Prompt|Scoring|Changed inputs|Test Δ|Task Δ|Test MAE|Task MAE|
|---:|---|---|---:|---:|---:|---:|---:|
| 4 | Original | Original | 0 | +0.00 | +0.00 | 8.45 | 7.37 |
| 4 | P1 | Original | 622 | -0.40 | +2.23 | 8.79 | 9.99 |
| 4 | P2 | Original | 210 | -0.03 | -0.03 | 8.48 | 7.33 |
| 4 | P3 | Original | 84 | +0.26 | -0.30 | 8.35 | 7.63 |
| 4 | P12 | Original | 727 | -0.61 | +2.36 | 9.00 | 10.11 |
| 4 | P13 | Original | 631 | -0.19 | +2.63 | 8.71 | 10.50 |
| 4 | P23 | Original | 268 | +0.25 | -0.27 | 8.35 | 7.66 |
| 4 | P123 | Original | 736 | -0.41 | +2.72 | 8.92 | 10.60 |

P1 had its largest task-level effect on MBPP with a description and correct code. Of 213 tasks, 42 gained a passing suite and 12 lost one. The net increase was 14.08 points with a paired 95% bootstrap interval of 7.51 to 20.66 points. The interval uses 2,000 task resamples and has no multiple-comparison adjustment.

## Eligibility of incorrect implementations

The P4 structural screen retained 35 of 85 HumanEval, 83 of 213 MBPP and 84 of 172 APPS implementations. The screen checks for issues such as missing targets, blank text and invalid syntax. Semantic correctness remains unverified. Filtering changes the task population, so the primary comparisons retain baseline scores for unusable or unchanged inputs.

## Batch 4 by condition

Each pair gives the test and task accuracy changes in percentage points. T denotes a description, CC correct code and IC incorrect code. See the [baseline results](results.md) for absolute scores and targets.

|Dataset|Condition|P1|P2|P3|P123|
|---|---|---:|---:|---:|---:|
| humaneval | P_T | +0.00 / +0.00 | +0.00 / +0.00 | +0.00 / +0.00 | +0.00 / +0.00 |
| humaneval | P_T_CC | +0.00 / +0.00 | +0.00 / +0.00 | +0.00 / +0.00 | +0.00 / +0.00 |
| humaneval | P_T_IC | +0.41 / +10.59 | +0.00 / +0.00 | +0.55 / +1.18 | +0.43 / +11.76 |
| humaneval | P_CC | +0.00 / +0.00 | +0.00 / +0.00 | +0.00 / +0.00 | +0.00 / +0.00 |
| humaneval | P_IC | -4.26 / +5.88 | +0.00 / +0.00 | +2.49 / -2.35 | -4.35 / +5.88 |
| mbpp | P_T | +0.00 / +0.00 | +0.00 / +0.00 | +0.00 / +0.00 | +0.00 / +0.00 |
| mbpp | P_T_CC | +3.19 / +14.08 | +0.38 / -0.94 | -0.00 / -2.35 | +2.79 / +20.66 |
| mbpp | P_T_IC | +2.69 / +4.69 | +0.00 / +0.00 | -0.53 / +0.00 | +2.84 / +4.69 |
| mbpp | P_CC | +0.00 / +0.00 | -0.83 / +0.47 | +0.00 / +0.00 | -0.83 / +0.47 |
| mbpp | P_IC | +0.00 / +0.00 | +0.00 / +0.00 | +0.77 / -0.94 | +0.77 / -0.94 |
| apps | P_T | +0.00 / +0.00 | +0.00 / +0.00 | +0.00 / +0.00 | +0.00 / +0.00 |
| apps | P_T_CC | -4.44 / -2.91 | +0.00 / +0.00 | -0.03 / +0.00 | -4.44 / -2.91 |
| apps | P_T_IC | -3.58 / +1.16 | +0.00 / +0.00 | +0.35 / +0.00 | -3.54 / +1.16 |
| apps | P_CC | +0.00 / +0.00 | +0.00 / +0.00 | +0.00 / +0.00 | +0.00 / +0.00 |
| apps | P_IC | +0.00 / +0.00 | +0.00 / +0.00 | +0.25 / +0.00 | +0.25 / +0.00 |

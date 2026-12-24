# How scoring affected measured accuracy

We applied 16 scoring configurations to the same 7,050 responses. Each dataset and condition uses the original tasks. Extraction can change how many assertion groups enter the test accuracy denominator.

- **V1** removes common indentation after an unexpected indent, protecting multiline string contents.
- **V2** requires every assertion site to execute successfully. It rejects empty or skipped checks.
- **V3** requires a call to the original target during each observed assertion. This can reject valid precomputed values and cannot prove that the call determined the result.
- **V4** groups complete Python statements and recovers some leading assertions or complete prefixes of truncated output. A recovered prefix may pass even when the full response is incomplete.

Δ is the change from the original run at the same batch size. Mean absolute error (MAE) measures distance from Table 4 across 15 equally weighted conditions. Both use percentage points. Digits identify the changes applied together.

|Batch|Prompt|Scoring|Changed inputs|Test Δ|Task Δ|Test MAE|Task MAE|
|---:|---|---|---:|---:|---:|---:|---:|
| 4 | Original | Original | 0 | +0.00 | +0.00 | 8.45 | 7.37 |
| 4 | Original | V1 | 0 | +2.08 | +0.14 | 7.60 | 7.37 |
| 4 | Original | V2 | 0 | -0.96 | -0.41 | 8.48 | 7.34 |
| 4 | Original | V3 | 0 | -1.44 | -2.99 | 8.69 | 7.25 |
| 4 | Original | V4 | 0 | +0.35 | +3.31 | 8.19 | 9.24 |
| 4 | Original | V12 | 0 | +1.12 | -0.27 | 7.62 | 7.34 |
| 4 | Original | V13 | 0 | +0.62 | -2.89 | 7.77 | 7.21 |
| 4 | Original | V14 | 0 | +2.35 | +3.56 | 7.38 | 9.12 |
| 4 | Original | V23 | 0 | -1.44 | -2.99 | 8.69 | 7.25 |
| 4 | Original | V24 | 0 | +0.30 | +3.23 | 8.18 | 9.24 |
| 4 | Original | V34 | 0 | -0.22 | +0.35 | 8.34 | 7.15 |
| 4 | Original | V123 | 0 | +0.62 | -2.89 | 7.77 | 7.21 |
| 4 | Original | V124 | 0 | +2.29 | +3.49 | 7.37 | 9.12 |
| 4 | Original | V134 | 0 | +1.77 | +0.56 | 7.51 | 7.00 |
| 4 | Original | V234 | 0 | -0.22 | +0.35 | 8.34 | 7.15 |
| 4 | Original | V1234 | 0 | +1.77 | +0.56 | 7.51 | 7.00 |
| 2 | Original | Original | 0 | +0.00 | +0.00 | 8.31 | 7.38 |
| 2 | Original | V1234 | 0 | +1.85 | +0.59 | 7.11 | 6.79 |
| 1 | Original | Original | 0 | +0.00 | +0.00 | 8.94 | 7.42 |
| 1 | Original | V1234 | 0 | +1.85 | +0.45 | 7.55 | 6.84 |

V1 contributed most of the APPS description-only test gain. V4 raised mean task accuracy by 3.31 points on batch 4 and increased task MAE by 1.87 points. V2 and V3 overlap when a suite executes no checks. Counts can also vary near the five-second timeout.

## Batch 4 by condition

Each pair gives the test and task accuracy changes in percentage points. T denotes a description, CC correct code and IC incorrect code. See the [baseline results](results.md) for absolute scores and targets.

|Dataset|Condition|V1|V2|V3|V4|V1234|
|---|---|---:|---:|---:|---:|---:|
| humaneval | P_T | +0.43 / +0.00 | -0.11 / +0.00 | -0.43 / +0.00 | +0.98 / +1.18 | +0.55 / +1.18 |
| humaneval | P_T_CC | +0.00 / +0.00 | +0.00 / +0.00 | -0.68 / -5.88 | +1.04 / +4.71 | +0.37 / -1.18 |
| humaneval | P_T_IC | +0.00 / +0.00 | -0.20 / -1.18 | -0.61 / -1.18 | +0.51 / +1.18 | +0.03 / +1.18 |
| humaneval | P_CC | +0.00 / +0.00 | +0.00 / +0.00 | -0.62 / -3.53 | +0.60 / +0.00 | -0.03 / -3.53 |
| humaneval | P_IC | +0.00 / +0.00 | -0.22 / -1.18 | -0.50 / -1.18 | +0.57 / +2.35 | +0.28 / +2.35 |
| mbpp | P_T | +0.00 / +0.00 | -0.06 / +0.00 | -0.61 / -0.47 | +0.40 / +2.35 | -0.21 / +1.41 |
| mbpp | P_T_CC | +0.00 / +0.00 | -0.02 / -0.94 | -0.75 / -10.33 | +1.26 / +10.33 | +0.34 / +0.00 |
| mbpp | P_T_IC | +2.11 / +0.47 | -0.12 / +0.00 | -0.88 / -6.10 | +1.53 / +5.16 | +2.27 / -1.41 |
| mbpp | P_CC | +0.10 / +0.00 | +0.00 / +0.00 | -0.91 / -4.69 | +0.22 / +2.35 | -0.60 / -2.35 |
| mbpp | P_IC | +3.87 / +0.47 | +0.00 / +0.00 | -0.53 / -2.82 | +0.48 / +1.41 | +3.69 / -1.41 |
| apps | P_T | +20.99 / +0.58 | -0.06 / +0.00 | -0.72 / +0.00 | +1.27 / +3.49 | +21.10 / +5.23 |
| apps | P_T_CC | +0.27 / +0.00 | -6.76 / -1.16 | -7.01 / -1.16 | -2.06 / +5.81 | -2.29 / +5.81 |
| apps | P_T_IC | +3.19 / +0.58 | -6.68 / -1.16 | -6.90 / -2.91 | -2.62 / +6.40 | +0.28 / +2.91 |
| apps | P_CC | +0.19 / +0.00 | -0.05 / +0.00 | -0.33 / -4.07 | +0.45 / +2.33 | +0.31 / -1.74 |
| apps | P_IC | +0.00 / +0.00 | -0.06 / -0.58 | -0.15 / -0.58 | +0.63 / +0.58 | +0.48 / +0.00 |

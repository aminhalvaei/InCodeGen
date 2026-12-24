# Joint effects of prompt construction and scoring

We crossed eight prompt configurations with sixteen scoring configurations at batch 4. The table compares the original run, [prompt changes](prompt-sensitivity.md), [scoring changes](evaluation-sensitivity.md) and their combination.

Δ is the change from the original run at the same batch size. Mean absolute error (MAE) measures distance from Table 4 across 15 equally weighted conditions. Both use percentage points. Digits identify the changes applied together.

|Batch|Prompt|Scoring|Changed inputs|Test Δ|Task Δ|Test MAE|Task MAE|
|---:|---|---|---:|---:|---:|---:|---:|
| 4 | Original | Original | 0 | +0.00 | +0.00 | 8.45 | 7.37 |
| 4 | Original | V1234 | 0 | +1.77 | +0.56 | 7.51 | 7.00 |
| 4 | P123 | Original | 736 | -0.41 | +2.72 | 8.92 | 10.60 |
| 4 | P123 | V1234 | 736 | +1.71 | +2.51 | 8.03 | 9.01 |

The joint change exceeded the sum of the two separate changes by 0.34 points for test accuracy and fell 0.77 points below it for task accuracy. These interactions use paired differences on the same task IDs.

Across the 128 combinations, P23 with V124 gave the lowest observed test MAE (7.23) and a task MAE of 9.22. Original prompts with V134 or V1234 gave the lowest task MAE (7.00). These rankings are exploratory because selection and measurement used the same tasks.

## Agreement with Table 4

Each entry gives test accuracy / task accuracy in percent.

|Dataset|Condition|Paper|Original|P123|V1234|P123 + V1234|
|---|---|---:|---:|---:|---:|---:|
| humaneval | P_T | 79.80 / 48.20 | 78.95 / 49.41 | 78.95 / 49.41 | 79.50 / 50.59 | 79.50 / 50.59 |
| humaneval | P_T_CC | 71.80 / 38.80 | 65.63 / 38.82 | 65.63 / 38.82 | 65.99 / 37.65 | 65.99 / 37.65 |
| humaneval | P_T_IC | 54.90 / 20.00 | 64.83 / 25.88 | 65.27 / 37.65 | 64.87 / 27.06 | 64.97 / 35.29 |
| humaneval | P_CC | 59.60 / 14.10 | 66.46 / 37.65 | 66.46 / 37.65 | 66.43 / 34.12 | 66.43 / 34.12 |
| humaneval | P_IC | 58.00 / 23.50 | 53.95 / 23.53 | 49.59 / 29.41 | 54.22 / 25.88 | 49.49 / 30.59 |
| mbpp | P_T | 74.20 / 58.20 | 72.12 / 51.64 | 72.12 / 51.64 | 71.91 / 53.05 | 71.91 / 53.05 |
| mbpp | P_T_CC | 62.30 / 11.30 | 54.93 / 12.68 | 57.72 / 33.33 | 55.27 / 12.68 | 58.65 / 27.23 |
| mbpp | P_T_IC | 47.90 / 16.90 | 57.77 / 24.41 | 60.61 / 29.11 | 60.04 / 23.00 | 63.37 / 25.82 |
| mbpp | P_CC | 56.80 / 7.00 | 56.49 / 23.94 | 55.66 / 24.41 | 55.89 / 21.60 | 55.01 / 21.60 |
| mbpp | P_IC | 46.50 / 21.60 | 46.49 / 15.49 | 47.25 / 14.55 | 50.18 / 14.08 | 50.87 / 13.62 |
| apps | P_T | 72.30 / 32.00 | 22.77 / 6.40 | 22.77 / 6.40 | 43.87 / 11.63 | 43.87 / 11.63 |
| apps | P_T_CC | 53.20 / 9.90 | 50.96 / 6.98 | 46.52 / 4.07 | 48.67 / 12.79 | 46.44 / 10.47 |
| apps | P_T_IC | 29.10 / 6.40 | 42.32 / 12.21 | 38.78 / 13.37 | 42.61 / 15.12 | 41.86 / 16.86 |
| apps | P_CC | 41.20 / 4.10 | 39.80 / 7.56 | 39.80 / 7.56 | 40.11 / 5.81 | 40.11 / 5.81 |
| apps | P_IC | 30.30 / 6.40 | 17.39 / 2.91 | 17.64 / 2.91 | 17.87 / 2.91 | 17.98 / 2.91 |

Excluding APPS P_T as a sensitivity check, test MAE across the other 14 conditions rose from 5.52 to 6.02 with scoring changes and to 6.57 with both sets of changes. The primary comparison includes all 15 conditions.

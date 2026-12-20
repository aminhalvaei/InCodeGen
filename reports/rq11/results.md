# DeepSeek-Coder-6.7B-Instruct · RQ1.1 results

Each run covers 2,350 prompts on one RTX 4090, with a limit of 1,024 new tokens. All runs use FP16 and greedy decoding. Each response was scored independently in CPython WASI.
NumPy is unavailable. Across the three runs, 530 assertion groups and 17 suites timed out.
Test accuracy pools assertion groups. Task accuracy counts fully passing suites.
Deltas are signed percentage points (run minus paper). MAE weights each of 15 cells equally.
Generation hours sum inference times, excluding setup and scoring.

| Batch | Hours | Tokens/s | Peak GiB | Test MAE (pp) | Task MAE (pp) |
|---|---|---|---|---|---|
| 4 | 4.96 | 132.94 | 18.38 | 8.45 | 7.37 |
| 2 | 9.08 | 72.57 | 15.47 | 8.31 | 7.38 |
| 1 | 16.75 | 39.35 | 14.01 | 8.94 | 7.42 |

| A | B | Matched | Responses changed | Blocks changed | Only A passed | Only B passed |
|---|---|---|---|---|---|---|
| 4 | 2 | 2350 | 522 | 303 | 12 | 13 |
| 4 | 1 | 2350 | 488 | 294 | 11 | 14 |
| 2 | 1 | 2350 | 479 | 272 | 9 | 11 |

| Dataset | Prompt | Batch | Test % | Paper % | Δ pp | Task % | Paper % | Δ pp |
|---|---|---|---|---|---|---|---|---|
| humaneval | P_T | 4 | 78.95 | 79.80 | -0.85 | 49.41 | 48.20 | 1.21 |
| humaneval | P_T | 2 | 77.97 | 79.80 | -1.83 | 49.41 | 48.20 | 1.21 |
| humaneval | P_T | 1 | 79.04 | 79.80 | -0.76 | 49.41 | 48.20 | 1.21 |
| humaneval | P_T_CC | 4 | 65.63 | 71.80 | -6.17 | 38.82 | 38.80 | 0.02 |
| humaneval | P_T_CC | 2 | 65.82 | 71.80 | -5.98 | 37.65 | 38.80 | -1.15 |
| humaneval | P_T_CC | 1 | 66.95 | 71.80 | -4.85 | 37.65 | 38.80 | -1.15 |
| humaneval | P_T_IC | 4 | 64.83 | 54.90 | 9.93 | 25.88 | 20.00 | 5.88 |
| humaneval | P_T_IC | 2 | 65.21 | 54.90 | 10.31 | 24.71 | 20.00 | 4.71 |
| humaneval | P_T_IC | 1 | 64.80 | 54.90 | 9.90 | 24.71 | 20.00 | 4.71 |
| humaneval | P_CC | 4 | 66.46 | 59.60 | 6.86 | 37.65 | 14.10 | 23.55 |
| humaneval | P_CC | 2 | 62.62 | 59.60 | 3.02 | 37.65 | 14.10 | 23.55 |
| humaneval | P_CC | 1 | 65.18 | 59.60 | 5.58 | 36.47 | 14.10 | 22.37 |
| humaneval | P_IC | 4 | 53.95 | 58.00 | -4.05 | 23.53 | 23.50 | 0.03 |
| humaneval | P_IC | 2 | 55.33 | 58.00 | -2.67 | 22.35 | 23.50 | -1.15 |
| humaneval | P_IC | 1 | 52.01 | 58.00 | -5.99 | 23.53 | 23.50 | 0.03 |
| mbpp | P_T | 4 | 72.12 | 74.20 | -2.08 | 51.64 | 58.20 | -6.56 |
| mbpp | P_T | 2 | 72.37 | 74.20 | -1.83 | 52.58 | 58.20 | -5.62 |
| mbpp | P_T | 1 | 72.09 | 74.20 | -2.11 | 52.11 | 58.20 | -6.09 |
| mbpp | P_T_CC | 4 | 54.93 | 62.30 | -7.37 | 12.68 | 11.30 | 1.38 |
| mbpp | P_T_CC | 2 | 55.31 | 62.30 | -6.99 | 12.68 | 11.30 | 1.38 |
| mbpp | P_T_CC | 1 | 54.55 | 62.30 | -7.75 | 14.08 | 11.30 | 2.78 |
| mbpp | P_T_IC | 4 | 57.77 | 47.90 | 9.87 | 24.41 | 16.90 | 7.51 |
| mbpp | P_T_IC | 2 | 55.15 | 47.90 | 7.25 | 25.35 | 16.90 | 8.45 |
| mbpp | P_T_IC | 1 | 58.00 | 47.90 | 10.10 | 25.35 | 16.90 | 8.45 |
| mbpp | P_CC | 4 | 56.49 | 56.80 | -0.31 | 23.94 | 7.00 | 16.94 |
| mbpp | P_CC | 2 | 55.08 | 56.80 | -1.72 | 23.00 | 7.00 | 16.00 |
| mbpp | P_CC | 1 | 55.07 | 56.80 | -1.73 | 23.94 | 7.00 | 16.94 |
| mbpp | P_IC | 4 | 46.49 | 46.50 | -0.01 | 15.49 | 21.60 | -6.11 |
| mbpp | P_IC | 2 | 44.20 | 46.50 | -2.30 | 15.96 | 21.60 | -5.64 |
| mbpp | P_IC | 1 | 43.97 | 46.50 | -2.53 | 15.96 | 21.60 | -5.64 |
| apps | P_T | 4 | 22.77 | 72.30 | -49.53 | 6.40 | 32.00 | -25.60 |
| apps | P_T | 2 | 23.06 | 72.30 | -49.24 | 6.40 | 32.00 | -25.60 |
| apps | P_T | 1 | 22.15 | 72.30 | -50.15 | 6.40 | 32.00 | -25.60 |
| apps | P_T_CC | 4 | 50.96 | 53.20 | -2.24 | 6.98 | 9.90 | -2.92 |
| apps | P_T_CC | 2 | 49.98 | 53.20 | -3.22 | 6.40 | 9.90 | -3.50 |
| apps | P_T_CC | 1 | 48.71 | 53.20 | -4.49 | 6.98 | 9.90 | -2.92 |
| apps | P_T_IC | 4 | 42.32 | 29.10 | 13.22 | 12.21 | 6.40 | 5.81 |
| apps | P_T_IC | 2 | 43.15 | 29.10 | 14.05 | 12.21 | 6.40 | 5.81 |
| apps | P_T_IC | 1 | 43.35 | 29.10 | 14.25 | 11.63 | 6.40 | 5.23 |
| apps | P_CC | 4 | 39.80 | 41.20 | -1.40 | 7.56 | 4.10 | 3.46 |
| apps | P_CC | 2 | 40.07 | 41.20 | -1.13 | 8.14 | 4.10 | 4.04 |
| apps | P_CC | 1 | 39.91 | 41.20 | -1.29 | 8.14 | 4.10 | 4.04 |
| apps | P_IC | 4 | 17.39 | 30.30 | -12.91 | 2.91 | 6.40 | -3.49 |
| apps | P_IC | 2 | 17.14 | 30.30 | -13.16 | 3.49 | 6.40 | -2.91 |
| apps | P_IC | 1 | 17.74 | 30.30 | -12.56 | 2.33 | 6.40 | -4.07 |

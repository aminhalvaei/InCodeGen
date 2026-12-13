# From project setup to a defensible Table 4 comparison

Work through the milestones in order. Push at each checkpoint so your supervisor can review the evidence while the work is in progress.

| Milestone | What you do | Evidence to push |
|---|---|---|
| 0 · Setup completed locally | Review the [audit](docs/AUDIT.md) and [targets](targets.csv) | Existing commits, input hashes, anomaly counts, token plan |
| 1 · Before GPU work | Connect GitHub, ask the authors for missing files, agree on the primary scoring rule with your supervisor | Protocol notes and any clarified assumptions |
| 2 · First GPU session | Generate 15 responses, one task per dataset under all five conditions | Environment, throughput, memory, empty and truncated counts |
| 3 · First CPU evaluation | Compare automated and hand-checked results for the pilot | Pilot CSV and short discrepancy log |
| 4 · Full experiment | Run HumanEval, then MBPP, then APPS in resumable chunks | Per-dataset progress, manifests, timing and exceptions |
| 5 · Report | Complete 15 paired comparisons, investigate disagreements and test sensitivity | Final CSV, findings, limitations and tagged commit |

## 1. Connect your supervisor to the work

Create an **empty private** GitHub repository under your account, for example `InCodeGen-C`. Leave the initial README and license unchecked. Copy its HTTPS URL and replace YOUR-ACCOUNT below. Run these commands from the project root once.

```sh
git status
git log --oneline
git remote add origin https://github.com/YOUR-ACCOUNT/InCodeGen-C.git
git push -u origin main
```

Invite your supervisor through repository access settings. Check the first Actions run, especially the Docker smoke test. Keep raw completions, PDFs, author source files, tokens, weights and notebook output archives private. The ignore file covers the intended storage locations. Inspect `git diff --cached` before every push.

At each milestone append a dated entry to [PROGRESS.md](PROGRESS.md), then commit only the reviewed files. For example, after transferring a pilot report to `reports/pilot.csv` run the following.

```sh
git add PROGRESS.md reports/pilot.csv
git diff --cached
git commit -m "Report pilot timing and reconcile manually checked assertions"
git push
```

For the authors, a draft you can send follows. No message has been sent.

> I am reproducing the DeepSeek-Coder-6.7B-Instruct row of Table 4 in your ICSE 2026 paper. Could you share the raw generations or per-task counts for the 15 conditions, the exact five prompt templates, and the checkpoint and library versions? The public open-model script uses 512 new tokens while Section 4.4 specifies 1,024. Which input and output limits were used? Were the blank or identical incorrect completions in the released files used as-is? Finally, did you pool assertions or average per task, and how did you handle tasks with zero passing tests?

If the authors supply original outputs, archive them privately with hashes. Recompute scores on those outputs as a separate replay before paying for fresh inference. Keep independent generations in a different run folder.

## 2. Run the pilot on Kaggle or Colab

Use the supplied `rq11-project.zip` or rebuild it from any committed version with `git archive --format=zip --output=rq11-project.zip HEAD`. Open [the notebook](notebooks/pilot.ipynb), enable Internet and a GPU, then attach the ZIP privately. The notebook runs the equivalents of these commands with the platform's CUDA PyTorch installation.

```sh
python -m pip install -r requirements-gpu.txt
python -m rq11.study
python -m rq11.generate --plan
python -m rq11.generate --limit 1 --run runs/pilot
```

The first tasks are HumanEval/0, MBPP 2 and APPS 4801. These are a mechanical check, not a representative sample. Inspect the raw responses as text. Confirm each ID has five prompt labels, the generated part excludes the input, fences and assertion counts look reasonable, and no response was silently lost. Record the manifest, seconds, peak memory, output-limit hits and extraction failures. If you see mostly empty tests, investigate the raw template and stop before scaling.

**Budget.** Start free. The [checkpoint](https://huggingface.co/deepseek-ai/deepseek-coder-6.7b-instruct/tree/e5d64addd26a6a1db0f9b863abf6ee3141936807) has about 6.74 billion parameters. FP16 weights alone occupy about 12.6 GiB. Cache, activations and CUDA overhead add to this. A 16 GB class GPU can be tight, especially for APPS. Use one GPU and batch size one. If it runs out of memory in a fresh session or throughput is too slow, try a 24 GB GPU before renting anything larger. A separate 4-bit run would change the experiment. No training or fine-tuning is required.

The longest measured input has 1,903 tokens. Input plus the 1,024-token generation cap is within the [16,384-token model context](https://huggingface.co/deepseek-ai/deepseek-coder-6.7b-instruct/blob/e5d64addd26a6a1db0f9b863abf6ee3141936807/config.json). Test longer APPS examples early. The complete run has 827,485 input tokens and **at most** 2,406,400 generated tokens.

Estimate GPU hours by multiplying average seconds per response by remaining responses and dividing by 3,600. Use separate averages for the three datasets once available. At 10 seconds per response the full run would take about 6.5 GPU hours, at 30 seconds about 19.6. These are scenarios. Add setup and interruption time, then multiply by the actual hourly rental price. Score on CPU separately.

## 3. Evaluate the pilot

Use a disposable Linux VM for scoring. While online, copy the project and run the following setup. Build the image only from `evaluator/`. CI tests a fixed toy function and never receives your raw outputs.

```sh
python -m rq11.study
docker build -t rq11-evaluator:local evaluator
RQ11_DOCKER=1 python -m unittest discover -s tests -v
```

Transfer `pilot.zip`, disconnect external network access, and keep the VM free of personal data and credentials. Use the archive produced by your notebook. It contains `manifest.json` and `responses/` at the top level.

```sh
python -m zipfile -e pilot.zip runs/pilot
python -m rq11.score --run runs/pilot --partial
```

The evaluator sends code over stdin to one restricted container per response. It uses no host mounts, no network, a read-only filesystem, a non-root user and resource limits. A container still shares the VM kernel. Never paste generated code into a credentialed shell.

Check `runs/pilot/partial.csv` and `runs/pilot/scores/`. Hand-check several simple assertions per dataset against the correct function and verify the nonempty suite rule. Include one failed assertion and a case with no assertions if present. Investigate timeouts, missing imports and broken extraction. Fix protocol issues before committing to a full run. If settings change, start a new run.

## 4. Generate and evaluate the full grid

Set `name = "full"` in the notebook and start with a budget of 25–50 responses per session. Export `full.zip` frequently. Restore the **whole** previous archive on the next session. Running the same command skips completed responses. A change to GPU model, software versions or the generator can require a separate run. Keep one writer per run. These are equivalent terminal commands for a single environment, repeated until each dataset is complete.

```sh
python -m rq11.generate --dataset humaneval --run runs/full --budget 50
python -m rq11.generate --dataset mbpp --run runs/full --budget 50
python -m rq11.generate --dataset apps --run runs/full --budget 50
```

Expect 425, 1,065 and 860 responses respectively. Repeat the VM transfer with `full.zip` and `runs/full`. Use `--partial` for interim scoring. Final scoring checks all expected keys and prompt hashes and refuses an incomplete run.

```sh
python -m zipfile -e full.zip runs/full
python -m rq11.score --run runs/full
```

Keep the per-task scores and raw files in private storage. Save the code commit, image ID, manifest and archive checksum with the run. The scoring command can resume from cached records when the scorer, image and response hashes match.

## 5. Finish the comparison

Copy `runs/full/comparison.csv` to `reports/deepseek.csv`. Check the 15 rows and 30 percentage-point deltas. For example, HumanEval P_T has a target of 48.2% task accuracy, which corresponds to 41 of 85 passing suites. Report matches at the displayed precision alongside absolute deviations and the actual counts.

Investigate the largest gaps first. Compare pooled against macro and placeholder-adjusted test rates. Inspect anomalous incorrect examples and long APPS prompts. If a separate 512-token or truncated-input experiment is warranted, change one setting at a time and label it separately. Do not select whichever variant happens to be closest.

Write `reports/findings.md` with methods, comparison, timing, costs, issues, and what remains uncertain. Distinguish exact matches from directional agreement. Update the progress log and tag the reviewed commit with `git tag -a rq11-v1 -m "DeepSeek Table 4 comparison"`, then `git push origin rq11-v1`.

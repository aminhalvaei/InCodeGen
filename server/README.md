# Sharif HPC · RTX 4090 · Ubuntu Server 24.04

Use a private account and a single 24 GB RTX 4090. The archive contains the
authors' pinned inputs. Keep it and all raw responses private. The scripts do
not buy a rental, change drivers, start billing or run generated tests.

## Before renting, on the laptop

The small package is already built. To rebuild after code changes, run from
the repository root with Python 3.11 or newer.

```bash
python3 -m rq11.study
python3 -m unittest discover -s tests
python3 -m server.pack
(cd dist && sha256sum -c rq11-4090.tar.gz.sha256)
```

Choose the download route before you pay. Ask whether the VM can fetch
Hugging Face model files (including redirected downloads), PyPI wheels and
Ubuntu packages. Check SSH access, the driver, and the rental start time.

* **Direct download on the VM** uses the small archive alone. Setup downloads
  the PyTorch CUDA wheels, dependencies and 13.48 GB of model weights. At
  8 Mbit/s the weights alone take at least 3 hours 45 minutes.
* **Optional local staging** helps with blocked sites or a faster upload
  route. It still requires transferring the files to the VM. Allow about
  20 GB plus pip cache. The laptop has an isolated Python 3.12 under
  `dist/py`. On another Linux x86-64 machine use Python 3.12 with pip.
  Run either or both commands before renting. Rerun after interruptions.

```bash
bash server/prefetch.sh wheels
bash server/prefetch.sh model
```

The optional files stay in `dist/assets/`. The model downloader resumes
partial files and verifies Git blob IDs and SHA-256 hashes against the pinned
revision. Only upload completed assets. Never upload the entire repository,
virtual environments, SSH keys, or the pilot run.

## Hand off SSH access

After the VM is issued, get its SSH username, address, port, host key
fingerprint and exact expiry with timezone. Keep provider credentials, SSH
passwords, key files, passphrases and verification codes out of chat.
If you already have working SSH agent access, skip the key setup.

For a new password-based VM, run this once in your laptop terminal. Replace
both placeholders. Verify the fingerprint through the provider before
accepting the host key. Enter the password only at the SSH prompt.

```bash
bash server/connect.sh USER@HOST 22
```

This creates or reuses a dedicated key in `~/.ssh/rq11_4090`, adds it to
your current SSH agent for 12 hours and installs the public key on the VM.
It does not change the provider account. A client sharing this agent can
use the key while unlocked. To reload it use `ssh-add -t 12h ~/.ssh/rq11_4090`.
To unload it use `ssh-add -d ~/.ssh/rq11_4090`. Unloading does not revoke
the public key on the VM. Remove the matching line from authorized_keys
when finished if the VM will remain active. Keep an alternative login.

Once SSH works, give the operator the SSH destination, port and rental
expiry only. The operator must have access to the same agent and network.
Privileged prompts may need your input locally.

## Live monitoring

After upload, run this in another laptop terminal, substituting your
actual destination, port and expiration. Omit the last argument to hide
the countdown.

```bash
bash server/watch.sh USER@HOST 22 YYYY-MM-DDTHH:MM+03:30
```

The display refreshes every 30 seconds. Ctrl+C closes the display only.
Use `python3 -m server.monitor` in the VM project directory for a snapshot.
The monitor uses SSH without a web port. For live logs on the VM run
`tmux attach -r -t rq11` in a separate SSH session. Detach with Ctrl+B then D.
Full logs stay in `logs/`. The latest step may pass while later steps are
pending. An interrupted or failed step needs investigation. The monitor
estimates remaining generation time from saved records, excluding setup,
interruptions, downloads and scoring. Counts are provisional until verified.
A server archive still needs to be downloaded and checked on the laptop.
Expiry is supplied manually. The monitor neither polls billing nor renews
the rental. It displays warnings only while open.

## Connect and upload

On the **laptop**, replace the destination and port with the issued values.
Verify the host key with the provider. Keep these variables for downloading.

```bash
dest='USERNAME@HOST'
port=22
bash server/upload.sh "$dest" "$port"
ssh -p "$port" "$dest"
```

The upload script creates a fresh `~/rq11-4090` and checks the package.
If that directory exists it stops to protect previous runs. To reconnect,
use SSH alone. On the **VM**, install any missing OS prerequisites.

```bash
nvidia-smi
sudo apt-get update
sudo apt-get install -y python3.12-venv tmux curl rsync ca-certificates
```

If logged in as root omit sudo. Contact support if nvidia-smi fails.
For staged files only, run the following in a second **laptop** terminal
with the same dest and port. Repeat to resume an interrupted transfer.

```bash
rsync -avP -e "ssh -p $port" dist/assets/ "$dest:rq11-4090/assets/"
```

## Run on the VM

Start inside tmux. Detach with Ctrl+B then D. Reconnect with
`tmux attach -t rq11` after SSH login. Check `logs/` if a step stops.

```bash
cd ~/rq11-4090
tmux new -s rq11
```

Inside tmux run the following. Setup uses a private venv, pinned PyTorch
2.7.1 and the project dependencies. It records versions, checks CUDA FP16,
tests a tiny CPU model, verifies the model files and reproduces token counts.
Docker evaluation stays on the laptop. Retry setup after a failed download.
Once setup passes, the inference steps use offline mode.

```bash
bash server/run.sh setup && bash server/run.sh screen
```

The screen checks APPS 4727 P_T_CC at 1,903 + 1,024 tokens and then tests
sizes 1, 2 and 4 at 128 output tokens on 16 prompts. Inspect
`runs/screen/benchmark.json`. Choose a completed size with empty
`changed_responses` and `changed_blocks` and good throughput. Use **1**
for the conservative baseline. For example, if 2 passed, run

```bash
size=2
bash server/run.sh length "$size"
```

Check `runs/length-2/benchmark.json` (adjust for your size). The candidate
must complete at 1,024 tokens with no differences from size 1. If it fails,
set `size=1` and rerun the length command. A clean sample cannot guarantee
agreement across all 2,350 prompts. For runtime, multiply the selected
trial's seconds by 2,350 / 16 and divide by 3,600 for hours.

## Generate and save

Use the **same size** throughout one run. The first command generates ten
batches starting with the longest prompts and saves a backup. The second
continues from those records. Both check the benchmark reports first.

```bash
bash server/run.sh start "$size"
bash server/run.sh full "$size"
```

After a disconnect, check tmux before launching another process. If interrupted,
resume with `bash server/run.sh full 2` (replace 2 with the original size).
If the ten-batch trial runs out of memory, back it up and move `runs/full`
to a new unused directory outside `runs` before testing a smaller size.
Do not mix outputs from different sizes, environments or revisions.

From a second VM shell you can count completed requests with
`find ~/rq11-4090/runs/full/responses -name '*.json' | wc -l`.
The full command verifies 2,350 responses and creates a timestamped results
archive and checksum. Use `bash server/run.sh backup` for a partial archive
when generation is stopped. Archives contain all run manifests, benchmark
reports, environment records and raw outputs. Save the original project
package as well. For a live checkpoint copy use rsync on the laptop.

```bash
mkdir -p runs/4090-live
rsync -avP --exclude='*.tmp' -e "ssh -p $port" "$dest:rq11-4090/runs/" runs/4090-live/
```

## Verify locally before the rental expires

On the **laptop** use the final filename printed by the VM. Run from the
repository root. Preserve the partial backups separately.

```bash
file='rq11-results-REPLACE-WITH-TIMESTAMP.tar.gz'
mkdir -p runs/downloads
scp -P "$port" "$dest:rq11-4090/$file" "$dest:rq11-4090/$file.sha256" runs/downloads/
(cd runs/downloads && sha256sum -c "$file.sha256") &&
  mkdir runs/4090-final &&
  tar -xzf "runs/downloads/$file" -C runs/4090-final &&
  python3 -c 'from pathlib import Path; from rq11 import score; print(len(score.responses(Path("runs/4090-final/runs/full"), False)), "verified responses")'
```

Expect 2,350. Keep another private copy. Release the VM through the provider
when ready. Later, on a machine with Docker, use the project's isolated
evaluator and inspect `comparison.csv` in the full run folder.

```bash
docker build -t rq11-evaluator:local evaluator
RQ11_DOCKER=1 python3 -m unittest discover -s tests
python3 -m rq11.score --run runs/4090-final/runs/full
```

## Graphical dashboard

Open `server/dashboard.html` directly on the laptop to explore simulated data
offline. Use the Simulation menu to try a stall, failure, low remaining rental
time or completion. Alternatively run `python3 -m server.dashboard` and open
http://127.0.0.1:8765/ in a browser. Pause view freezes only the display.

After uploading the latest package, start the SSH version on the laptop
with the actual expiry. Choose a different local port if the demo is running.

```bash
python3 -m server.dashboard --ssh USER@HOST --port 22 --listen 8766 --until YYYY-MM-DDTHH:MM+03:30
```

Open http://127.0.0.1:8766/ and check for **SSH monitor**. Verify your
host key and unlock your SSH key first. The server binds to loopback only.
It polls every 30 seconds, retaining about one hour of measurements in
memory while running. The charts start empty. Throughput uses new output
tokens divided by their recorded generation time between samples. Time
remaining extrapolates the mean per response and excludes setup and transfer.
Only selected progress lines appear in the activity log. No raw completions
or full installer logs are sent to the browser. A listed server archive
still needs to be downloaded and verified. Disconnect warnings preserve
the last readings. Ctrl+C in the dashboard terminal stops monitoring only.

Run `node tests/dashboard.mjs` on a laptop with Node 22+ and Google Chrome
to exercise the offline page, mocked SSH responses and narrow layouts.
Preview images are written under `dist/`.

## Three-batch experiment on the rented VM

The December 18 run uses the same FP16 model, 1,024-token limit, ordered inputs
and fixed batch membership across restarts. Batch 4 runs first. After a successful
full run and verification, the queue moves its directory to `runs/batch-4`,
repeats for `runs/batch-2`, and restores the 13 saved batch-1 responses
from `runs/paused-batch1` to `runs/full`. Batch 1 finishes in `runs/full`.
The original per-run checks still apply. The comparison allows exactly the
observed 1,024-token changes in both responses and extracted blocks for the
two larger sizes. The screening results must remain unchanged.
The queue runs in `rq11-queue`, with output in `logs/sequence.log`.
Check `runs/sequence.json` for the terminal state. If interrupted, inspect
the error first. The same command resumes the current batch without mixing
manifests. Only start this after the initial ten-batch trial and while a full
generation is running or when no other generator is running.

```bash
python3 -u -m server.sequence
```

Scoring uses an independent CPU process in `rq11-score`, outside the inference
environment. The December 18 setup uses wasmtime 51.0.0 in `.eval` and the
hash-checked pilot CPython WASI binary `python.wasm` in the project root.
These are separate from the private upload archive. Keep the two environments
and versions unchanged when resuming.

```bash
nice -n 10 .eval/bin/python -u -m rq11.compare_batches
```

Each assertion group and whole suite is run separately in a fresh guest with
no preopened files, network access or inherited environment. All 470 canonical
setups must pass. NumPy is unavailable in this evaluator. Mentions in extracted
blocks are counted for review. WASI behavior and runtime limits may affect results.
The signed differences use the paper's published, rounded values. Test accuracy
pools assertion groups. Task accuracy counts fully passing suites. Each MAE is
the unweighted mean of the 15 absolute differences for that level. All three
pairings use matched task IDs and conditions, with signed differences A minus B.
Benchmark change counts are diagnostic only. The final comparison uses full runs.

Follow `logs/compare.log` and `comparison/progress.json` while scoring.
After validation of all 7,050 files, retrieve `rq11-comparisons.tar.gz` and
its SHA-256 sidecar plus the final `rq11-results-*.tar.gz` and checksum.
The comparisons archive contains `comparison/report.md`, `summary.csv`,
`paper.csv`, `pairs.csv`, `overall.csv` and the per-response scores. The
results archive contains the raw outputs and manifests. Keep both private.

While the laptop stays online with working SSH access, the optional one-shot
collector waits for the final scoring archive for up to 60 hours. It checks
every five minutes, verifies both private archives and copies only the
aggregate report files from the comparison archive into
`runs/4090-comparison/`. Re-run after shutdown with a working SSH session.

```bash
python3 -m server.collect USER@HOST --port 22 --wait
```

With a pre-existing OpenSSH master add `--control dist/session/ssh`.

## Per-batch delivery

The separate VM process `python3 -m server.batch_reports` in tmux session
`rq11-reports` watches for the verified batch directories every 20 seconds.
It publishes `exports/batch-N/responses.tar.gz` after generation, then
`evaluation.tar.gz` when all 2,350 independently scored files match the
original response hashes. Each archive has a SHA-256 sidecar. Scoring uses
the existing `rq11-score` process and requires no second execution of tests.
See `logs/reports.log` for publication status.

On the laptop, `rq11-collect-batches.service` is a temporary user service.
It polls every 30 seconds for up to 60 hours, exiting once all six archives
have been verified. In `runs/4090-comparison/batch-N/`, open `report.md`
for the 15 Table 4 cells and `paper.csv` for counts, timeouts and deltas.
Keep the raw responses and detailed scores private. To resume after a reboot,
reconnect SSH and start the collector from the repository root with the
working destination and optional control socket.

```bash
python3 -m server.collect_batches USER@HOST --control dist/session/ssh
```

### Optional Wi-Fi access

By default the dashboard only listens on loopback. On trusted Wi-Fi, find the
laptop's current address and prefix with `ip -br -4 addr`. Add the exact value
to the dashboard command, for example `--listen 8766 --lan 172.20.10.2/28`.
Open `http://172.20.10.2:8766/` from devices on that subnet. Localhost keeps
working. Anyone on the permitted subnet can read the monitoring data over
unencrypted HTTP. No password is required. Do not forward the port.
The laptop must stay awake with SSH connected. Restart with the new address
if DHCP or networks change. For the temporary user service, stop with
`systemctl --user stop rq11-dashboard`. This leaves the GPU job running.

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

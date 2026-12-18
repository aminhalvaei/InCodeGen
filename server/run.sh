#!/usr/bin/env bash
# Run from the extracted archive on the rented Ubuntu machine.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
step=${1:-help}
size=${2:-1}
case "$step" in
  setup|screen|verify|backup|check) ;;
  length|start|full) [[ $size =~ ^(1|2|4)$ ]] || { echo "Use size 1, 2 or 4"; exit 2; } ;;
  *) echo "Use check, setup, screen, length SIZE, start SIZE, full SIZE, verify or backup"; exit 2 ;;
esac
[[ -f SHA256SUMS ]] || { echo "Run inside the extracted rq11-4090 archive."; exit 1; }
exec 9>.run.lock
flock -n 9 || { echo "Another step is running. Check tmux and logs."; exit 1; }
mkdir -p logs runs
start=$(date +%s)
log="logs/$(date -u +%Y%m%dT%H%M%SZ)-$step.log"
save_status() {
    printf '%s %s %s %s\n' "$step" "$start" "$1" "$log" > logs/status.tmp
    mv logs/status.tmp logs/status
}
finish() {
    local rc=$?
    if (( rc == 0 )); then save_status passed; else save_status "FAILED(exit=$rc)"; fi
}
trap finish EXIT
save_status running
exec > >(tee -a "$log" 9>&-) 2>&1
sha256sum --quiet -c SHA256SUMS
export PYTHONUNBUFFERED=1 HF_HUB_CACHE="$PWD/assets/hub" HF_HUB_OFFLINE=1
export TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=2
py=.venv/bin/python
backup() {
    local file="rq11-results-$(date -u +%Y%m%dT%H%M%SZ).tar.gz"
    tar -czf "$file" runs SHA256SUMS BASE_COMMIT
    sha256sum "$file" > "$file.sha256"
    echo "Download $file and $file.sha256 before expiry."
}
case "$step" in
  check)
    python3 -m server.check data
    python3 -m unittest discover -s tests
    ;;
  setup)
    python3.12 -m server.check data
    nvidia-smi
    if [[ ! -x $py ]]; then python3.12 -m venv .venv; fi
    if [[ -f assets/wheels.sha256 ]]; then
        (cd assets && sha256sum --quiet -c wheels.sha256)
        "$py" -m pip install --no-index --find-links assets/wheels -r server/requirements.txt
    else
        "$py" -m pip install --only-binary=:all: --timeout 120 --retries 8 -r server/requirements.txt
    fi
    "$py" -m pip check
    "$py" -m server.check gpu
    "$py" -m pip freeze > runs/packages.txt
    nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv > runs/gpu.csv
    RQ11_TORCH=1 "$py" -m unittest discover -s tests
    "$py" -m server.model --hub "$HF_HUB_CACHE"
    "$py" -m server.check tokens
    echo "Setup complete. Inference uses only local files."
    ;;
  screen)
    "$py" -m server.check gpu
    if ! compgen -G 'runs/capacity/responses/*.json' >/dev/null; then
        "$py" -m rq11.batch generate --run runs/capacity --batch-size 1 --batches 1
    fi
    "$py" -m server.check capacity
    "$py" -m rq11.batch benchmark --sizes 2 4 --tokens 128 --run runs/screen
    "$py" -m server.check screen 1
    ;;
  length)
    "$py" -m server.check screen "$size"
    "$py" -m rq11.batch benchmark --sizes "$size" --tokens 1024 --run "runs/length-$size"
    "$py" -m server.check length "$size"
    ;;
  start|full)
    "$py" -m server.check full "$size"
    options=()
    if [[ $step == start ]]; then options=(--batches 10); fi
    "$py" -m rq11.batch generate --run runs/full --batch-size "$size" "${options[@]}"
    if [[ $step == full ]]; then "$py" -m server.check verify; fi
    backup
    ;;
  verify) python3 -m server.check verify ;;
  backup) backup ;;
esac

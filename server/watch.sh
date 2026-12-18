#!/usr/bin/env bash
# Open a read-only monitor over SSH. Ctrl+C only closes the monitor.
set -euo pipefail
dest=${1:?Usage: bash server/watch.sh USER@HOST PORT [EXPIRY]}
port=${2:-22}
expiry=${3:-}
[[ $dest != -* && $port =~ ^[0-9]+$ ]] || exit 2
cmd='cd ~/rq11-4090 && python3 -m server.monitor --watch'
if [[ -n $expiry ]]; then
    [[ $expiry =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(:[0-9]{2})?([+-][0-9]{2}:[0-9]{2}|Z)$ ]] || {
        echo 'Use YYYY-MM-DDTHH:MM+03:30 with the actual timezone offset.' >&2; exit 2;
    }
    cmd+=" --until $expiry"
fi
ssh -t -o ForwardAgent=no -o StrictHostKeyChecking=yes -o ServerAliveInterval=30 -p "$port" "$dest" "$cmd"

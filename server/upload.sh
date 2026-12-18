#!/usr/bin/env bash
# Usage: bash server/upload.sh user@host [ssh-port]
set -euo pipefail
cd "$(dirname "$0")/../dist"
dest=${1:?Supply user@host}
port=${2:-22}
[[ $port =~ ^[0-9]+$ && $dest != -* ]] || exit 2
sha256sum -c rq11-4090.tar.gz.sha256
scp -P "$port" rq11-4090.tar.gz rq11-4090.tar.gz.sha256 "$dest:"
ssh -p "$port" "$dest" 'set -e; umask 077; sha256sum -c rq11-4090.tar.gz.sha256; mkdir rq11-4090; tar -xzf rq11-4090.tar.gz; cd rq11-4090; bash server/run.sh check'
echo "Project uploaded. For optional staged assets follow server/README.md."

#!/usr/bin/env bash
# Run interactively on the laptop, once the VM is available.
set -euo pipefail
umask 077
dest=${1:?Usage: bash server/connect.sh USER@HOST PORT}
port=${2:-22}
[[ $dest =~ ^[a-zA-Z0-9_][a-zA-Z0-9_.-]*@[a-zA-Z0-9][a-zA-Z0-9.-]*$ && $port =~ ^[0-9]{1,5}$ ]] || exit 2
[[ -S ${SSH_AUTH_SOCK:-} ]] || { echo "Start your desktop SSH agent and retry."; exit 1; }
key="$HOME/.ssh/rq11_4090"
mkdir -p "$HOME/.ssh"
if [[ ! -e $key && ! -e $key.pub ]]; then
    echo "Choose a passphrase for the rental key. Keep it on this laptop."
    ssh-keygen -t ed25519 -C rq11-4090 -f "$key"
fi
[[ -f $key && -f $key.pub ]] || { echo "Incomplete key pair. Check $key"; exit 1; }
ssh-add -t 12h "$key"
echo "Check the host fingerprint with the provider before accepting. Enter the VM password only at the SSH prompt."
ssh-copy-id -i "$key.pub" -p "$port" -o ForwardAgent=no -o IdentitiesOnly=yes "$dest"
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -o ForwardAgent=no -o IdentitiesOnly=yes \
    -i "$key" -p "$port" "$dest" 'echo "SSH ready"; hostname; nvidia-smi -L'

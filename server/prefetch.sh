#!/usr/bin/env bash
# Optional large downloads on Linux before the rental.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
py=${PYTHON:-dist/py/cpython-3.12-linux-x86_64-gnu/bin/python3}
[[ -x $py ]] || py=python3.12
case ${1:-all} in
  wheels|all)
    "$py" -c 'import sys, platform; assert sys.version_info[:2] == (3,12) and platform.machine()=="x86_64" and sys.platform=="linux"'
    mkdir -p dist/assets/wheels
    platforms=()
    for minor in {39..17}; do platforms+=(--platform "manylinux_2_${minor}_x86_64"); done
    "$py" -m pip download --only-binary=:all: "${platforms[@]}" --platform manylinux2014_x86_64 \
      --platform manylinux2010_x86_64 --platform manylinux1_x86_64 --platform linux_x86_64 \
      --timeout 120 --retries 8 -r server/requirements.txt -d dist/assets/wheels
    "$py" -m pip install --dry-run --target dist/check-target --ignore-installed --no-index --find-links dist/assets/wheels -r server/requirements.txt
    (cd dist/assets && sha256sum wheels/*.whl > wheels.sha256)
    ;;
  model) ;;
  *) echo "Use all, wheels or model" >&2; exit 2 ;;
esac
if [[ ${1:-all} != wheels ]]; then
    python3 -m server.model --hub dist/assets/hub
fi

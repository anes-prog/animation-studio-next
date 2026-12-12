#!/usr/bin/env bash
# Explicit setup. Caller supplies trusted Python, uv and wheel; no sudo.
set -euo pipefail
if [[ $# -ne 4 ]]; then
  echo "Usage: bootstrap.sh PYTHON UV WHEEL OWNED_ROOT" >&2
  exit 2
fi
repo="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
"$1" -I -m animation_studio.runtime.setup --profile math-2d --profile-dir "$repo/profiles/math-2d" --root "$4" --uv "$2" --wheel "$3"

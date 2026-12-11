#!/bin/bash
set -euo pipefail
ROOT=$(cd -- "$(dirname -- "$0")/../.." && pwd)
RUNTIME=${UCASTING_RUNTIME:-$ROOT/.runtime}
UV=${UV:-$(command -v uv || true)}
[[ -x "$UV" ]] || { echo 'uv est requis.'; exit 1; }
export UV_PYTHON_INSTALL_DIR="$RUNTIME/python"
# Recreate only the managed venv if a folder rename left its interpreter symlink broken.
[[ -x "$RUNTIME/ui-venv/bin/python" ]] || "$UV" venv --clear --python 3.12 "$RUNTIME/ui-venv"
"$UV" pip sync --python "$RUNTIME/ui-venv/bin/python" "$ROOT/linux/ui-requirements.lock"

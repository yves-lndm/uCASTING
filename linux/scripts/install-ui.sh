#!/bin/bash
set -euo pipefail
ROOT=$(cd -- "$(dirname -- "$0")/../.." && pwd)
RUNTIME=${UCASTING_RUNTIME:-$ROOT/.runtime}
UV=${UV:-$(command -v uv || true)}
[[ -x "$UV" ]] || { echo 'uv est requis.'; exit 1; }
export UV_PYTHON_INSTALL_DIR="$RUNTIME/python"
[[ -x "$RUNTIME/ui-venv/bin/python" ]] || "$UV" venv --python 3.12 "$RUNTIME/ui-venv"
"$UV" pip sync --python "$RUNTIME/ui-venv/bin/python" "$ROOT/linux/ui-requirements.lock"

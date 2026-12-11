#!/bin/bash
set -euo pipefail
ROOT=$(cd -- "$(dirname -- "$0")/../.." && pwd)
RUNTIME=${UCASTING_RUNTIME:-$ROOT/.runtime}
UV=${UV:-$(command -v uv || true)}
[[ -x "$UV" ]] || { echo 'uv est requis (https://docs.astral.sh/uv/).'; exit 1; }
export UV_PYTHON_INSTALL_DIR="$RUNTIME/python"
# Recreate only the managed venv if a folder rename left its interpreter symlink broken.
[[ -x "$RUNTIME/venv/bin/python" ]] || "$UV" venv --clear --python 3.12 "$RUNTIME/venv"
"$UV" pip sync --python "$RUNTIME/venv/bin/python" --index-strategy unsafe-best-match --extra-index-url https://download.pytorch.org/whl/cu128 "$ROOT/linux/requirements.lock"
echo "Moteur installé dans $RUNTIME (modèles téléchargés au premier usage)."

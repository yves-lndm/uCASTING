#!/bin/bash
# Each locked add-on has its own environment; older releases keep their interpreter.
set -euo pipefail
ROOT=$(cd -- "$(dirname -- "$0")/../.." && pwd)
RUNTIME=${UCASTING_RUNTIME:-$ROOT/.runtime}
UV=${UV:-$(command -v uv || true)}
[[ -x "$UV" ]] || UV="$HOME/.local/bin/uv"
[[ -x "$UV" ]] || { echo 'uv est requis.'; exit 1; }
FINGERPRINT=$(sha256sum "$ROOT/linux/emotion-requirements.lock" | cut -d' ' -f1)
ENVIRONMENT="$RUNTIME/emotion-envs/$FINGERPRINT"
export UV_PYTHON_INSTALL_DIR="$RUNTIME/python"
[[ -x "$ENVIRONMENT/bin/python" ]] || "$UV" venv --clear --python 3.12 "$ENVIRONMENT"
"$UV" pip sync --python "$ENVIRONMENT/bin/python" --index-strategy unsafe-best-match --extra-index-url https://download.pytorch.org/whl/cu128 "$ROOT/linux/emotion-requirements.lock"
printf '%s\n' "$FINGERPRINT" > "$ENVIRONMENT/requirements.sha256"
echo "Moteur expressif privé prêt : $ENVIRONMENT"

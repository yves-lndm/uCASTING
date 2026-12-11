#!/bin/bash
set -euo pipefail
ROOT=$(cd -- "$(dirname -- "$0")/../.." && pwd)
RUNTIME=${UCASTING_RUNTIME:-$ROOT/.runtime}
KEY=${1:?chatterbox, omnivoice or sfx required}
case "$KEY" in chatterbox|omnivoice|sfx) ;; *) echo 'Unknown add-on'; exit 1 ;; esac
UV=${UV:-$(command -v uv || true)}
[[ -x "$UV" ]] || { echo 'uv est requis.'; exit 1; }
FINGERPRINT=$(sha256sum "$ROOT/linux/$KEY-requirements.lock" | cut -d' ' -f1)
ENVIRONMENT="$RUNTIME/$KEY-envs/$FINGERPRINT"
export UV_PYTHON_INSTALL_DIR="$RUNTIME/python"
[[ -x "$ENVIRONMENT/bin/python" ]] || "$UV" venv --clear --python 3.12 "$ENVIRONMENT"
"$UV" pip sync --python "$ENVIRONMENT/bin/python" --index-strategy unsafe-best-match --extra-index-url https://download.pytorch.org/whl/cu128 "$ROOT/linux/$KEY-requirements.lock"
printf '%s\n' "$FINGERPRINT" > "$ENVIRONMENT/requirements.sha256"

if [[ "$KEY" == chatterbox ]]; then
    "$RUNTIME/venv/bin/python" "$ROOT/linux/scripts/prepare-addon-assets.py"
fi

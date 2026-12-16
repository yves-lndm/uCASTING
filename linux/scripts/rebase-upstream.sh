#!/bin/bash
# Operates only on a fresh disposable clone, supplied by the workflow.
set -euo pipefail
TAG=${1:?upstream stable tag required}
[[ "$TAG" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || exit 1
[[ -z $(git status --porcelain) ]] || { echo 'Clean checkout required'; exit 1; }
git remote get-url upstream >/dev/null 2>&1 || git remote add upstream https://github.com/starbudweiser/mCASTING.git
git fetch upstream "refs/tags/$TAG:refs/tags/$TAG"
# Conflicts are fatal. Never choose an automatic ours/theirs resolution.
git -c user.name=mcasting-builder -c user.email=builder@localhost merge --no-commit --no-ff "$TAG"
python3 linux/scripts/extract_catalog.py
PYTHONPATH=linux python3 -m unittest discover -s linux/tests -v
# Changes to unported Swift behavior require a maintainer review before a release.
# Emit the full upstream diff as a build artifact for that review.
git diff HEAD -- Sources > upstream-review.diff
python3 - "$TAG" <<'PY'
import json,re,subprocess,sys
from pathlib import Path
p=Path('linux/upstream.json'); d=json.loads(p.read_text()); d.update(tag=sys.argv[1],commit=subprocess.check_output(['git','rev-parse',sys.argv[1]+'^{commit}'],text=True).strip(),linux_version=sys.argv[1][1:]+'-linux.1');p.write_text(json.dumps(d,indent=2)+'\n')
r=Path('linux/README.md')
text, count = re.subn(r'^Version \*\*.*?\(`[0-9a-f]{40}`\)',
                      f"Version **{d['linux_version']}**, issue du tag officiel **{d['tag']}** (`{d['commit']}`)",
                      r.read_text(), flags=re.MULTILINE)
if count != 1: raise SystemExit('Review Ubuntu version header in linux/README.md')
r.write_text(text)
PY

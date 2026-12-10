#!/usr/bin/env python3
"""Read-only stable release detection. Does not publish or push."""
import json
import urllib.request
from pathlib import Path
root=Path(__file__).resolve().parents[2]
base=json.loads((root/'linux/upstream.json').read_text())
req=urllib.request.Request('https://api.github.com/repos/starbudweiser/mCASTING/releases/latest',headers={'User-Agent':'mCASTING-Linux'})
with urllib.request.urlopen(req,timeout=30) as f:latest=json.load(f)
if latest['draft'] or latest['prerelease']:raise SystemExit('Stable release required')
print(json.dumps(dict(current=base['tag'],latest=latest['tag_name'],update_available=base['tag']!=latest['tag_name']),indent=2))

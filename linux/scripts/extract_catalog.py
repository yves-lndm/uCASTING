#!/usr/bin/env python3
"""Extract upstream constants; fail loudly if the Swift structure changes."""
import json
import re
from pathlib import Path
root = Path(__file__).resolve().parents[2]
src = (root / 'Sources/Core/Catalog.swift').read_text()
out = {}
for name in ['manNames', 'womanNames', 'childNames', 'pitches', 'tones', 'animals', 'creatures', 'critterTones']:
    match = re.search(r'static let ' + name + r' = \[(.*?)\]', src, re.S)
    if not match:
        raise ValueError(f'Upstream catalog changed: {name}')
    out[name] = re.findall(r'"([^"]*)"', match[1])
out['ages'] = re.findall(r'\.init\(age: "([^"]*)", desc: "([^"]*)"\)', src)
langs = (root / 'Sources/Core/Languages.swift').read_text()
out['languages'] = {code: {'native': native, 'english': english, 'samples': [s1, s2]}
    for code, native, english, s1, s2 in re.findall(
        r'"(\w+)": \.init\(native: "([^"]*)", english: "([^"]*)", samples: \[\s*"([^"]*)",\s*"([^"]*)"\]\)', langs)}
assert len(out['ages']) == 4 and len(out['languages']) >= 10
(root / 'linux/ucasting/catalog_data.json').write_text(json.dumps(out, ensure_ascii=False, indent=2)+'\n')

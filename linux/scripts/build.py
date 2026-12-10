#!/usr/bin/env python3
"""Deterministic source bundle; contains no model, user data or third-party audio."""
import argparse
import hashlib
import io
import json
import tarfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]

def build(output,version=None):
    info=json.loads((ROOT/'linux/upstream.json').read_text()); version=version or info['linux_version']
    if not all(c.isalnum() or c in '.-' for c in version):raise ValueError('Unsafe version')
    output=Path(output); output.mkdir(parents=True,exist_ok=True)
    archive=output/f'mcasting-{version}-linux-x86_64.tar.gz'
    files=[ROOT/'LICENSE',ROOT/'assets/icon-1024.png']
    files += [p for p in (ROOT/'linux').rglob('*') if p.is_file() and not any(x in p.parts for x in ('__pycache__','evidence')) and p.suffix!='.pyc']
    # gzip mtime=0 as well as deterministic tar headers.
    import gzip
    with archive.open('wb') as raw,gzip.GzipFile(filename='',mode='wb',fileobj=raw,mtime=0) as zipped,tarfile.open(fileobj=zipped,mode='w') as tar:
        for path in sorted(files):
            rel=str(path.relative_to(ROOT)); data=path.read_bytes()
            t=tarfile.TarInfo(rel); t.size=len(data); t.mtime=0; t.uid=t.gid=0; t.uname=t.gname=''; t.mode=0o755 if path.stat().st_mode&0o111 else 0o644
            tar.addfile(t,io.BytesIO(data))
    return archive,dict(schema='mcasting-linux-update/1',version=version,upstream_tag=info['tag'],platform='linux-x86_64',runtime_lock_sha256=hashlib.sha256((ROOT/'linux/requirements.lock').read_bytes()).hexdigest(),archive=archive.name,sha256=hashlib.sha256(archive.read_bytes()).hexdigest())
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--output',default=str(ROOT/'dist')); p.add_argument('--version'); p.add_argument('--validated-report')
    a=p.parse_args(); archive,manifest=build(a.output,a.version)
    if a.validated_report:
        report=json.loads(Path(a.validated_report).read_text())
        if not (report.get('cuda',{}).get('kernel_ok') and report.get('design_audio') and report.get('clone_audio') and report.get('ui') and report.get('unit_tests')):raise SystemExit('Validation report incomplete; publication blocked')
        manifest['validation']=report
    target=archive.parent/'manifest.json'; target.write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n');print(archive)

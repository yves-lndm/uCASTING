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
    archive=output/f'ucasting-{version}-linux-x86_64.tar.gz'
    files=[ROOT/'LICENSE',ROOT/'assets/ucasting.png',ROOT/'assets/ucasting.svg']
    allowed_dirs={'ucasting','scripts','tests','automation','systemd','comfy'}
    allowed_root={'OPTIONAL_ENGINES.md','chatterbox-requirements.lock','omnivoice-requirements.lock','sfx-requirements.lock','PARITY.md','README.md','THIRD_PARTY.md','models.json','requirements.in','requirements.lock','ui-requirements.lock','emotion-requirements.lock','upstream.json','upstream-contracts.json','update-config.example.json','release-public.pem','ucasting-launch','ucasting-mcp'}
    for p in (ROOT/'linux').rglob('*'):
        rel=p.relative_to(ROOT/'linux')
        if any(x in rel.parts for x in ('__pycache__','evidence')):continue
        if p.is_symlink():raise ValueError('Publication refuses symlinks: '+str(rel))
        if not p.is_file() or p.suffix=='.pyc':continue
        if not (len(rel.parts)>1 and rel.parts[0] in allowed_dirs or str(rel) in allowed_root):raise ValueError('File outside the mCASTING package allowlist: '+str(rel))
        files.append(p)
    # gzip mtime=0 as well as deterministic tar headers.
    import gzip
    with archive.open('wb') as raw,gzip.GzipFile(filename='',mode='wb',fileobj=raw,mtime=0) as zipped,tarfile.open(fileobj=zipped,mode='w') as tar:
        for path in sorted(files):
            rel=str(path.relative_to(ROOT)); data=path.read_bytes()
            t=tarfile.TarInfo(rel); t.size=len(data); t.mtime=0; t.uid=t.gid=0; t.uname=t.gname=''; t.mode=0o755 if path.stat().st_mode&0o111 else 0o644
            tar.addfile(t,io.BytesIO(data))
    return archive,dict(schema='ucasting-linux-update/1',version=version,features=['transcription','emotion_audio','line_library','optional_speech','sfx_audio'],upstream_tag=info['tag'],platform='linux-x86_64',runtime_lock_sha256=hashlib.sha256((ROOT/'linux/requirements.lock').read_bytes()).hexdigest(),archive=archive.name,sha256=hashlib.sha256(archive.read_bytes()).hexdigest())
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--output',default=str(ROOT/'dist')); p.add_argument('--version'); p.add_argument('--validated-report')
    a=p.parse_args(); archive,manifest=build(a.output,a.version)
    if a.validated_report:
        report=json.loads(Path(a.validated_report).read_text())
        if not (report.get('cuda',{}).get('kernel_ok') and report.get('design_audio') and report.get('clone_audio') and report.get('ui') and report.get('unit_tests') and report.get('transcription') and report.get('emotion_audio') and report.get('line_library') and report.get('optional_speech') and report.get('sfx_audio')):raise SystemExit('Validation report incomplete; publication blocked')
        manifest['validation']=report
    target=archive.parent/'manifest.json'; target.write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n');print(archive)

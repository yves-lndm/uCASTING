#!/usr/bin/env python3
"""Fail closed before publishing: independent Git root, scoped paths and no credentials."""
import json
import re
import subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def run():
    def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT)
    assert Path(git('rev-parse','--show-toplevel').decode().strip()).resolve()==ROOT
    allowed_dirs={'Resources','Sources','assets','docs','maquettes','linux','.github'}
    allowed_files={'ARCHITECTURE.md','ETAT.md','Icon\r','LICENSE','README.md','build_app.sh','release.sh','.gitignore'}
    upstream=json.loads((ROOT/'linux/upstream.json').read_text())['commit']
    files=[f.decode() for f in git('ls-files','-z').split(b'\0') if f]
    forbidden=[];sensitive=[]
    patterns=[rb'gh[pousr]_[A-Za-z0-9]{20,}',rb'github_pat_[A-Za-z0-9_]{20,}',rb'AKIA[0-9A-Z]{16}',rb'hf_[A-Za-z0-9]{25,}',rb'-----BEGIN (?:OPENSSH |RSA |EC |ENCRYPTED )?PRIVATE KEY-----']
    for name in files:
        p=ROOT/name;parts=Path(name).parts
        if p.is_symlink() or not p.resolve().is_relative_to(ROOT) or parts[0] not in allowed_dirs and name not in allowed_files:forbidden.append(name)
        if parts[0]=='.github' and name!='.github/workflows/linux-release.yml':forbidden.append(name)
        if any(s in parts for s in ('.runtime','.aws','.credentials','.credentials_rsaparams','.env','.codex','.agents')):forbidden.append(name)
        if p.is_file() and any(re.search(pattern,p.read_bytes()) for pattern in patterns):sensitive.append(name)
    assert not forbidden, 'Files outside uCASTING publication scope: '+repr(forbidden)
    assert not sensitive, 'Possible credential files: '+repr(sensitive)
    changed=git('log','--format=','--name-only',upstream+'..HEAD').decode().splitlines()
    assert all(not name or Path(name).parts[0] in ('linux','assets','.github') or name in ('README.md','.gitignore') for name in changed),'Unexpected paths in port history'
    # Scan additional port-history blobs as well as the current tree. Never print matching data.
    objects=git('rev-list','--objects','HEAD','^'+upstream).splitlines()
    for line in objects:
        oid=line.split(b' ',1)[0].decode()
        if git('cat-file','-t',oid).strip()==b'blob':
            assert not any(re.search(pattern,git('cat-file','blob',oid)) for pattern in patterns),'Possible credential in a port-history object'
    import importlib.util
    spec=importlib.util.spec_from_file_location('public_text',ROOT/'linux/scripts/check-public-text.py');privacy=importlib.util.module_from_spec(spec);spec.loader.exec_module(privacy);privacy.run()
    return dict(personal_local_information=False,repository='.',tracked_files=len(files),scope='uCASTING and official mCASTING history only',symlinks=False,credentials=False,other_projects=False)
if __name__=='__main__':print(json.dumps(run(),indent=2))

#!/usr/bin/env python3
"""Reject personal home paths and the build host's name in current public text."""
import re
import socket
import subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
HOME_PATH=re.compile(rb'/(?:home|Users)/[^/\s"\'<>]+/')

def violations(data,hostname=None):
    if b'\0' in data:return []
    found=[]
    if HOME_PATH.search(data):found.append('personal-home-path')
    host=(hostname or socket.gethostname()).split('.')[0]
    if host.casefold() not in ('localhost','ubuntu','linux','runner') and len(host)>3:
        pattern=rb'(?<![\w-])'+re.escape(host.encode())+rb'(?!\w)'
        if re.search(pattern,data,re.I):found.append('local-host-name')
    return found

def run():
    files=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).split(b'\0');bad=[]
    for raw in files:
        if not raw:continue
        path=ROOT/raw.decode()
        if path.is_file() and violations(path.read_bytes()):bad.append(str(path.relative_to(ROOT)))
    if bad:raise ValueError('Personal local information in public files: '+', '.join(bad))
    return dict(public_text_checked=True,personal_home_paths=False,local_host_name=False)
if __name__=='__main__':
    import json
    print(json.dumps(run(),indent=2))

#!/usr/bin/env python3
"""Install the locally qualified application; no GitHub account or remote writes."""
import argparse
import importlib.util
import json
import os
import shlex
import tarfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]

def main():
    p=argparse.ArgumentParser();p.add_argument('--prefix',default=str(Path.home()/'.local/share/ucasting'));p.add_argument('--runtime',default=str(ROOT/'.runtime'));p.add_argument('--launchers-only',action='store_true');a=p.parse_args()
    spec=importlib.util.spec_from_file_location('builder',ROOT/'linux/scripts/build.py');builder=importlib.util.module_from_spec(spec);spec.loader.exec_module(builder)
    prefix=Path(a.prefix).resolve(); app=prefix/'app';app.mkdir(parents=True,exist_ok=True)
    if not a.launchers_only:
        archive,manifest=builder.build(ROOT/'dist');version=manifest['version'];target=app/'releases'/version
        if target.exists():raise SystemExit('Version déjà installée ; inspecter avant de remplacer : '+str(target))
        target.mkdir(parents=True)
        with tarfile.open(archive) as tar:tar.extractall(target,filter='data')
        validation=ROOT/'linux/evidence/validation.json'
        if validation.exists():manifest['validation']=json.loads(validation.read_text())
        (target/'installed.json').write_text(json.dumps({**manifest,'local_install':True},indent=2)+'\n')
        current=app/'current'
        if current.exists():
            prev=app/'previous';prev.unlink(missing_ok=True);prev.symlink_to(os.readlink(current))
        temporary=app/'.current.new';temporary.symlink_to(Path('releases')/version);temporary.replace(current)
    else:
        current=app/'current'
        if not (current/'installed.json').is_file():raise SystemExit('Installer et vérifier une version avant de créer les lanceurs.')
    runtime=Path(a.runtime).resolve()
    bindir=Path.home()/'.local/bin';bindir.mkdir(parents=True,exist_ok=True)
    for name, entry, legacy in [('ucasting','ucasting-launch','mcasting-launch'),('ucasting-mcp','ucasting-mcp','mcasting-mcp')]:
        launcher=bindir/name
        script='#!/bin/sh\nexport UCASTING_RUNTIME='+shlex.quote(str(runtime))+'\nexport UCASTING_DATA='+shlex.quote(str(prefix))+'\nexport MCASTING_RUNTIME="$UCASTING_RUNTIME"\nexport MCASTING_DATA="$UCASTING_DATA"\n'
        script+='if [ -x '+shlex.quote(str(current/'linux'/entry))+' ]; then exec '+shlex.quote(str(current/'linux'/entry))+' "$@"; fi\n'
        script+='exec '+shlex.quote(str(current/'linux'/legacy))+' "$@"\n'
        launcher.write_text(script);launcher.chmod(0o755)
    launcher=bindir/'ucasting'
    # Compatibility aliases contain no data and keep existing local MCP registrations valid.
    for old,new in [('mcasting','ucasting'),('mcasting-mcp','ucasting-mcp')]:
        alias=bindir/old;alias.write_text('#!/bin/sh\nexec '+shlex.quote(str(bindir/new))+' "$@"\n');alias.chmod(0o755)
    apps=Path.home()/'.local/share/applications';apps.mkdir(parents=True,exist_ok=True)
    (apps/'ucasting.desktop').write_text('[Desktop Entry]\nType=Application\nName=uCASTING\nComment=Casting vocal local\nExec="'+str(launcher)+'"\nIcon='+str(current/'assets/ucasting.png')+'\nTerminal=false\nCategories=AudioVideo;Audio;\nStartupNotify=true\n')
    config=Path.home()/'.config/ucasting';config.mkdir(parents=True,exist_ok=True)
    if not (config/'update.json').exists():
        (config/'update.json').write_text(json.dumps(dict(enabled=False,repository=None,public_key=str(config/'release-public.pem'),install_root=str(app)),indent=2)+'\n')
    print(json.dumps(dict(launcher=str(launcher),application=str(current),runtime=str(runtime),updates='configured_separately_after_signed_release_verification'),indent=2))
if __name__=='__main__':main()

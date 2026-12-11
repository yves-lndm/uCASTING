#!/usr/bin/env python3
"""Install signed, validated Linux bundles with atomic activation and rollback."""
import argparse
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request
from pathlib import Path

def pointer(root,name,target):
    temp=root/('.'+name+'.new'); temp.unlink(missing_ok=True); temp.symlink_to(target); temp.replace(root/name)

def version_key(v):
    match=re.fullmatch(r'(\d+)\.(\d+)\.(\d+)-linux\.(\d+)',v)
    if not match:raise ValueError('Unsupported stable version')
    return tuple(map(int,match.groups()))

def install(root,manifest_path,signature,archive,key):
    root=Path(root); root.mkdir(parents=True,exist_ok=True)
    with (root/'update.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        subprocess.run(['openssl','pkeyutl','-verify','-pubin','-inkey',str(key),'-rawin','-in',str(manifest_path),'-sigfile',str(signature)],check=True,capture_output=True)
        m=json.loads(Path(manifest_path).read_text()); version=m['version']; incoming=version_key(version)
        if m.get('schema')!='ucasting-linux-update/1' or m.get('platform')!='linux-x86_64':raise ValueError('Wrong manifest format/platform')
        report=m.get('validation',{})
        if not all(report.get(k) for k in ('unit_tests','ui','design_audio','clone_audio')) or not report.get('cuda',{}).get('kernel_ok'):raise ValueError('Unvalidated release')
        if any(not report.get(feature) for feature in m.get('features',[])):raise ValueError('Missing feature qualification')
        current=root/'current'; releases=root/'releases'; releases.mkdir(exist_ok=True)
        if current.exists():
            old=json.loads((current/'installed.json').read_text())
            if incoming<=version_key(old['version']):return False
        if hashlib.sha256(Path(archive).read_bytes()).hexdigest()!=m['sha256']:raise ValueError('Archive checksum mismatch')
        final=releases/version
        if final.exists():raise ValueError('Version directory already exists; inspect before retrying')
        with tempfile.TemporaryDirectory(prefix='.stage-',dir=releases) as tmp:
            stage=Path(tmp)
            with tarfile.open(archive) as tar:
                for member in tar.getmembers():
                    path=Path(member.name)
                    if path.is_absolute() or '..' in path.parts or not (member.isfile() or member.isdir()):raise ValueError('Unsafe archive')
                tar.extractall(stage,filter='data')
            if not (stage/'linux/ucasting-launch').is_file():raise ValueError('Missing launcher')
            # Run shipped behavioral tests before changing the active version.
            env=os.environ.copy(); env['PYTHONPATH']=str(stage/'linux')
            subprocess.run(['/usr/bin/python3','-m','compileall','-q',str(stage/'linux')],env=env,check=True,capture_output=True,timeout=120)
            subprocess.run(['/usr/bin/python3','-m','unittest','discover','-s',str(stage/'linux/tests'),'-p','test_*.py'],env=env,check=True,capture_output=True,timeout=120)
            if hashlib.sha256((stage/'linux/requirements.lock').read_bytes()).hexdigest()!=m['runtime_lock_sha256']:raise ValueError('Runtime lock hash mismatch')
            if current.exists() and (stage/'linux/requirements.lock').read_bytes()!=(current/'linux/requirements.lock').read_bytes():raise ValueError('Runtime dependencies changed: isolated runtime upgrade and local qualification required before activation')
            if (stage/'linux/ui-requirements.lock').exists():
                if current.exists() and (current/'linux/ui-requirements.lock').exists() and (stage/'linux/ui-requirements.lock').read_bytes()!=(current/'linux/ui-requirements.lock').read_bytes():raise ValueError('UI dependencies changed: prepare and qualify a private UI environment first')
                runtime=os.environ.get('UCASTING_RUNTIME')
                if runtime:
                    ui_python=Path(runtime)/'ui-venv/bin/python'
                    env['QT_QPA_PLATFORM']='offscreen';env['UCASTING_TEST']='1';env['UCASTING_RUNTIME']=runtime
                    subprocess.run([str(ui_python),str(stage/'linux/tests/ui_smoke.py')],env=env,check=True,capture_output=True,timeout=120)
            if (stage/'linux/emotion-requirements.lock').exists() and os.environ.get('UCASTING_RUNTIME'):
                runtime=Path(os.environ['UCASTING_RUNTIME']);digest=hashlib.sha256((stage/'linux/emotion-requirements.lock').read_bytes()).hexdigest()
                interpreter=runtime/'emotion-envs'/digest/'bin/python'
                if not interpreter.is_file():
                    # Versioned add-on: provision privately, without replacing the active/base environment.
                    addon_env=os.environ.copy();addon_env['UCASTING_RUNTIME']=str(runtime)
                    subprocess.run(['/bin/bash',str(stage/'linux/scripts/install-emotion.sh')],env=addon_env,check=True,capture_output=True,timeout=1800)
                subprocess.run([str(interpreter),'-c','import torch,voxcpm; assert torch.__version__.startswith("2.10.")'],check=True,capture_output=True,timeout=120)
            (stage/'installed.json').write_text(json.dumps(m,indent=2)+'\n')
            shutil.move(stage,final)
        if current.exists():pointer(root,'previous',os.readlink(current))
        pointer(root,'current',Path('releases')/version)
        return True

def rollback(root):
    root=Path(root)
    with (root/'update.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if not (root/'previous').exists():raise ValueError('No previous release')
        old=os.readlink(root/'current'); previous=os.readlink(root/'previous')
        pointer(root,'current',previous); pointer(root,'previous',old)

def fetch(url,path):
    if not url.startswith('https://github.com/') and not url.startswith('https://api.github.com/'):raise ValueError('Only GitHub HTTPS is supported')
    with urllib.request.urlopen(url,timeout=60) as response:Path(path).write_bytes(response.read())

def remote(config):
    cfg=json.loads(Path(config).read_text())
    if not cfg.get('enabled'):raise ValueError('Updates disabled pending repository/key approval')
    for field in ('public_key','install_root'):cfg[field]=str(Path(cfg[field]).expanduser())
    repo=cfg['repository']
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo):raise ValueError('Invalid repository')
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp); fetch(f'https://api.github.com/repos/{repo}/releases/latest',tmp/'release.json'); release=json.loads((tmp/'release.json').read_text())
        if release.get('draft') or release.get('prerelease'):raise ValueError('Not a stable release')
        assets={a['name']:a['browser_download_url'] for a in release['assets']}
        def asset(name):
            url=assets[name]
            if not url.startswith(f'https://github.com/{repo}/releases/download/'):raise ValueError('Unexpected asset origin')
            fetch(url,tmp/name); return tmp/name
        manifest=asset('manifest.json'); signature=asset('manifest.sig')
        # Authenticate manifest before trusting its archive name.
        subprocess.run(['openssl','pkeyutl','-verify','-pubin','-inkey',cfg['public_key'],'-rawin','-in',str(manifest),'-sigfile',str(signature)],check=True,capture_output=True)
        name=json.loads(manifest.read_text())['archive']
        if Path(name).name!=name:raise ValueError('Unsafe asset name')
        archive=asset(name); return install(cfg['install_root'],manifest,signature,archive,cfg['public_key'])

if __name__=='__main__':
    parser=argparse.ArgumentParser(); sub=parser.add_subparsers(dest='command',required=True)
    local=sub.add_parser('install-local'); local.add_argument('--root',required=True); local.add_argument('--manifest',required=True); local.add_argument('--signature',required=True); local.add_argument('--archive',required=True); local.add_argument('--key',required=True)
    rb=sub.add_parser('rollback'); rb.add_argument('--root',required=True)
    update=sub.add_parser('check'); update.add_argument('--config',required=True)
    a=parser.parse_args()
    if a.command=='install-local': print('Activated' if install(a.root,a.manifest,a.signature,a.archive,a.key) else 'Already current')
    elif a.command=='rollback':rollback(a.root); print('Rolled back')
    else:print('Activated' if remote(a.config) else 'Already current')

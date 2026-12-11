#!/usr/bin/env python3
"""Install only uCASTING's local nodes and model links; never install into Comfy's venv."""
import argparse
import json
import shutil
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'linux'))
from ucasting.backends import MODELS,snapshot
from ucasting.core import atomic_json

def install(comfy,app,runtime,models):
    comfy=Path(comfy).resolve();app=Path(app).expanduser().absolute();runtime=Path(runtime).resolve();models=Path(models).expanduser().resolve()
    if not (comfy/'folder_paths.py').is_file():raise ValueError('Dossier ComfyUI invalide')
    if not (app/'linux/scripts/bridge.py').is_file():raise ValueError('Version uCASTING sans pont ComfyUI')
    plugin=comfy/'custom_nodes/ucasting-local';plugin.mkdir(exist_ok=True)
    files=list(plugin.iterdir())
    if any(p.name not in ('__init__.py','__init__.py.previous','__pycache__','LICENSE','ucasting-voice.json','ucasting-sfx.json') for p in files):raise ValueError('Le dossier du pont contient des fichiers inconnus ; inspection requise')
    target=plugin/'__init__.py'
    if target.exists() and target.read_bytes()!=(ROOT/'linux/comfy/__init__.py').read_bytes():shutil.copyfile(target,plugin/'__init__.py.previous')
    shutil.copyfile(ROOT/'linux/comfy/__init__.py',target)
    shutil.copyfile(ROOT/'LICENSE',plugin/'LICENSE')
    for workflow in ('ucasting-voice.json','ucasting-sfx.json'):shutil.copyfile(ROOT/'linux/comfy'/workflow,plugin/workflow)
    config=Path.home()/'.config/ucasting/comfy-bridge.json'
    if config.exists():shutil.copyfile(config,config.with_suffix('.json.previous'))
    atomic_json(config,dict(app_root=str(app),runtime=str(runtime),models_root=str(models)))
    models.mkdir(parents=True,exist_ok=True);links={}
    for key in MODELS:
        source=runtime/'huggingface/hub'/('models--'+MODELS[key]['repo'].replace('/','--'))/'snapshots'/MODELS[key]['revision'];link=models/key
        if source.is_dir():
            if link.exists() or link.is_symlink():
                if not link.is_symlink() or link.resolve()!=source.resolve():raise ValueError('Chemin existant à inspecter : '+str(link))
            else:link.symlink_to(source,target_is_directory=True)
            links[key]=str(link)
    return dict(plugin=str(plugin),config=str(config),model_links=links,comfy_dependencies_changed=False,restart_required=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--comfy',required=True);p.add_argument('--app-root',default=str(ROOT));p.add_argument('--runtime',default=str(ROOT/'.runtime'));p.add_argument('--models',default=str(Path.home()/'.local/share/ucasting/shared-models'));a=p.parse_args();print(json.dumps(install(a.comfy,a.app_root,a.runtime,a.models),indent=2))

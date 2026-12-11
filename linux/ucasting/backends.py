"""Capabilities and private interpreters for optional speech backends."""
import hashlib
import json
import os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
MODELS=json.loads((ROOT/'linux/models.json').read_text())
DELIVERY_MODELS={'faithful':'base','expressive':'expressive','chatterbox':'chatterbox','omnivoice':'omnivoice','fish':'fish'}
TITLES={'chatterbox':'Chatterbox multilingue V3','omnivoice':'OmniVoice','fish':'Fish Drama 3','sfx':'Stable Audio 3 Small SFX'}
ADDONS=('chatterbox','omnivoice','sfx')

def interpreter(key):
    if key not in ADDONS:raise ValueError('Moteur privé inconnu')
    digest=hashlib.sha256((ROOT/'linux'/f'{key}-requirements.lock').read_bytes()).hexdigest()
    return Path(os.environ.get('UCASTING_RUNTIME',ROOT/'.runtime'))/(key+'-envs')/digest/'bin/python'

def snapshot(key):
    model=MODELS[key];runtime=Path(os.environ.get('UCASTING_RUNTIME',ROOT/'.runtime'))
    return runtime/'huggingface/hub'/('models--'+model['repo'].replace('/','--'))/'snapshots'/model['revision']

def require_model(key):
    path=snapshot(key);missing=[name for name in MODELS[key].get('required_files',[]) if not (path/name).is_file()]
    if missing:raise RuntimeError('Modèle incomplet : '+TITLES[key]+'. Utilisez Installer / télécharger dans Modèles.')
    return path

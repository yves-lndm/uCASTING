"""Isolated PyTorch/Qwen engine. No Apple/MLX or ComfyUI dependencies."""
import fcntl
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from .catalog import LANGUAGES, QWEN_LANGUAGES, sample_text
from .core import Store, uid, atomic_json, set_clone_names
from .delivery import controls
from .backends import ADDONS,DELIVERY_MODELS,interpreter,require_model
ROOT = Path(__file__).resolve().parents[2]
MODELS = json.loads((ROOT/'linux/models.json').read_text())

def runtime_env():
    env=os.environ.copy()
    runtime=Path(env.get('UCASTING_RUNTIME',ROOT/'.runtime'))
    # Never inherit another application's Python modules or Hugging Face cache.
    env.pop('PYTHONPATH',None); env.pop('PYTHONHOME',None)
    for key in ('VIRTUAL_ENV','CONDA_PREFIX','TRANSFORMERS_CACHE','HUGGINGFACE_HUB_CACHE'):
        env.pop(key,None)
    env['HF_HOME']=str(runtime/'huggingface'); env['HF_HUB_CACHE']=str(runtime/'huggingface/hub'); env['TOKENIZERS_PARALLELISM']='false'
    env['MODELSCOPE_CACHE']=str(runtime/'modelscope');env['HF_DATASETS_CACHE']=str(runtime/'cache/datasets');env['MPLCONFIGDIR']=str(runtime/'cache/matplotlib')
    token_file=Path.home()/'.cache/huggingface/token'
    if not env.get('HF_TOKEN_PATH') and token_file.is_file():env['HF_TOKEN_PATH']=str(token_file)
    env['HF_HUB_DISABLE_TELEMETRY']='1';env['GRADIO_ANALYTICS_ENABLED']='False'
    if env.get('UCASTING_OFFLINE')=='1':env['HF_HUB_OFFLINE']='1';env['TRANSFORMERS_OFFLINE']='1'
    env['OMP_NUM_THREADS']='4'; env['UCASTING_RUNTIME']=str(runtime)
    return env

def python():
    return Path(os.environ.get('UCASTING_RUNTIME',ROOT/'.runtime'))/'venv/bin/python'

def preview_backend(lang):
    # Fish weights alone cannot serve requests. Only use an explicitly configured local server.
    if os.environ.get('UCASTING_FISH_URL') and lang in 'en zh ja ko fr de es ar ru nl it pl pt'.split():
        from .fish import available
        if available():
            return 'fish'
    if interpreter('chatterbox').is_file() and model_status('chatterbox')['installed']:
        return 'chatterbox'
    if lang in QWEN_LANGUAGES and model_status('base')['installed']:
        return 'base'
    if interpreter('omnivoice').is_file() and model_status('omnivoice')['installed']:
        return 'omnivoice'
    return 'base'  # Standard first-use installation for Qwen languages.


def preview_directory(store):
    path = store.audio / 'preview'
    if path.is_symlink() or store.audio.is_symlink():
        raise ValueError('Lien symbolique refusé pour le cache des essais.')
    return path


def preview_files(store):
    # Catalogue samples, casting renders and legacy outputs share audio/. Never purge that directory.
    import re
    directory = preview_directory(store)
    if not directory.exists():
        return []
    protected = set()
    for voice in store.voices():
        for name in [voice.get('refAudio'), *voice['samples'].values()]:
            if name:
                protected.add((store.audio / name).resolve())
    for project in store.projects():
        for character in project['characters']:
            if character.get('sfx'):
                protected.add((store.audio / character['sfx']).resolve())
            for line in character.get('assigned', []):
                if line.get('audio'):
                    protected.add((store.audio / line['audio']).resolve())
    return [p for p in directory.iterdir()
            if re.fullmatch(r'line-[a-f0-9]{24}\.wav(?:\.json)?', p.name)
            and not p.is_symlink() and p.is_file() and p.resolve() not in protected
            and not (p.suffix == '.json' and p.with_suffix('').resolve() in protected)]


def clear_previews(store):
    with store.lock('compute'), store.lock():
        files = preview_files(store)
        for path in files:
            path.unlink(missing_ok=True)
        return len(files)


def generate(store, voice_id, text, lang='fr', style='', device='auto', expressive=False, emotion='neutral', seed=None, backend=None, preview=False):
    selected=backend or ('expressive' if expressive else 'base')
    if selected=='auto':selected=preview_backend(lang)
    if selected not in ('base','expressive','chatterbox','omnivoice','fish'):raise ValueError('Moteur vocal inconnu')
    if selected in ('base','expressive') and lang not in QWEN_LANGUAGES:raise ValueError('Cette langue nécessite Chatterbox ou OmniVoice. Qwen et VoxCPM2 proposent les dix langues Qwen dans cette version.')
    expressive=selected=='expressive'
    if selected in ADDONS:
        require_model(selected)
        if not interpreter(selected).is_file():raise RuntimeError('Installez le moteur '+selected+' depuis Modèles.')
    if lang not in LANGUAGES or not text.strip(): raise ValueError('Texte et langue valides requis')
    if not python().is_file(): raise RuntimeError('Installer le moteur : linux/scripts/install-engine.sh')
    if expressive and not emotion_python().is_file():raise RuntimeError('Installer le moteur expressif : linux/scripts/install-emotion.sh')
    control=controls(selected,text,style,emotion)
    voice=store.voice(voice_id)
    with store.lock('compute'):
        directory = preview_directory(store) if preview else store.audio
        directory.mkdir(exist_ok=True)
        def destination():
            # Optional credits do not affect speech or invalidate older takes.
            audio_voice = {k:v for k,v in voice.items() if k not in ('person','dubber')}
            payload = [audio_voice, text, lang, control, device, selected, seed, MODELS[selected]['revision']]
            key = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:24]
            return directory / ('line-' + key + '.wav')
        dest = destination()
        if dest.exists(): return str(dest)
        sample=voice['samples'].get(lang)
        reference=voice.get('refAudio') or sample
        if not reference and voice['samples']:
            ref_lang='fr' if 'fr' in voice['samples'] else sorted(voice['samples'])[0]
            reference=voice['samples'][ref_lang]
            ref_text=sample_text(voice,ref_lang)
        else: ref_text=voice.get('refText') or sample_text(voice,lang)
        request=dict(text=text,lang=lang,style='',device=device,output=str(dest))
        if reference:
            request.update(kind='base',ref_audio=str(store.audio/reference),ref_text=ref_text)
        else:
            # VoiceDesign is used once per voice/language. All lines then clone the saved timbre.
            design_lang=lang if lang in QWEN_LANGUAGES else 'fr'
            sample=voice['id']+'-'+design_lang+'.wav'
            sample_path=store.audio/sample
            _run(dict(kind='design',text=sample_text(voice,design_lang),lang=design_lang,device=device,
                      recipe=voice['recipe'].replace('A French-speaking person',f'A {LANGUAGES[design_lang]["english"]}-speaking person'),output=str(sample_path)))
            with store.lock():
                voices=store.voices(); v=next(v for v in voices if v['id']==voice_id); v['samples'][design_lang]=sample; store.save('voices',voices)
            if text==sample_text(voice,lang) and selected=='base': return str(sample_path)
            voice['samples'][design_lang]=sample
            dest=destination();request['output']=str(dest)
            request.update(kind='base',ref_audio=str(sample_path),ref_text=sample_text(voice,design_lang))
        if selected!='base':
            request.update(kind=selected,seed=seed,**control)
        receipt=_run(request)
        atomic_json(dest.with_suffix('.wav.json'),dict(receipt,voice_id=voice_id))
        return str(dest)

def emotion_python():
    fingerprint=hashlib.sha256((ROOT/'linux/emotion-requirements.lock').read_bytes()).hexdigest()
    return Path(os.environ.get('UCASTING_RUNTIME',ROOT/'.runtime'))/'emotion-envs'/fingerprint/'bin/python'

def _run(request):
    fd,path=tempfile.mkstemp(suffix='.json');result_path=path+'.result.json';request=dict(request,result_json=result_path)
    try:
        with os.fdopen(fd,'w') as f:
            local = shared_model('asr' if request['kind']=='transcribe' else request['kind'], verify=True)
            if local:
                request['local_model'] = str(local)
            json.dump(request,f)
        kind=request['kind']
        if kind=='fish':
            from .fish import speak
            return speak(request)
        executable=interpreter(kind) if kind in ADDONS else emotion_python() if kind=='expressive' else python()
        worker=ROOT/('linux/ucasting/optional_worker.py' if kind in ADDONS else 'linux/ucasting/emotion_worker.py' if kind=='expressive' else 'linux/ucasting/worker.py')
        env=runtime_env()
        if kind in ADDONS:
            env['HF_HUB_OFFLINE']='1';env['TRANSFORMERS_OFFLINE']='1'
            home=Path(env['UCASTING_RUNTIME'])/'homes'/kind;home.mkdir(parents=True,exist_ok=True);env['HOME']=str(home);env['XDG_CACHE_HOME']=str(Path(env['UCASTING_RUNTIME'])/'cache'/kind)
        runtime=Path(env['UCASTING_RUNTIME']);runtime.mkdir(parents=True,exist_ok=True)
        with (runtime/'compute.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            result=subprocess.run([str(executable),str(worker),path],env=env,capture_output=True,text=True,timeout=1800)
        if result.returncode:raise RuntimeError(result.stderr[-4000:] or result.stdout[-4000:])
        return json.loads(Path(result_path).read_text())
    finally:
        Path(path).unlink(missing_ok=True);Path(result_path).unlink(missing_ok=True)

def transcribe(store,file,lang=None,start=0,seconds=20,device='auto'):
    if lang is not None and lang not in LANGUAGES:raise ValueError('Langue de transcription invalide')
    if start<0 or not 1<=seconds<=30:raise ValueError('Choisir un extrait de 1 à 30 secondes')
    source=Path(file).expanduser().resolve()
    if not source.is_file():raise ValueError('Choisissez un fichier audio existant')
    with store.lock('compute'),tempfile.TemporaryDirectory(prefix='ucasting-asr-') as tmp:
        wav=Path(tmp)/'reference.wav'
        subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-ss',str(start),'-i',str(source),'-t',str(seconds),'-ac','1','-ar','16000',str(wav)],check=True)
        return _run(dict(kind='transcribe',audio=str(wav),lang=lang,device=device))

def import_clone(store, file, name, transcript, lang='fr', start=0, seconds=20, *, person=None, dubber=None, inbox=None):
    if not name.strip() or not transcript.strip(): raise ValueError('Nom et transcription exacte requis')
    if lang not in LANGUAGES or start<0 or not 1<=seconds<=30: raise ValueError('Langue ou extrait invalide')
    if inbox is not None:
        store.validate_voice_fields(inbox)
        old = next((v for v in store.voices() if v.get('custom') and v['name'] == name
                    and v.get('source') == inbox['source']), None)
        if old:
            return replace_clone(store, old['id'], file, transcript, lang, start, seconds, inbox=inbox)
    identifier='clone-'+uid(); rel=identifier+'.wav'; dest=store.audio/rel
    subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-ss',str(start),'-i',str(Path(file).resolve()),'-t',str(seconds),'-ac','1','-ar','24000',str(dest)],check=True)
    voice=dict(id=identifier,name=name,gender='man',age='adult',pitch='medium',tone='custom',recipe='',engine='qwen3-base',samples={lang:rel},custom=True,refAudio=rel,refText=transcript,source=str(file))
    voice.update(inbox or {})
    set_clone_names(voice, person, dubber)
    with store.lock():
        voices=store.voices(); voices.append(voice); store.save('voices',voices)
    return voice

def replace_clone(store, voice_id, file, transcript, lang='fr', start=0, seconds=20, *, inbox=None):
    """v2.8.0 replaceSource: stable identity/details/casting, fresh reference and cache."""
    if not transcript.strip(): raise ValueError('Transcription exacte requise')
    if lang not in LANGUAGES or start<0 or not 1<=seconds<=30: raise ValueError('Langue ou extrait invalide')
    old=store.voice(voice_id)
    if not old.get('custom') or not old.get('refAudio'): raise ValueError('Seule une voix clonée peut recevoir un nouveau fichier')
    rel='clone-reference-'+uid()+'.wav'; dest=store.audio/rel
    with store.lock('compute'):
        try:
            subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-ss',str(start),'-i',str(Path(file).resolve()),'-t',str(seconds),'-ac','1','-ar','24000',str(dest)],check=True)
            with store.lock():
                voices=store.voices(); v=next(v for v in voices if v['id']==voice_id)
                if v.get('source') and not v.get('sourceTitle') and v['source'].startswith('mTALKIE · '):
                    v['sourceTitle']=v['source'].split(' · ',1)[1];v['sourceKind']=v.get('sourceKind','game')
                v.update(refAudio=rel,refText=transcript,samples={lang:rel})
                v.update(inbox if inbox is not None else {'source': str(file)})
                store.save('voices',voices)
        except Exception:
            dest.unlink(missing_ok=True);raise
        shared={p for voice in voices for p in list(voice['samples'].values())+[voice.get('refAudio')] if p}
        for path in set(old['samples'].values())|{old['refAudio']}:
            target=(store.audio/path).resolve()
            if path not in shared and target.is_relative_to(store.audio):target.unlink(missing_ok=True)
        # New requests include the changed reference in their hash, so old caches cannot be reused.
        receipts = [p for p in preview_files(store) if p.suffix == '.json']
        if inbox is None:
            receipts.extend(store.audio.glob('line-*.wav.json'))
        for path in receipts:
            try:
                if json.loads(path.read_text()).get('voice_id')==voice_id:
                    path.with_suffix('').unlink(missing_ok=True);path.unlink()
            except (OSError,ValueError):pass
        return v

def shared_model(key, verify=False):
    """Recognize Ubuntu weights in a trusted, explicitly selected directory."""
    model = MODELS[key]
    folder = os.environ.get('UCASTING_MODEL_DIR')
    files = model.get('local_files')
    if not folder or not files:
        return None
    root = Path(folder).expanduser().resolve()
    hub = root / ('models--' + model['repo'].replace('/', '--'))
    for path in (hub / 'snapshots' / model['revision'], root / model['repo'].split('/')[-1]):
        try:
            if not all((path/name).is_file() and (path/name).stat().st_size == size
                       for name, (size, _) in files.items()):
                continue
            if verify:
                for name, (_, expected) in files.items():
                    digest = hashlib.sha256()
                    with (path/name).open('rb') as stream:
                        for chunk in iter(lambda: stream.read(4 << 20), b''):
                            digest.update(chunk)
                    if digest.hexdigest() != expected:
                        raise ValueError('Empreinte invalide : ' + str(path/name))
            return path
        except OSError:
            continue
    return None

def private_cache(cache):
    runtime = Path(runtime_env()['UCASTING_RUNTIME']).resolve()
    root = runtime/'huggingface'/'hub'
    return not cache.is_symlink() and cache.resolve().parent == root and root.resolve() == root

def model_status(key):
    model=MODELS[key];cache=Path(runtime_env()['HF_HUB_CACHE'])/('models--'+model['repo'].replace('/','--'));snapshot=cache/'snapshots'/model['revision']
    weights=list(snapshot.glob('*.safetensors')) if snapshot.exists() else []
    complete=bool(weights) and all(p.is_file() for p in weights)
    if model.get('required_files'):complete=all((snapshot/name).is_file() for name in model['required_files'])
    for index in snapshot.glob('*.safetensors.index.json'):
        complete=complete and all((snapshot/name).is_file() for name in set(json.loads(index.read_text()).get('weight_map',{}).values()))
    size=sum(p.stat().st_size for p in (cache/'blobs').glob('*') if p.is_file()) if cache.exists() else 0
    shared = shared_model(key)
    return dict(installed=complete or bool(shared), bytes=size, cache=str(cache),
                location=str(shared or snapshot), shared=bool(shared),
                removable=not shared and private_cache(cache) and (cache/'.ucasting-owned').is_file(),
                revision=model['revision'])

def download_model(store,key):
    model=MODELS[key]
    with store.lock('compute'):
        if shared_model(key, verify=True):
            return key
        cache = Path(model_status(key)['cache'])
        if not private_cache(cache):
            raise ValueError('Cache de modèle non privé')
        if not cache.exists():
            cache.mkdir(parents=True)
            (cache/'.ucasting-owned').touch()
        code="from huggingface_hub import snapshot_download; import sys,json; m=json.loads(sys.argv[1]); snapshot_download(m['repo'],revision=m['revision'],allow_patterns=m.get('download_patterns'),max_workers=2)"
        result=subprocess.run([str(python()),'-c',code,json.dumps(model)],env=runtime_env(),capture_output=True,text=True,timeout=7200)
        if result.returncode:
            if 'GatedRepo' in result.stderr or '401' in result.stderr:raise RuntimeError('Accès Hugging Face requis pour '+model['repo']+'. Acceptez les conditions sur sa page et connectez le compte localement (hf auth login). Aucun jeton dans le projet.')
            raise RuntimeError('Téléchargement échoué : '+model['repo'])
    if not model_status(key)['installed']:raise ValueError('Téléchargement incomplet : '+model['repo'])
    if key=='chatterbox':subprocess.run([str(python()),str(ROOT/'linux/scripts/prepare-addon-assets.py')],env=runtime_env(),check=True,capture_output=True,timeout=300)
    if key in ADDONS:
        subprocess.run(['/bin/bash',str(ROOT/'linux/scripts/install-addon.sh'),key],env=runtime_env(),check=True,capture_output=True,timeout=3600)
    return key

def generate_sfx(store,prompt,duration=5,seed=0,device='auto'):
    if not prompt.strip():raise ValueError('Décrivez le bruitage à générer.')
    require_model('sfx')
    if not interpreter('sfx').is_file():raise RuntimeError('Installer le moteur SFX depuis Modèles.')
    key=hashlib.sha256(json.dumps([prompt,duration,seed,MODELS['sfx']['revision']]).encode()).hexdigest()[:24];dest=store.audio/('sfx-'+key+'.wav')
    with store.lock('compute'):
        if not dest.exists():
            receipt=_run(dict(kind='sfx',text=prompt,duration=duration,seed=seed,device=device,output=str(dest)));atomic_json(dest.with_suffix('.wav.json'),receipt)
    return str(dest)

def remove_model(store,key):
    import shutil
    status=model_status(key);cache=Path(status['cache'])
    if not status['removable']:raise ValueError('Cache de modèle non privé ; suppression refusée')
    runtime=Path(runtime_env()['UCASTING_RUNTIME']);runtime.mkdir(parents=True,exist_ok=True)
    with store.lock('compute'),(runtime/'compute.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if not model_status(key)['removable']:raise ValueError('Suppression refusée')
        shutil.rmtree(cache)
    return key

def generate_catalog(store,languages,stop=None,progress=None,voice_ids=None):
    """Resume missing catalogue samples; pause only between complete generations."""
    if any(lang not in QWEN_LANGUAGES for lang in languages):raise ValueError('La bibliothèque Qwen se génère dans ses dix langues ; utilisez Chatterbox ou OmniVoice pour les autres répliques.')
    voices=[v for v in store.voices() if not v.get('custom') and (voice_ids is None or v['id'] in voice_ids)]
    tasks=[(v['id'],lang) for v in voices for lang in languages if not (v['samples'].get(lang) and (store.audio/v['samples'][lang]).is_file())];completed=0
    for key,lang in tasks:
        if stop and stop.is_set():break
        voice=store.voice(key);path=generate(store,key,sample_text(voice,lang),lang)
        with store.lock():
            current=store.voices();v=next(v for v in current if v['id']==key);v['samples'][lang]=str(Path(path).relative_to(store.audio));store.save('voices',current)
        completed+=1
        if progress:progress(completed,len(tasks))
    return dict(completed=completed,total=len(tasks),paused=completed<len(tasks))

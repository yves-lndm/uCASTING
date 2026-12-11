"""Isolated PyTorch/Qwen engine. No Apple/MLX or ComfyUI dependencies."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from .catalog import LANGUAGES, sample_text
from .core import Store, uid, atomic_json
from .delivery import instruction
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
    env['OMP_NUM_THREADS']='4'; env['UCASTING_RUNTIME']=str(runtime)
    return env

def python():
    return Path(os.environ.get('UCASTING_RUNTIME',ROOT/'.runtime'))/'venv/bin/python'

def generate(store, voice_id, text, lang='fr', style='', device='auto', expressive=False, emotion='neutral', seed=None):
    if lang not in LANGUAGES or not text.strip(): raise ValueError('Texte et langue valides requis')
    if not python().is_file(): raise RuntimeError('Installer le moteur : linux/scripts/install-engine.sh')
    if expressive and not emotion_python().is_file():raise RuntimeError('Installer le moteur expressif : linux/scripts/install-emotion.sh')
    control=instruction(emotion,style) if expressive else ''
    voice=store.voice(voice_id)
    with store.lock('compute'):
        key=hashlib.sha256(json.dumps([voice,text,lang,control,device,expressive,seed,MODELS['expressive' if expressive else 'base']['revision']],sort_keys=True).encode()).hexdigest()[:24]
        dest=store.audio/('line-'+key+'.wav')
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
            sample=voice['id']+'-'+lang+'.wav'
            sample_path=store.audio/sample
            _run(dict(kind='design',text=sample_text(voice,lang),lang=lang,device=device,
                      recipe=voice['recipe'].replace('A French-speaking person',f'A {LANGUAGES[lang]["english"]}-speaking person'),output=str(sample_path)))
            with store.lock():
                voices=store.voices(); v=next(v for v in voices if v['id']==voice_id); v['samples'][lang]=sample; store.save('voices',voices)
            if text==sample_text(voice,lang) and not expressive: return str(sample_path)
            voice['samples'][lang]=sample
            key=hashlib.sha256(json.dumps([voice,text,lang,control,device,expressive,seed,MODELS['expressive' if expressive else 'base']['revision']],sort_keys=True).encode()).hexdigest()[:24]
            dest=store.audio/('line-'+key+'.wav');request['output']=str(dest)
            request.update(kind='base',ref_audio=str(sample_path),ref_text=sample_text(voice,lang))
        if expressive:
            request.update(kind='expressive',instruction=control,emotion=emotion,seed=seed)
        receipt=_run(request)
        atomic_json(dest.with_suffix('.wav.json'),dict(receipt,voice_id=voice_id))
        return str(dest)

def emotion_python():
    fingerprint=hashlib.sha256((ROOT/'linux/emotion-requirements.lock').read_bytes()).hexdigest()
    return Path(os.environ.get('UCASTING_RUNTIME',ROOT/'.runtime'))/'emotion-envs'/fingerprint/'bin/python'

def _run(request):
    fd,path=tempfile.mkstemp(suffix='.json');result_path=path+'.result.json';request=dict(request,result_json=result_path)
    try:
        with os.fdopen(fd,'w') as f:json.dump(request,f)
        expressive=request['kind']=='expressive';interpreter=emotion_python() if expressive else python()
        worker=ROOT/('linux/ucasting/emotion_worker.py' if expressive else 'linux/ucasting/worker.py')
        result=subprocess.run([str(interpreter),str(worker),path],env=runtime_env(),capture_output=True,text=True,timeout=1800)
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

def import_clone(store, file, name, transcript, lang='fr', start=0, seconds=20):
    if not name.strip() or not transcript.strip(): raise ValueError('Nom et transcription exacte requis')
    if lang not in LANGUAGES or start<0 or not 1<=seconds<=30: raise ValueError('Langue ou extrait invalide')
    identifier='clone-'+uid(); rel=identifier+'.wav'; dest=store.audio/rel
    subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-ss',str(start),'-i',str(Path(file).resolve()),'-t',str(seconds),'-ac','1','-ar','24000',str(dest)],check=True)
    voice=dict(id=identifier,name=name,gender='man',age='adult',pitch='medium',tone='custom',recipe='',engine='qwen3-base',samples={lang:rel},custom=True,refAudio=rel,refText=transcript,source=str(file))
    with store.lock():
        voices=store.voices(); voices.append(voice); store.save('voices',voices)
    return voice

def replace_clone(store, voice_id, file, transcript, lang='fr', start=0, seconds=20):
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
                v.update(refAudio=rel,refText=transcript,samples={lang:rel},source=str(file))
                store.save('voices',voices)
        except Exception:
            dest.unlink(missing_ok=True);raise
        shared={p for voice in voices for p in list(voice['samples'].values())+[voice.get('refAudio')] if p}
        for path in set(old['samples'].values())|{old['refAudio']}:
            target=(store.audio/path).resolve()
            if path not in shared and target.is_relative_to(store.audio):target.unlink(missing_ok=True)
        # New requests include the changed reference in their hash, so old caches cannot be reused.
        for path in store.audio.glob('line-*.wav.json'):
            try:
                if json.loads(path.read_text()).get('voice_id')==voice_id:
                    path.with_suffix('').unlink(missing_ok=True);path.unlink()
            except (OSError,ValueError):pass
        return v

def model_status(key):
    model=MODELS[key];cache=Path(runtime_env()['HF_HUB_CACHE'])/('models--'+model['repo'].replace('/','--'));snapshot=cache/'snapshots'/model['revision']
    weights=list(snapshot.glob('*.safetensors')) if snapshot.exists() else []
    complete=bool(weights) and all(p.is_file() for p in weights)
    for index in snapshot.glob('*.safetensors.index.json'):
        complete=complete and all((snapshot/name).is_file() for name in set(json.loads(index.read_text()).get('weight_map',{}).values()))
    size=sum(p.stat().st_size for p in (cache/'blobs').glob('*') if p.is_file()) if cache.exists() else 0
    return dict(installed=complete,bytes=size,cache=str(cache),revision=model['revision'])

def download_model(store,key):
    model=MODELS[key]
    with store.lock('compute'):
        subprocess.run([str(python()),'-c','from huggingface_hub import snapshot_download; import sys; snapshot_download(sys.argv[1],revision=sys.argv[2])',model['repo'],model['revision']],env=runtime_env(),check=True,capture_output=True,timeout=3600)
    if not model_status(key)['installed']:raise ValueError('Téléchargement incomplet : '+model['repo'])
    return key

def remove_model(store,key):
    import shutil
    status=model_status(key);cache=Path(status['cache']);root=Path(runtime_env()['HF_HUB_CACHE']).resolve()
    if cache.is_symlink() or cache.resolve().parent!=root:raise ValueError('Cache de modèle non privé ; suppression refusée')
    with store.lock('compute'):
        if cache.exists():shutil.rmtree(cache)
    return key

def generate_catalog(store,languages,stop=None,progress=None,voice_ids=None):
    """Resume missing catalogue samples; pause only between complete generations."""
    if any(lang not in LANGUAGES for lang in languages):raise ValueError('Langue de bibliothèque inconnue')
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

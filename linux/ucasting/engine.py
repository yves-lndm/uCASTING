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
from .core import Store, uid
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
    env['OMP_NUM_THREADS']='4'; env['UCASTING_RUNTIME']=str(runtime)
    return env

def python():
    return Path(os.environ.get('UCASTING_RUNTIME',ROOT/'.runtime'))/'venv/bin/python'

def generate(store, voice_id, text, lang='fr', style='', device='auto'):
    if lang not in LANGUAGES or not text.strip(): raise ValueError('Texte et langue valides requis')
    if not python().is_file(): raise RuntimeError('Installer le moteur : linux/scripts/install-engine.sh')
    voice=store.voice(voice_id)
    with store.lock('compute'):
        key=hashlib.sha256(json.dumps([voice, text,lang,style,device],sort_keys=True).encode()).hexdigest()[:24]
        dest=store.audio/('line-'+key+'.wav')
        if dest.exists(): return str(dest)
        sample=voice['samples'].get(lang)
        reference=voice.get('refAudio') or sample
        if not reference and voice['samples']:
            ref_lang='fr' if 'fr' in voice['samples'] else sorted(voice['samples'])[0]
            reference=voice['samples'][ref_lang]
            ref_text=sample_text(voice,ref_lang)
        else: ref_text=voice.get('refText') or sample_text(voice,lang)
        request=dict(text=text,lang=lang,style=style,device=device,output=str(dest))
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
            if text==sample_text(voice,lang) and not style: return str(sample_path)
            request.update(kind='base',ref_audio=str(sample_path),ref_text=sample_text(voice,lang))
        _run(request)
        from .core import atomic_json
        atomic_json(dest.with_suffix('.wav.json'),{'voice_id':voice_id})
        return str(dest)

def _run(request):
    fd,path=tempfile.mkstemp(suffix='.json')
    try:
        with os.fdopen(fd,'w') as f: json.dump(request,f)
        result=subprocess.run([str(python()),str(ROOT/'linux/ucasting/worker.py'),path],env=runtime_env(),capture_output=True,text=True,timeout=1800)
        if result.returncode: raise RuntimeError(result.stderr[-4000:] or result.stdout[-4000:])
    finally: os.unlink(path)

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

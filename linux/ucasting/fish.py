"""Loopback-only SGLang-Omni connector for Drama 3. No cloud API calls."""
import base64
import io
import json
import os
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import wave
from pathlib import Path
from .backends import MODELS

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def server_url():
    base=os.environ.get('UCASTING_FISH_URL','http://127.0.0.1:8093').rstrip('/')
    url=urllib.parse.urlsplit(base)
    if url.scheme not in ('http','https') or url.hostname not in ('127.0.0.1','localhost','::1') or url.username or url.password or url.query or url.fragment:raise ValueError('Le serveur Fish doit être local, sans identifiant dans son adresse.')
    return base


def available():
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect)
        with opener.open(server_url()+'/v1/models', timeout=1) as response:
            models = json.load(response)['data']
            return any(model['id'] == MODELS['fish']['repo'] for model in models)
    except (OSError, ValueError, TypeError, KeyError):
        return False


def speak(request):
    base=server_url()
    payload=dict(model=MODELS['fish']['repo'],input=request['text'],response_format='wav')
    if request.get('ref_audio'):
        data=Path(request['ref_audio']).read_bytes();payload['references']=[dict(audio_path='data:audio/wav;base64,'+base64.b64encode(data).decode(),text=request.get('ref_text',''))]
    if request.get('seed') is not None:payload['seed']=int(request['seed'])
    query=urllib.request.Request(base+'/v1/audio/speech',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect).open(query,timeout=600) as response:data=response.read(128*1024*1024)
    except urllib.error.URLError as error:
        raise RuntimeError('Serveur Fish Drama 3 indisponible sur '+base+'. Les poids officiels nécessitent une quantité de VRAM compatible avec le modèle. Voir OPTIONAL_ENGINES.md.') from error
    with tempfile.TemporaryDirectory(prefix='ucasting-fish-') as tmp:
        source=Path(tmp)/'server.wav';source.write_bytes(data);dest=Path(request['output']);dest.parent.mkdir(parents=True,exist_ok=True);temp=dest.with_suffix('.tmp.wav')
        try:subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-i',str(source),'-acodec','pcm_s16le',str(temp)],check=True,capture_output=True,timeout=120);temp.replace(dest)
        finally:temp.unlink(missing_ok=True)
    with wave.open(str(dest)) as audio:sr=audio.getframerate()
    return dict(output=str(dest),model=MODELS['fish']['repo'],revision=MODELS['fish']['revision'],device='local-server',sample_rate=sr,mode='fish',server=base,server_weights_revision_verified=False)

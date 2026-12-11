"""Local uCASTING audio nodes. Model dependencies run in separate processes."""
import json
import os
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
import torch
import comfy.model_management

VOICE_MODELS={'Qwen · fidèle':'base','VoxCPM2 · expressif':'expressive','Chatterbox V3':'chatterbox','OmniVoice':'omnivoice','Fish Drama 3 · serveur local':'fish'}
EMOTIONS={'neutral':'calm neutral delivery','happy':'joyful and cheerful','sad':'sad and subdued','angry':'angry and forceful','tired':'tired and weary','whisper':'whispering quietly','excited':'excited and enthusiastic'}

def execute(request,audio=None):
    config_path=Path(os.environ.get('UCASTING_BRIDGE_CONFIG',str(Path.home()/'.config/ucasting/comfy-bridge.json')))
    config=json.loads(config_path.read_text());root=Path(config['app_root']);runtime=Path(config['runtime']);bridge=root/'linux/scripts/bridge.py'
    if not bridge.is_file():raise RuntimeError('Installer le pont ComfyUI depuis uCASTING : bridge.py absent.')
    # Comfy's cached image models can otherwise occupy the GPU needed by the child.
    comfy.model_management.unload_all_models()
    with tempfile.TemporaryDirectory(prefix='ucasting-comfy-') as tmp:
        tmp=Path(tmp);request=dict(request,output=str(tmp/'output.wav'),data_directory=str(tmp/'data'))
        if audio is not None:
            if audio['waveform'].shape[0]!=1:raise ValueError('Le clonage utilise un seul extrait. Séparez les lots AUDIO avant ce nœud.')
            samples=audio['waveform'][0].detach().cpu().T.clamp(-1,1).mul(32767).to(torch.int16).contiguous()
            reference=tmp/'reference.wav'
            with wave.open(str(reference),'w') as f:f.setparams((samples.shape[1],2,int(audio['sample_rate']),0,'NONE',''));f.writeframes(samples.numpy().tobytes())
            request['ref_audio']=str(reference)
        path=tmp/'request.json';path.write_text(json.dumps(request));env=os.environ.copy();env['UCASTING_RUNTIME']=str(runtime);env['UCASTING_OFFLINE']='1';env.pop('PYTHONPATH',None);env.pop('PYTHONHOME',None)
        result=subprocess.run([sys.executable,str(bridge),str(path)],env=env,capture_output=True,text=True,timeout=1800)
        if result.returncode:raise RuntimeError(result.stderr[-3000:] or result.stdout[-3000:])
        if request['kind']=='transcribe':return json.loads(result.stdout.splitlines()[-1])
        with wave.open(str(tmp/'output.wav')) as f:
            rate=f.getframerate();channels=f.getnchannels();frames=f.readframes(f.getnframes())
            if f.getsampwidth()!=2:raise ValueError('Le moteur doit retourner un WAV PCM 16 bits.')
        waveform=torch.frombuffer(bytearray(frames),dtype=torch.int16).clone().float().div(32768).reshape(-1,channels).T.unsqueeze(0)
        return {'waveform':waveform,'sample_rate':rate}

class UcastingVoice:
    @classmethod
    def INPUT_TYPES(cls):return {'required':{'engine':(list(VOICE_MODELS),),'text':('STRING',{'multiline':True,'default':'Bonjour depuis uCASTING.'}),'reference':('AUDIO',),'reference_text':('STRING',{'multiline':True}),'language':('STRING',{'default':'fr'}),'emotion':(list(EMOTIONS),),'seed':('INT',{'default':42,'min':0,'max':2147483647})}}
    RETURN_TYPES=('AUDIO',);FUNCTION='generate';CATEGORY='uCASTING'
    def generate(self,engine,text,reference,reference_text,language,emotion,seed):
        if engine not in VOICE_MODELS:raise ValueError('Moteur inconnu')
        if emotion not in EMOTIONS:raise ValueError('Émotion inconnue')
        if VOICE_MODELS[engine]!='expressive' and emotion!='neutral':raise ValueError('Le réglage d’émotion utilise VoxCPM2. Choisissez neutral avec les autres moteurs.')
        request=dict(kind=VOICE_MODELS[engine],text=text,ref_text=reference_text,lang=language,emotion=emotion,instruction=EMOTIONS[emotion],seed=seed,device='auto')
        return (execute(request,reference),)

class UcastingVoiceDesign:
    @classmethod
    def INPUT_TYPES(cls):return {'required':{'engine':(['Qwen VoiceDesign','OmniVoice'],),'text':('STRING',{'multiline':True}),'description':('STRING',{'multiline':True,'default':'female, low pitch','tooltip':'OmniVoice : attributs séparés par des virgules (female, low pitch). Qwen : description libre.'}),'language':('STRING',{'default':'fr'}),'seed':('INT',{'default':42,'min':0,'max':2147483647})}}
    RETURN_TYPES=('AUDIO',);FUNCTION='generate';CATEGORY='uCASTING'
    def generate(self,engine,text,description,language,seed):
        if engine not in ('Qwen VoiceDesign','OmniVoice'):raise ValueError('Moteur inconnu')
        return (execute(dict(kind='design' if engine=='Qwen VoiceDesign' else 'omnivoice',text=text,recipe=description,lang=language,seed=seed,device='auto')),)

class UcastingSFX:
    @classmethod
    def INPUT_TYPES(cls):return {'required':{'prompt':('STRING',{'multiline':True,'default':'A dragon growling in a cave.'}),'seconds':('FLOAT',{'default':5,'min':1,'max':120}),'seed':('INT',{'default':42,'min':0,'max':2147483647})}}
    RETURN_TYPES=('AUDIO',);FUNCTION='generate';CATEGORY='uCASTING'
    def generate(self,prompt,seconds,seed):return (execute(dict(kind='sfx',text=prompt,duration=seconds,seed=seed,device='auto')),)

class UcastingTranscribe:
    @classmethod
    def INPUT_TYPES(cls):return {'required':{'audio':('AUDIO',),'language':('STRING',{'default':''}),'seconds':('FLOAT',{'default':20,'min':1,'max':30})}}
    RETURN_TYPES=('STRING','STRING');RETURN_NAMES=('text','language');FUNCTION='transcribe';CATEGORY='uCASTING';OUTPUT_NODE=True
    def transcribe(self,audio,language,seconds):
        result=execute(dict(kind='transcribe',lang=language,duration=seconds),audio);return {'ui':{'text':[result['text']],'language':[result['language']]},'result':(result['text'],result['language'])}

NODE_CLASS_MAPPINGS={'UcastingVoice':UcastingVoice,'UcastingVoiceDesign':UcastingVoiceDesign,'UcastingSFX':UcastingSFX,'UcastingTranscribe':UcastingTranscribe}
NODE_DISPLAY_NAME_MAPPINGS={'UcastingVoice':'uCASTING · Voix locale','UcastingVoiceDesign':'uCASTING · Créer une voix','UcastingSFX':'uCASTING · Bruitage local','UcastingTranscribe':'uCASTING · Transcrire un extrait'}

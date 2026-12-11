"""Upstream creature FX presets rendered through their published FFmpeg equivalents."""
import hashlib
import subprocess
from pathlib import Path
# id: display name, semitones, rate, distortion, reverb, echo
PRESETS={
 'ghost.echo':('Spectre · écho',-2,1,0,60,True),'ghost.whisper':('Spectre · souffle',1,.95,0,45,False),'ghost.deep':('Spectre · grave',-5,1,0,50,False),
 'robot.metal':('Robot · métallique',-1,1,35,15,False),'robot.radio':('Robot · radio',0,1,55,0,False),'robot.deep':('Robot · grave',-4,1,25,0,False),
 'big.deep':('Géant · très grave',-7,.95,0,0,False),'big.growl':('Créature · grondement',-5,1,30,0,False),'big.cave':('Créature · caverne',-4,1,0,45,False),
 'small.high':('Petit être · aigu',5,1.1,0,0,False),'small.squeak':('Petit être · suraigu',8,1.15,0,0,False),'small.sly':('Lutin · malicieux',3,1,0,20,False),
 'mid.deep':('Grave',-3,1,0,0,False),'mid.high':('Aigu',4,1.05,0,0,False),'mid.rough':('Rauque',-2,1,25,0,False)}
def filter_for(key):
    if key not in PRESETS:raise ValueError('Effet inconnu')
    _,semitones,rate,distortion,reverb,echo=PRESETS[key];factor=2**(semitones/12)
    parts=[f'asetrate=24000*{factor:.4f}','aresample=24000',f'atempo={min(2,max(.5,rate/factor)):.4f}']
    if reverb or echo:parts.append('aecho=0.8:0.7:120|240:0.4|0.25' if echo else 'aecho=0.8:0.6:60:0.3')
    if distortion:parts.append(f'acrusher=bits=10:mix={distortion/200:.2f}')
    return ','.join(parts)
def render(store,path,key):
    if not key:return path
    path=Path(path);filters=filter_for(key);digest=hashlib.sha256(path.read_bytes()+filters.encode()).hexdigest()[:24];dest=store.audio/('fx-'+digest+'.wav')
    with store.lock('compute'):
        if not dest.exists():
            temp=dest.with_suffix('.tmp.wav')
            try:
                subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-i',str(path),'-af','aresample=24000,'+filters,'-acodec','pcm_s16le',str(temp)],check=True,capture_output=True,timeout=120);temp.replace(dest)
            finally:temp.unlink(missing_ok=True)
    return str(dest)

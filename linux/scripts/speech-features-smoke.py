#!/usr/bin/env python3
"""Real CUDA qualification for transcription and controlled emotional voice cloning."""
import json
import math
import os
import shutil
import sys
import tempfile
import wave
import array
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'linux'))
from ucasting.core import Store
from ucasting.engine import generate,transcribe,import_clone

def audio_stats(path):
    with wave.open(str(path)) as f:
        samples=array.array('h',f.readframes(f.getnframes()));sr=f.getframerate()
    rms=math.sqrt(sum(v*v for v in samples)/len(samples))/32768
    assert sr==48000 and len(samples)>sr and rms>0.001
    return dict(sample_rate=sr,seconds=len(samples)/sr,rms=rms)

def run(reference,output):
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='ucasting-features-') as tmp:
        store=Store(tmp);result=transcribe(store,reference,seconds=10,device='cuda:0')
        assert result['language']=='fr' and result['device']=='cuda:0' and 'bonjour' in result['text'].casefold(),result
        voice=import_clone(store,reference,'Référence synthétique de qualification',result['text'],seconds=10)
        outputs={};text='Nous devons partir maintenant, le train nous attend.'
        for emotion in ['happy','sad']:
            generated=Path(generate(store,voice['id'],text,'fr',expressive=True,emotion=emotion,device='cuda:0',seed=42))
            receipt=json.loads(Path(str(generated)+'.json').read_text())
            assert receipt['model']=='openbmb/VoxCPM2' and receipt['device']=='cuda:0' and receipt['emotion']==emotion
            assert receipt['reference_audio']==str(store.audio/voice['refAudio'])
            saved=output/(emotion+'.wav');shutil.copyfile(generated,saved);outputs[emotion]=audio_stats(saved)
            recognized=transcribe(store,saved,lang='fr',seconds=15,device='cuda:0')
            assert 'train' in recognized['text'].casefold() and 'partir' in recognized['text'].casefold(),recognized
            outputs[emotion]['recognized_text']=recognized['text'];outputs[emotion]['instruction']=receipt['instruction']
        assert (output/'happy.wav').read_bytes()!=(output/'sad.wav').read_bytes()
        report=dict(transcription=True,emotion_audio=True,asr=result,emotions=outputs,same_reference=True,same_seed=42,reference_is_synthetic=True)
        (output/'speech-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');return report
if __name__=='__main__':print(json.dumps(run(sys.argv[1],sys.argv[2]),ensure_ascii=False,indent=2))

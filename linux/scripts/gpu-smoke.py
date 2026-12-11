#!/usr/bin/env python3
"""Mandatory release qualification: real design, clone, CUDA kernels, UI and unit tests."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'linux'))
from ucasting.engine import python, runtime_env, _run

def run(output):
    output=Path(output); output.mkdir(parents=True,exist_ok=True)
    env=runtime_env(); env['PYTHONPATH']=str(ROOT/'linux')
    probe=json.loads(subprocess.check_output([str(python()),str(ROOT/'linux/ucasting/worker.py'),'--probe'],env=env,text=True))
    if not probe.get('kernel_ok'):raise RuntimeError('Real CUDA required for publication')
    subprocess.run(['/usr/bin/python3','-m','unittest','discover','-s',str(ROOT/'linux/tests'),'-p','test_*.py'],env=env,check=True)
    ui_python=Path(env['UCASTING_RUNTIME'])/'ui-venv/bin/python'
    ui=json.loads(subprocess.check_output([str(ui_python),str(ROOT/'linux/tests/ui_smoke.py')],env=env,text=True))
    playback=json.loads(subprocess.check_output([str(ui_python),str(ROOT/'linux/tests/playback_ui.py')],env=env,text=True))
    text='Bonjour, je suis Lucien. Bienvenue dans ce projet de voix.'
    for kind in ['design','base']:
        r=dict(kind=kind,text=text if kind=='design' else 'Le casting fonctionne maintenant sur Ubuntu avec une voix locale.',lang='fr',device='cuda:0',output=str(output/(kind+'.wav')))
        if kind=='design':r['recipe']='A French-speaking person, around 35 years old, medium-pitched male voice, warm and friendly delivery, natural conversational pace, clear diction.'
        else:r.update(ref_audio=str(output/'design.wav'),ref_text=text)
        request=output/(kind+'-request.json'); request.write_text(json.dumps(r))
        _run(r)
        # Inspect actual output with the private audio library (including a nonzero waveform).
        subprocess.run([str(python()),'-c','import soundfile as s,numpy as n,sys; a,r=s.read(sys.argv[1]); assert r==24000 and len(a)>r and n.isfinite(a).all() and n.sqrt(n.mean(a*a))>0.001',r['output']],check=True,env=env)
    sys.path.insert(0,str(ROOT/'linux/scripts'))
    import importlib.util
    spec=importlib.util.spec_from_file_location('speech_features',ROOT/'linux/scripts/speech-features-smoke.py');features=importlib.util.module_from_spec(spec);spec.loader.exec_module(features)
    speech=features.run(output/'design.wav',output/'speech')
    spec=importlib.util.spec_from_file_location('line_features',ROOT/'linux/scripts/lines-smoke.py');line_features=importlib.util.module_from_spec(spec);spec.loader.exec_module(line_features)
    lines=line_features.run(output/'design.wav',output/'lines')
    assert ui.get('line_library') and ui.get('assigned_casting_export')
    optional=json.loads(subprocess.check_output([str(ui_python),str(ROOT/'linux/tests/optional_ui.py'),str(output/'design.wav'),str(output/'optional')],env=env,text=True))
    assert all(optional[k]['cuda'] and optional[k]['casting_export'] for k in ('chatterbox','omnivoice','sfx'))
    report=dict(playback=playback,sfx_audio=True,optional_speech=True,optional=optional,line_library=lines['line_library'],lines=lines,cuda=probe,unit_tests=True,ui=ui,design_audio=True,clone_audio=True,transcription=speech['transcription'],emotion_audio=speech['emotion_audio'],speech=speech)
    (output/'validation.json').write_text(json.dumps(report,indent=2)+'\n');return report
if __name__=='__main__':run(sys.argv[1])

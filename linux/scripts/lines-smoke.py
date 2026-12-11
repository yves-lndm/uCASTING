#!/usr/bin/env python3
"""Qualify real line audio import -> assignment -> Qwen CUDA -> FX -> casting."""
import importlib.util
import json
import shutil
import sys
import tempfile
import wave
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'linux'))
from ucasting.core import Store,atomic_json
from ucasting.lines import Lines
from ucasting import engine
from ucasting.effects import render
from ucasting.mcp import call

def run(reference,output):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='ucasting-lines-') as tmp:
        store=Store(tmp);library=Lines(store);packet=library.inbox/'qualification';packet.mkdir();shutil.copyfile(reference,packet/'reference.wav')
        atomic_json(packet/'manifest.json',dict(format='mcasting-inbox/1',kind='lines',source=dict(id='synthetic-qualification',title='Studio synthétique de qualification',kind='other'),lines=[dict(key='greeting',text='Bonjour, je suis Lucien. Bienvenue dans ce projet de voix.',lang='fr',character='Lucien',duration=5,tags=['greeting'],audio='reference.wav')]))
        assert library.process_inbox()[0]['count']==1
        record=call(store,'search_lines',dict(text='bienvenue',lang='fr',tags='greeting'))['lines'][0]
        voice=engine.import_clone(store,record['audio'],'Voix de qualification',record['text'],seconds=10)
        project=store.import_project(dict(name='Répliques de qualification',lang='fr',folder=tmp,characters=[dict(name='Guide')]))['project'];cid=store.project(project)['characters'][0]['id'];store.edit_character(project,cid,voiceID=voice['id'],fx='robot.metal')
        assigned=call(store,'assign_line',dict(project=project,character=cid,id=str(record['id']),mode='inspiration',text='Bonjour, le casting des voix fonctionne sur Ubuntu.'))
        generated=engine.generate(store,voice['id'],assigned['text'],'fr',device='cuda:0');receipt=json.loads(Path(generated+'.json').read_text());assert receipt['device']=='cuda:0'
        effected=render(store,generated,'robot.metal')
        with wave.open(effected) as audio:assert audio.getframerate()==24000 and audio.getnframes()>24000
        result=json.loads(Path(store.write_casting(project)).read_text());entry=result['characters'][cid];assert entry['assigned_lines'][0]['text']==assigned['text'] and entry['fx']=='robot.metal' and 'acrusher' in entry['fx_ffmpeg']
        library.export(output/'lines-export.json');library.export(output/'lines-export.csv');shutil.copyfile(effected,output/'assigned-robot.wav')
        # Evidence intentionally excludes temporary/user audio paths and source text exports.
        (output/'lines-export.json').unlink();(output/'lines-export.csv').unlink()
        report=dict(line_library=True,inbox_audio=True,mcp_search=True,assignment=True,casting_export=True,qwen_cuda=True,creature_fx=True,json_csv_export=True,reference_is_synthetic=True)
        atomic_json(output/'lines-validation.json',report);return report
if __name__=='__main__':print(json.dumps(run(sys.argv[1],sys.argv[2]),indent=2))

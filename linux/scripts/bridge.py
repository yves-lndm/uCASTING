#!/usr/bin/env python3
"""ComfyUI talks to the same isolated engines through one local JSON request."""
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'linux'))
from ucasting import engine
from ucasting.core import Store

def run(request):
    allowed={'base','expressive','chatterbox','omnivoice','fish','sfx','design','transcribe'}
    if request.get('kind') not in allowed:raise ValueError('Moteur inconnu')
    if request['kind']=='transcribe':
        store=Store(request['data_directory']);return engine.transcribe(store,request['ref_audio'],request.get('lang') or None,seconds=request.get('duration',20))
    result=engine._run(request)
    if request.get('output'):Path(request['output']+'.json').write_text(json.dumps(result,indent=2)+'\n')
    return result
if __name__=='__main__':
    request=json.loads(Path(sys.argv[1]).read_text());print(json.dumps(run(request),ensure_ascii=False))

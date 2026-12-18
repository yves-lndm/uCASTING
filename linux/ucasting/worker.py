"""Private PyTorch interpreter: Qwen TTS, Whisper ASR and a real CUDA kernel probe."""
import json
import sys
import time
from pathlib import Path
import torch
MODELS=json.loads((Path(__file__).resolve().parents[1]/'models.json').read_text())

def probe():
    out=dict(torch=torch.__version__,cuda_runtime=torch.version.cuda,available=torch.cuda.is_available())
    if out['available']:
        out.update(name=torch.cuda.get_device_name(0),capability=list(torch.cuda.get_device_capability(0)),architectures=torch.cuda.get_arch_list())
        a=torch.randn(128,128,device='cuda',dtype=torch.bfloat16)
        b=a@a.T; torch.cuda.synchronize()
        out['kernel_ok']=bool(torch.isfinite(b).all().item())
    return out

def device_for(request):
    device=request.get('device','auto'); info=probe()
    if device=='auto':device='cuda:0' if info.get('kernel_ok') else 'cpu'
    if device not in ('cpu','cuda','cuda:0'):raise ValueError('Unsupported device')
    if device.startswith('cuda') and not info.get('kernel_ok'):raise RuntimeError('CUDA probe failed')
    return device

def finish(request,result):
    if request.get('result_json'):Path(request['result_json']).write_text(json.dumps(result,ensure_ascii=False)+'\n')
    print(json.dumps(result,ensure_ascii=False),flush=True)

def transcribe(request,device):
    import soundfile as sf
    import numpy as np
    from transformers import AutoModelForSpeechSeq2Seq,AutoProcessor
    from huggingface_hub import snapshot_download
    m=MODELS['asr']
    audio,sr=sf.read(request['audio'],dtype='float32')
    if sr!=16000 or audio.ndim!=1:raise ValueError('Whisper expects mono audio at 16 kHz')
    if not len(audio) or not np.isfinite(audio).all() or np.sqrt(np.mean(audio**2))<0.0001:raise ValueError('L’extrait est vide ou silencieux.')
    local=request.get('local_model') or snapshot_download(m['repo'],revision=m['revision'],allow_patterns=['*.json','*.safetensors','*.txt','*.model'])
    dtype=torch.float16 if device.startswith('cuda') else torch.float32
    model=AutoModelForSpeechSeq2Seq.from_pretrained(local,dtype=dtype,attn_implementation='sdpa').to(device)
    processor=AutoProcessor.from_pretrained(local)
    inputs=processor(audio,sampling_rate=sr,return_tensors='pt',return_attention_mask=True)
    features=inputs.input_features.to(device,dtype=dtype);mask=inputs.attention_mask.to(device)
    language=request.get('lang')
    with torch.inference_mode():
        if not language:
            token=model.detect_language(input_features=features)[0].item()
            language=processor.tokenizer.convert_ids_to_tokens(token).removeprefix('<|').removesuffix('|>')
        ids=model.generate(input_features=features,attention_mask=mask,task='transcribe',language=language,max_new_tokens=256)
    text=processor.batch_decode(ids,skip_special_tokens=True)[0].strip()
    if not text:raise ValueError('Aucune parole reconnue dans cet extrait.')
    return dict(text=text,language=language,device=device,model=m['repo'],revision=m['revision'],audio_seconds=len(audio)/sr)

def tts(request,device):
    import soundfile as sf
    from qwen_tts import Qwen3TTSModel
    from huggingface_hub import snapshot_download
    r=request;m=MODELS[r['kind']]
    local=request.get('local_model') or snapshot_download(m['repo'],revision=m['revision'])
    model=Qwen3TTSModel.from_pretrained(local,device_map=device,dtype=torch.bfloat16 if device.startswith('cuda') else torch.float32,attn_implementation='sdpa')
    languages={'fr':'French','en':'English','de':'German','es':'Spanish','it':'Italian','pt':'Portuguese','ru':'Russian','zh':'Chinese','ja':'Japanese','ko':'Korean'}
    args=dict(text=r['text'],language=languages[r['lang']],max_new_tokens=max(150,min(2048,len(r['text'])*2)))
    if r['kind']=='design':wavs,sr=model.generate_voice_design(**args,instruct=r['recipe'])
    else:
        if r['lang']=='fr':
            import re
            args['text']=re.sub(r'(?<!\w)[Uu][Nn](?!\w)','1',r['text'])
        if r.get('style'):raise ValueError('Utiliser le mode expressif VoxCPM2 pour appliquer une consigne émotionnelle.')
        wavs,sr=model.generate_voice_clone(**args,ref_audio=r['ref_audio'],ref_text=r['ref_text'])
    dest=Path(r['output']);dest.parent.mkdir(parents=True,exist_ok=True)
    tmp=dest.with_suffix('.tmp.wav');sf.write(tmp,wavs[0],sr);tmp.replace(dest)
    return dict(output=str(dest),device=device,sample_rate=sr,model=m['repo'],revision=m['revision'],mode='faithful')

if __name__=='__main__':
    if sys.argv[1]=='--probe':print(json.dumps(probe(),indent=2));sys.exit(0)
    request=json.loads(Path(sys.argv[1]).read_text());start=time.monotonic();device=device_for(request)
    result=transcribe(request,device) if request['kind']=='transcribe' else tts(request,device)
    result['seconds']=time.monotonic()-start;finish(request,result)

"""Private interpreter entry point: model inference and an actual CUDA kernel probe."""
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

if __name__=='__main__':
    if sys.argv[1]=='--probe': print(json.dumps(probe(),indent=2)); sys.exit(0)
    import soundfile as sf
    from qwen_tts import Qwen3TTSModel
    from huggingface_hub import snapshot_download
    r=json.loads(Path(sys.argv[1]).read_text()); start=time.monotonic()
    device=r.get('device','auto'); info=probe()
    if device=='auto': device='cuda:0' if info.get('kernel_ok') else 'cpu'
    if device.startswith('cuda') and not info.get('kernel_ok'): raise RuntimeError('CUDA probe failed')
    m=MODELS[r['kind']]
    local=snapshot_download(m['repo'],revision=m['revision'])
    model=Qwen3TTSModel.from_pretrained(local,device_map=device,dtype=torch.bfloat16 if device.startswith('cuda') else torch.float32,attn_implementation='sdpa')
    languages={'fr':'French','en':'English','de':'German','es':'Spanish','it':'Italian','pt':'Portuguese','ru':'Russian','zh':'Chinese','ja':'Japanese','ko':'Korean'}
    args=dict(text=r['text'],language=languages[r['lang']],max_new_tokens=max(150,min(2048,len(r['text'])*2)))
    if r['kind']=='design': wavs,sr=model.generate_voice_design(**args,instruct=r['recipe'])
    else:
        text=r['text']
        if r['lang']=='fr':
            import re
            args['text']=re.sub(r'(?<!\w)[Uu][Nn](?!\w)','1',text)
        if r.get('style'): raise ValueError('Qwen Base ne prend pas en charge les émotions ; retirer la consigne pour générer.')
        wavs,sr=model.generate_voice_clone(**args,ref_audio=r['ref_audio'],ref_text=r['ref_text'])
    dest=Path(r['output']); dest.parent.mkdir(parents=True,exist_ok=True)
    tmp=dest.with_suffix('.tmp.wav'); sf.write(tmp,wavs[0],sr); tmp.replace(dest)
    print(json.dumps(dict(output=str(dest),device=device,seconds=time.monotonic()-start,sample_rate=sr)))

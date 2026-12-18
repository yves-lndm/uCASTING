"""VoxCPM2 controllable voice cloning in its own pinned environment."""
import json
import sys
import time
from pathlib import Path
import torch
import soundfile as sf
from huggingface_hub import snapshot_download
from worker import MODELS,device_for,finish

def run(request):
    from voxcpm import VoxCPM
    device=device_for(request);m=MODELS['expressive']
    local=request.get('local_model') or snapshot_download(m['repo'],revision=m['revision'])
    # Denoising and text normalization would download other models; neither is needed here.
    model=VoxCPM.from_pretrained(local,load_denoiser=False,optimize=False,device=device)
    if request.get('seed') is not None:
        torch.manual_seed(int(request['seed']))
        if device.startswith('cuda'):torch.cuda.manual_seed_all(int(request['seed']))
    control=request['instruction'];text=f'({control})'+request['text']
    # Reference-only conditioning permits style control; continuation/prompt_text would fix the original style.
    wav=model.generate(text=text,reference_wav_path=request['ref_audio'],normalize=False,denoise=False,
                       cfg_value=2.0,inference_timesteps=10,max_len=max(200,min(2048,len(request['text'])*10)),retry_badcase_max_times=1)
    sr=model.tts_model.sample_rate;dest=Path(request['output']);dest.parent.mkdir(parents=True,exist_ok=True)
    temp=dest.with_suffix('.tmp.wav');sf.write(temp,wav,sr);temp.replace(dest)
    return dict(output=str(dest),device=device,sample_rate=sr,model=m['repo'],revision=m['revision'],mode='expressive',
                emotion=request['emotion'],instruction=control,reference_audio=request['ref_audio'])
if __name__=='__main__':
    request=json.loads(Path(sys.argv[1]).read_text());start=time.monotonic();result=run(request);result['seconds']=time.monotonic()-start;finish(request,result)

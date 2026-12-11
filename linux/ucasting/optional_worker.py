"""One generation per isolated process; no model objects enter the UI or ComfyUI."""
import json
import sys
import time
from pathlib import Path
import torch
import soundfile as sf
from worker import MODELS,device_for,finish

def run(request):
    key=request['kind'];model_info=MODELS[key];runtime=Path(__import__('os').environ['UCASTING_RUNTIME']);local=runtime/'huggingface/hub'/('models--'+model_info['repo'].replace('/','--'))/'snapshots'/model_info['revision']
    missing=[name for name in model_info['required_files'] if not (local/name).is_file()]
    if missing:raise ValueError('Modèle incomplet : '+key+'. Téléchargez les poids depuis Modèles.')
    device=device_for(request);seed=request.get('seed')
    if seed is not None:torch.manual_seed(int(seed))
    if key=='omnivoice':
        from omnivoice import OmniVoice
        model=OmniVoice.from_pretrained(str(local),device_map=device,dtype=torch.float16 if device.startswith('cuda') else torch.float32,load_asr=False)
        args=dict(text=request['text'],language=request.get('lang'),num_step=16)
        if request.get('ref_audio'):args.update(ref_audio=request['ref_audio'],ref_text=request['ref_text'])
        else:args['instruct']=request.get('recipe','')
        wav=model.generate(**args)[0];sr=model.sampling_rate
    elif key=='chatterbox':
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        model=ChatterboxMultilingualTTS.from_local(str(local),device=device,t3_model='v3')
        converter=model.tokenizer.cangjie_converter
        for entry in json.loads((local/'Cangjie5_TC.json').read_text()):
            word,code=entry.split('\t')[:2];converter.word2cj[word]=code;converter.cj2word.setdefault(code,[]).append(word)
        wav=model.generate(request['text'],language_id=request.get('lang','fr'),audio_prompt_path=request['ref_audio'],exaggeration=float(request.get('exaggeration',.5)),cfg_weight=.5)
        wav=wav.detach().cpu().squeeze(0).numpy();sr=model.sr
    elif key=='sfx':
        # Import is delayed so each backend needs only its own dependencies.
        from stable_audio_3 import StableAudioModel
        from stable_audio_3.model import load_diffusion_cond
        config=json.loads((local/'model_config.json').read_text())
        for conditioning in config['model']['conditioning']['configs']:
            if conditioning['type']=='t5gemma':conditioning['config']['repo_id']=str(local);conditioning['config']['subfolder']='t5gemma-b-b-ul2'
        half=device.startswith('cuda');network=load_diffusion_cond(config,str(local/'model.safetensors'),device=device,model_half=half);network.use_lora=False;network.lora_names=[]
        model=StableAudioModel(network,config,device,half)
        wav=model.generate(prompt=request['text'],duration=float(request.get('duration',5)),seed=int(seed or 0))
        if isinstance(wav,torch.Tensor):wav=wav.detach().cpu().squeeze(0).T.numpy()
        sr=model.model.sample_rate
    else:raise ValueError('Moteur inconnu')
    dest=Path(request['output']);dest.parent.mkdir(parents=True,exist_ok=True);temp=dest.with_suffix('.tmp.wav');sf.write(temp,wav,sr,subtype='PCM_16');temp.replace(dest)
    return dict(output=str(dest),device=device,sample_rate=sr,model=model_info['repo'],revision=model_info['revision'],mode=key,reference_audio=request.get('ref_audio'))
if __name__=='__main__':
    request=json.loads(Path(sys.argv[1]).read_text());start=time.monotonic();result=run(request);result['seconds']=time.monotonic()-start;finish(request,result)

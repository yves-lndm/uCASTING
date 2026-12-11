"""Real Qt -> private backend -> WAV -> Whisper -> compatible casting export."""
import array,json,math,os,tempfile,time,wave
from pathlib import Path
from PySide6.QtWidgets import QApplication
from ucasting.core import Store,atomic_json
from ucasting.ui import App
from ucasting import engine

def run(reference,output):
    os.environ['UCASTING_TEST']='1';app=QApplication.instance() or QApplication([]);output=Path(output);output.mkdir(parents=True,exist_ok=True);results={}
    with tempfile.TemporaryDirectory() as tmp:
        store=Store(tmp);voice=engine.import_clone(store,reference,'Voix synthétique de qualification','Bonjour, je suis Lucien. Bienvenue dans ce projet de voix.',seconds=10)
        project=store.import_project(dict(name='Moteurs optionnels',lang='fr',folder=tmp,characters=[dict(name='Guide')]))['project'];cid=store.project(project)['characters'][0]['id'];store.edit_character(project,cid,voiceID=voice['id'])
        window=App(store);window.show();app.processEvents();text='Bonjour, je suis prêt pour notre nouvelle aventure.'
        for backend in ('omnivoice','chatterbox'):
            window.delivery_mode.setCurrentIndex(window.delivery_mode.findData(backend));window.text.setPlainText(text);window.generate_button.click();deadline=time.monotonic()+240
            while window.busy and time.monotonic()<deadline:app.processEvents();time.sleep(.03)
            assert not window.busy and not window.error,window.error
            if hasattr(window,'player'):window.player.wait(timeout=20)
            path=Path(window.audio);receipt=json.loads(Path(str(path)+'.json').read_text());assert receipt['mode']==backend and receipt['device']=='cuda:0'
            with wave.open(str(path)) as f:sr=f.getframerate();samples=array.array('h',f.readframes(f.getnframes()))
            rms=math.sqrt(sum(v*v for v in samples)/len(samples))/32768;assert sr==24000 and len(samples)>sr and rms>.001
            transcript=engine.transcribe(store,str(path),lang='fr',seconds=15,device='cuda:0')['text'];assert 'bonjour' in transcript.casefold() and 'aventure' in transcript.casefold(),transcript
            window.export_casting();entry=json.loads((Path(tmp)/'casting.json').read_text())['characters'][cid];assert entry['acting_model']==engine.MODELS[backend]['repo']
            results[backend]=dict(cuda=True,ui_generation=True,sample_rate=sr,rms=rms,seconds=len(samples)/sr,recognized_text=transcript,casting_export=True,model=receipt['model'],revision=receipt['revision'])
        window.navigate('sfx');app.processEvents();assert window.sfx_page.isVisible();window.sfx_prompt.setPlainText('A low dragon growl echoing in a cave.');window.sfx_duration.setValue(3);window.generate_sfx();deadline=time.monotonic()+240
        while window.busy and time.monotonic()<deadline:app.processEvents();time.sleep(.03)
        assert not window.busy and not window.error,window.error
        if hasattr(window,'player'):window.player.wait(timeout=20)
        path=Path(window.last_sfx);receipt=json.loads(Path(str(path)+'.json').read_text());assert receipt['device']=='cuda:0' and receipt['mode']=='sfx'
        with wave.open(str(path)) as f:sr=f.getframerate();channels=f.getnchannels();samples=array.array('h',f.readframes(f.getnframes()))
        rms=math.sqrt(sum(v*v for v in samples)/len(samples))/32768;assert sr==44100 and channels==2 and rms>.0001
        window.assign_sfx();window.export_casting();assert Path(json.loads((Path(tmp)/'casting.json').read_text())['characters'][cid]['sfx']).is_file()
        results['sfx']=dict(cuda=True,ui_generation=True,sample_rate=sr,channels=channels,rms=rms,casting_export=True,model=receipt['model'],revision=receipt['revision']);window.close()
    atomic_json(output/'optional-validation.json',results);return results
if __name__=='__main__':
    import sys
    print(json.dumps(run(sys.argv[1],sys.argv[2]),ensure_ascii=False,indent=2))

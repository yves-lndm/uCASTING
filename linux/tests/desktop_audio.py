"""Real audio path through desktop callbacks, sharing the actual engine and store."""
import json
import shutil
import tempfile
import time
import tkinter as tk
from pathlib import Path
from unittest.mock import patch
from mcasting.core import Store
from mcasting.ui import App
ROOT=Path(__file__).resolve().parents[2]

def run():
    with tempfile.TemporaryDirectory() as tmp:
        store=Store(Path(tmp)/'data'); root=tk.Tk();app=App(root,store);root.update()
        with patch('mcasting.ui.simpledialog.askstring',return_value='Test audio Ubuntu'),patch('mcasting.ui.filedialog.askdirectory',return_value=tmp):app.new_project()
        with patch('mcasting.ui.simpledialog.askstring',return_value='Narrateur'):app.add_character()
        cid=app.characters.get_children()[0]; app.characters.selection_set(cid); root.update();app.select_character()
        app.clone_file.set(str(ROOT/'linux/evidence/design.wav'));app.clone_name.set('Lucien — référence synthétique de test');app.transcript.insert('1.0','Bonjour, je suis Lucien. Bienvenue dans ce projet de voix.');app.rights.set(True);app.seconds.set('3.4');app.clone()
        def finish():
            deadline=time.monotonic()+240
            while app.busy and time.monotonic()<deadline:root.update();time.sleep(.05)
            assert not app.busy, 'Audio operation timed out'
        finish()
        clones=[v for v in store.voices() if v.get('refAudio')];assert len(clones)==1
        vid=clones[0]['id']; app.voices.selection_set(vid);app.assign();app.preview();root.update()
        app.player.wait(timeout=20);assert app.player.returncode==0,'Playback failed'
        old=store.voice(vid)['refAudio']; app.voices.selection_set(vid); app.prepare_replacement()
        renamed=Path(tmp)/'reference-renamed.wav'; shutil.copyfile(ROOT/'linux/evidence/design.wav',renamed); app.clone_file.set(str(renamed));app.rights.set(True);app.clone();finish()
        assert store.voice(vid)['id']==vid and store.voice(vid)['refAudio']!=old
        assert store.project(app.project_id)['characters'][0]['voiceID']==vid and not (store.audio/old).exists()
        app.voices.selection_set(vid)
        app.text.delete('1.0','end');app.text.insert('1.0','Le projet de casting est prêt sur Jupiter.');app.generate();finish()
        assert app.audio and Path(app.audio).is_file(); app.player.wait(timeout=20);assert app.player.returncode==0
        with patch('mcasting.ui.filedialog.askdirectory',return_value=tmp):app.export_casting()
        exported=json.loads((Path(tmp)/'casting.json').read_text());entry=exported['characters'][cid]
        assert entry['voice_id']==vid and Path(entry['ref_audio']).exists()
        shutil.copyfile(app.audio,ROOT/'linux/evidence/desktop-generated.wav')
        root.destroy()
        return dict(clone_import=True,reference_replacement=True,casting_preserved_on_replacement=True,reference_playback_exit=0,local_generation=True,generated_playback_exit=0,assignment=True,casting_export=True,engine=entry['engine'])
if __name__=='__main__':print(json.dumps(run(),indent=2))

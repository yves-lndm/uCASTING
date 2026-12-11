"""Actual voice import/replacement/generation/playback through Qt desktop callbacks."""
import json
import os
import shutil
import tempfile
import time
from pathlib import Path
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from ucasting.core import Store
from ucasting.ui import App
ROOT=Path(__file__).resolve().parents[2]
def run():
    os.environ['UCASTING_TEST']='1';application=QApplication.instance() or QApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        store=Store(Path(tmp)/'data');window=App(store);window.show();application.processEvents()
        with patch('ucasting.ui.QInputDialog.getText',return_value=('Test audio Ubuntu',True)),patch('ucasting.ui.QFileDialog.getExistingDirectory',return_value=tmp):window.new_project()
        with patch('ucasting.ui.QInputDialog.getText',return_value=('Narrateur',True)):window.add_character()
        cid=window.character_id;window.clone_file.setText(str(ROOT/'linux/evidence/design.wav'));window.clone_name.setText('Lucien — référence synthétique de test');window.transcript.setPlainText('Bonjour, je suis Lucien. Bienvenue dans ce projet de voix.');window.rights.setChecked(True);window.seconds.setValue(3.4);window.clone()
        def finish():
            deadline=time.monotonic()+240
            while window.busy and time.monotonic()<deadline:application.processEvents();time.sleep(.03)
            assert not window.busy and not window.error,window.error or 'Timed out'
        finish();clones=[v for v in store.voices() if v.get('refAudio')];assert len(clones)==1
        vid=clones[0]['id'];window.assign(vid);window.preview();finish();window.player.wait(timeout=20);assert window.player.returncode==0
        old=store.voice(vid)['refAudio'];window.selected_voice=vid;window.prepare_replacement();renamed=Path(tmp)/'reference-renamed.wav';shutil.copyfile(ROOT/'linux/evidence/design.wav',renamed)
        window.clone_file.setText(str(renamed));window.rights.setChecked(True);window.clone();finish()
        assert store.project(window.project_id)['characters'][0]['voiceID']==vid and store.voice(vid)['refAudio']!=old and not (store.audio/old).exists()
        window.selected_voice=vid;window.text.setPlainText('Le projet de casting est prêt pour la démonstration.');window.generate();finish();window.player.wait(timeout=20);assert window.player.returncode==0
        window.export_casting();entry=json.loads((Path(tmp)/'casting.json').read_text())['characters'][cid];assert entry['voice_id']==vid and Path(entry['ref_audio']).exists()
        shutil.copyfile(window.audio,ROOT/'linux/evidence/desktop-generated.wav');window.close()
        return dict(toolkit='Qt/PySide6',clone_import=True,reference_replacement=True,casting_preserved_on_replacement=True,reference_playback_exit=0,local_generation=True,generated_playback_exit=0,assignment=True,casting_export=True,engine=entry['engine'])
if __name__=='__main__':print(json.dumps(run(),indent=2))

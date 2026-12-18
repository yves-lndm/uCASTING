"""Exercise native Qt widgets and desktop callbacks against temporary data."""
import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import QCoreApplication,QEvent
from PySide6.QtWidgets import QApplication, QMessageBox
from ucasting.core import Store
from ucasting.ui import App

def run():
    os.environ['UCASTING_TEST']='1';application=QApplication.instance() or QApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        store=Store(Path(tmp)/'data');window=App(store);window.resize(1250,800);window.show();application.processEvents()
        assert window.isVisible()
        with patch('ucasting.ui.QInputDialog.getText',return_value=('Projet de démonstration',True)),patch('ucasting.ui.QFileDialog.getExistingDirectory',return_value=tmp):window.new_project()
        with patch('ucasting.ui.QInputDialog.getText',return_value=('Narratrice',True)):window.add_character()
        cid=window.character_id;window.role.setText('Guide');window.lines.setPlainText('Bonjour depuis notre studio.');window.save_character()
        vid=store.voices()[0]['id'];window.assign(vid);application.processEvents()
        assert store.project(window.project_id)['characters'][0]['voiceID']==vid
        assert window.generate_button.isVisible() and window.generate_button.mapTo(window,window.generate_button.rect().bottomRight()).y()<window.height()
        window.delivery_mode.setCurrentIndex(window.delivery_mode.findData('expressive'));window.emotion.setCurrentIndex(window.emotion.findData('happy'))
        window.export_casting();data=json.loads((Path(tmp)/'casting.json').read_text());assert data['format']=='mcasting/1' and data['characters'][cid]['role']=='Guide'
        assert data['characters'][cid]['acting_model']=='openbmb/VoxCPM2' and 'joyful' in data['characters'][cid]['style'], 'Current emotion was not exported'
        spec=store.export_project(window.project_id);path=Path(tmp)/'import.json';path.write_text(json.dumps(spec))
        with patch('ucasting.ui.QFileDialog.getOpenFileName',return_value=(str(path),'')):window.import_file()
        assert len(store.projects())==1 and len(store.projects()[0]['characters'])==1
        window.search.setText('Lucien');assert 0<len(window.filtered_voices())<600
        window.toggle_favorite(vid);assert vid in store.load('favorites',[])
        # Import upstream-compatible Inbox audio through the real asynchronous Qt callback.
        import wave,time
        packet=window.line_store.inbox/'ui-test';packet.mkdir()
        with wave.open(str(packet/'reference.wav'),'w') as f:f.setparams((1,2,24000,0,'NONE',''));f.writeframes(b'\0\0'*4800)
        (packet/'manifest.json').write_text(json.dumps(dict(format='mcasting-inbox/1',kind='lines',source=dict(id='ui-test',title='Studio de test',kind='game'),lines=[dict(key='greeting',text='Écoutez notre nouvelle aventure.',character='Guide',lang='fr',duration=.2,tags=['greeting'],audio='reference.wav')])))
        window.check_inbox()
        deadline=time.monotonic()+15
        while window.busy and time.monotonic()<deadline:application.processEvents();time.sleep(.02)
        assert not window.busy and not window.error,window.error
        window.navigate('lines');window.line_search.setText('ecout');window.refresh_lines();assert window.line_table.rowCount()==1
        record=window.line_results[0]
        with patch('ucasting.lines_ui.QDialog.exec',return_value=1):window.assign_line_dialog(record)
        assert store.project(window.project_id)['characters'][0]['assigned'][0]['text']==record['text']
        window.navigate('casting');window.refresh_assigned_lines();assert window.assigned_container.count()==1
        window.export_casting();assert json.loads((Path(tmp)/'casting.json').read_text())['characters'][cid]['assigned_lines'][0]['source']=='Studio de test'
        exported=Path(tmp)/'repliques.csv'
        with patch('ucasting.lines_ui.QFileDialog.getSaveFileName',return_value=(str(exported),'')):window.export_lines()
        assert exported.is_file() and 'Écoutez' in exported.read_text()
        for page in ['projects' ,'casting','library','cloned','clone','lines','models']:
            window.navigate(page);application.processEvents();assert window.stack.currentWidget().isVisible()
        assert not window.error,window.error
        assert window.library_mode.currentData() == 'auto'
        assert window.delivery_mode.findData('auto') == -1
        trial = store.audio / 'preview' / ('line-' + '1'*24 + '.wav')
        trial.parent.mkdir(exist_ok=True)
        trial.touch()
        window.refresh_cache()
        assert window.cache_button.isEnabled()
        with patch.object(QMessageBox, 'question', return_value=QMessageBox.No):
            window.cache_button.click()
        assert trial.exists() and not window.busy
        with patch.object(QMessageBox, 'question', return_value=QMessageBox.Yes):
            window.cache_button.click()
        deadline = time.monotonic() + 10
        while window.busy and time.monotonic() < deadline:
            application.processEvents()
            time.sleep(.02)
        assert not window.error and not trial.exists() and not window.cache_button.isEnabled()
        from PySide6.QtWidgets import QDialog, QLineEdit
        window.navigate('clone')
        window.clone_file.setText(str(Path(tmp)/'test.wav'))
        with wave.open(window.clone_file.text(),'w') as f:
            f.setparams((1,2,24000,0,'NONE',''))
            f.writeframes(b'\0\0'*48000)
        window.clone_name.setText('Test')
        window.transcript.setPlainText('Bonjour')
        window.clone_person.setText('Alix')
        window.clone_dubber.setText('Lou')
        window.rights.setChecked(True)
        window.clone()
        deadline=time.monotonic()+15
        while window.busy and time.monotonic()<deadline:
            application.processEvents()
            time.sleep(.02)
        assert not window.busy and not window.error,window.error
        window.navigate('cloned')
        window.source_filter.setText('ALIX')
        clone,=window.filtered_voices()
        assert clone['dubber']=='Lou'
        window.pick_voice(clone['id'])
        def edit(dialog):
            assert dialog.findChild(QLineEdit,'person').text()=='Alix'
            dialog.findChild(QLineEdit,'dubber').setText('Camille')
            return QDialog.Accepted
        with patch.object(QDialog,'exec',edit):
            window.edit_voice_profile()
        window.source_filter.setText('camille')
        assert window.filtered_voices()[0]['person']=='Alix'
        window.source_filter.clear()
        if os.environ.get('UCASTING_SCREENSHOTS'):
            directory=Path(os.environ['UCASTING_SCREENSHOTS']);directory.mkdir(parents=True,exist_ok=True);window.resize(1680,1000)
            for page in ['lines','casting']:
                window.navigate(page);window.status.setText('Démonstration avec des données synthétiques.')
                if page=='casting':window.details_tabs.setCurrentIndex(1)
                application.processEvents();window.grab().save(str(directory/('ui-'+page+'.png')))
        result=dict(clone_names=True,preview_controls=True,toolkit='Qt/PySide6',mapped=True,project=True,character=True,assignment=True,export=True,reimport=True,filter=True,favorites=True,seven_pages=True,line_library=True,inbox_import=True,line_assignment=True,assigned_casting_export=True,line_csv_export=True,generation_controls_visible_at_minimum_size=True)
        window.close();QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
        from scroll_smoke import run as scroll_test
        result.update(scroll_test());return result
if __name__=='__main__':print(json.dumps(run(),indent=2))

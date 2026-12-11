"""Exercise native Qt widgets and desktop callbacks against temporary data."""
import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import QCoreApplication,QEvent
from PySide6.QtWidgets import QApplication
from ucasting.core import Store
from ucasting.ui import App

def run():
    os.environ['UCASTING_TEST']='1';application=QApplication.instance() or QApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        store=Store(Path(tmp)/'data');window=App(store);window.resize(1250,800);window.show();application.processEvents()
        assert window.isVisible()
        with patch('ucasting.ui.QInputDialog.getText',return_value=('Test interface Jupiter',True)),patch('ucasting.ui.QFileDialog.getExistingDirectory',return_value=tmp):window.new_project()
        with patch('ucasting.ui.QInputDialog.getText',return_value=('Narratrice',True)):window.add_character()
        cid=window.character_id;window.role.setText('Guide');window.lines.setPlainText('Bonjour depuis Jupiter.');window.save_character()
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
        for page in ['projects','casting','library','cloned','clone','models']:
            window.navigate(page);application.processEvents();assert window.stack.currentWidget().isVisible()
        assert not window.error,window.error
        result=dict(toolkit='Qt/PySide6',mapped=True,project=True,character=True,assignment=True,export=True,reimport=True,filter=True,favorites=True,six_pages=True,generation_controls_visible_at_minimum_size=True)
        window.close();QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete);return result
if __name__=='__main__':print(json.dumps(run(),indent=2))

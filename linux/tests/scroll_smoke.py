"""Regression: selection must not move any casting scrollbar or reorder voices."""
import tempfile
from pathlib import Path
from PySide6.QtCore import QCoreApplication,QEvent
from PySide6.QtWidgets import QApplication,QPushButton
from ucasting.core import Store
from ucasting.ui import App

def run():
    application=QApplication.instance() or QApplication([])
    def events():
        for _ in range(5):application.processEvents();QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
    with tempfile.TemporaryDirectory() as tmp:
        store=Store(Path(tmp)/'data');voices=store.voices();spec=dict(name='Défilement',lang='fr',characters=[dict(name=f'Personnage {i}',role='Rôle',lines=['Bonjour'],casting=dict(voice_id=voices[i%2]['id'])) for i in range(40)])
        pid=store.import_project(spec)['project'];window=App(store);window.resize(1680,1000);window.show();window.details_tabs.setCurrentIndex(1);events()
        areas=[window.char_scroll,window.voice_scroll,window.details_tabs.currentWidget()]
        for area in areas:area.verticalScrollBar().setValue(min(300,area.verticalScrollBar().maximum()))
        events();before=[a.verticalScrollBar().value() for a in areas];assert before[0]>0 and before[1]>0
        original_order=[v['id'] for v in window.filtered_voices()]
        chars=store.project(pid)['characters']
        for c in chars[3:7]:
            window.select_character(c['id']);events();after=[a.verticalScrollBar().value() for a in areas]
            assert after==before,dict(operation='select_character',before=before,after=after)
            assert [v['id'] for v in window.filtered_voices()]==original_order
        # Clicking/focusing a voice's button used to transfer focus to a newly
        # rebuilt descendant at the bottom, causing QScrollArea.ensureVisible.
        widget=window.voice_grid.itemAt(3).widget();control=widget.findChildren(QPushButton)[-1];control.setFocus();events()
        before=window.voice_scroll.verticalScrollBar().value();window.pick_voice(voices[10]['id']);events()
        assert window.voice_scroll.verticalScrollBar().value()==before
        assert [v['id'] for v in window.filtered_voices()]==original_order
        window.close();events();return dict(selection_scroll_stable=True,voice_order_stable=True,character_count=40)
if __name__=='__main__':
    import json,os
    os.environ['UCASTING_TEST']='1';print(json.dumps(run(),indent=2))

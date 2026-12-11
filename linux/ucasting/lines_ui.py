"""Native Qt line search, Inbox and character assignments."""
from pathlib import Path
from PySide6.QtCore import Qt,QTimer,QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QComboBox,QLineEdit,QPlainTextEdit,QCheckBox,QFileDialog,QMessageBox,QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QDialog,QDialogButtonBox)
from .lines import Lines,TAGS,KINDS
from .widgets import label,button,panel,row,scroll,clear
from . import engine

class LinesUI:
    def build_lines(self):
        self.line_store=Lines(self.store);self.line_limit=100
        page=QWidget();layout=QVBoxLayout(page);layout.setContentsMargins(0,0,0,0);layout.setSpacing(14)
        top,tl=row();self.line_search=QLineEdit();self.line_search.setPlaceholderText('Chercher des mots, accents ignorés…');tl.addWidget(self.line_search,1)
        tl.addWidget(button('Importer…',self.guard(self.import_lines),'ghost','import'));tl.addWidget(button('Boîte de réception',self.open_inbox,'ghost','folder'));tl.addWidget(button('Exporter…',self.guard(self.export_lines),'primary','export'));layout.addWidget(top)
        filters,fl=panel('SoftCard',14,8);fr,rl=row();self.line_source=QComboBox();self.line_source.addItem('Toutes les sources','');rl.addWidget(self.line_source,2)
        self.line_language=QLineEdit();self.line_language.setPlaceholderText('Langue : fr, en…');self.line_language.setMaximumWidth(150);rl.addWidget(self.line_language)
        self.line_speaker=QLineEdit();self.line_speaker.setPlaceholderText('Personnage d’origine…');rl.addWidget(self.line_speaker,1)
        self.line_duration=QComboBox()
        for title,data in [('Toute durée',(None,None)),('Moins de 2 s',(None,2)),('De 2 à 6 s',(2,6)),('6 s et plus',(6,None))]:self.line_duration.addItem(title,data)
        rl.addWidget(self.line_duration);fl.addWidget(fr)
        tags,tt=row(14);self.line_tags={}
        for key,title in TAGS.items():
            check=QCheckBox(title);check.stateChanged.connect(self.refresh_lines);tt.addWidget(check);self.line_tags[key]=check
        tt.addStretch();fl.addWidget(tags);layout.addWidget(filters)
        counts,cc=row();self.line_count=label('Aucune réplique','Muted');cc.addWidget(self.line_count,1);cc.addWidget(button('Supprimer la sélection',self.guard(self.delete_lines),'ghost','trash'));cc.addWidget(button('Retirer la source',self.guard(self.delete_line_source),'ghost','trash'));layout.addWidget(counts)
        self.line_table=QTableWidget(0,5);self.line_table.setHorizontalHeaderLabels(['Réplique','Origine','Langue / durée','Étiquettes','Actions']);self.line_table.setWordWrap(True);self.line_table.setAlternatingRowColors(True)
        self.line_table.setSelectionBehavior(QAbstractItemView.SelectRows);self.line_table.setSelectionMode(QAbstractItemView.ExtendedSelection);self.line_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.line_table.verticalHeader().hide();header=self.line_table.horizontalHeader();header.setSectionResizeMode(0,QHeaderView.Stretch);header.setSectionResizeMode(1,QHeaderView.ResizeToContents);header.setSectionResizeMode(2,QHeaderView.ResizeToContents);header.setSectionResizeMode(3,QHeaderView.ResizeToContents);header.setSectionResizeMode(4,QHeaderView.Fixed);self.line_table.setColumnWidth(4,225);layout.addWidget(self.line_table,1)
        self.line_more=button('Afficher davantage',self.more_lines,'ghost');layout.addWidget(self.line_more)
        layout.addWidget(label('Les paquets mcasting-inbox/1 sont importés automatiquement. Les audios restent locaux.','Small',True));self.lines_page=page;self.stack.addWidget(page)
        self.line_debounce=QTimer(self);self.line_debounce.setSingleShot(True);self.line_debounce.setInterval(180);self.line_debounce.timeout.connect(self.guard(self.refresh_lines))
        for field in (self.line_search,self.line_language,self.line_speaker):field.textChanged.connect(lambda *_:self.line_debounce.start())
        self.line_source.currentIndexChanged.connect(self.refresh_lines);self.line_duration.currentIndexChanged.connect(self.refresh_lines)
        self.inbox_timer=QTimer(self);self.inbox_timer.setInterval(4000);self.inbox_timer.timeout.connect(self.guard(self.check_inbox));self.inbox_timer.start();QTimer.singleShot(500,self.guard(self.check_inbox))
    def line_query(self):
        low,high=self.line_duration.currentData()
        return dict(text=self.line_search.text(),sources=[self.line_source.currentData()] if self.line_source.currentData() else [],character=self.line_speaker.text(),lang=self.line_language.text().strip().lower(),tags=[key for key,check in self.line_tags.items() if check.isChecked()],min_duration=low,max_duration=high)
    def reload_line_sources(self):
        selected=self.line_source.currentData();self.line_source.blockSignals(True);self.line_source.clear();self.line_source.addItem('Toutes les sources','')
        for source in self.line_store.sources():self.line_source.addItem(f'{source["title"]} · {source["count"]}',source['id'])
        self.line_source.setCurrentIndex(max(0,self.line_source.findData(selected)));self.line_source.blockSignals(False);self.refresh_lines()
    def refresh_lines(self,*_):
        if not hasattr(self,'line_table'):return
        for index in range(self.line_table.rowCount()):
            old=self.line_table.cellWidget(index,4)
            if old:old.hide();self.line_table.removeCellWidget(index,4);old.deleteLater()
        self.line_table.clearContents()
        result=self.line_store.search(**self.line_query(),limit=self.line_limit);self.line_results=result['lines'];self.line_count.setText(f'{result["total"]} répliques trouvées · {len(self.line_results)} affichées');self.line_table.setRowCount(len(self.line_results))
        assignments={}
        for p in self.store.projects():
            for c in p['characters']:
                for a in c.get('assigned',[]):assignments.setdefault((a.get('source'),a.get('key')),[]).append(c['name'])
        for index,record in enumerate(self.line_results):
            text=record['text'] or '— Texte non renseigné —';names=assignments.get((record['sourceTitle'],record['key']),[])
            if names:text+='\n→ '+', '.join(names)
            values=[text,(record['character'] or 'Personnage inconnu')+'\n'+record['sourceTitle'],(record['lang'].upper() or '—')+f' · {record["duration"]:.1f} s',' · '.join(TAGS.get(t,t) for t in record['tags'])]
            for column,value in enumerate(values):self.line_table.setItem(index,column,QTableWidgetItem(value))
            actions,al=row(5);play=button('Écouter',self.guard(lambda r=record:self.play_line(r)),'ghost','play');play.setEnabled(bool(record['audio']));al.addWidget(play);al.addWidget(button('Attribuer…',self.guard(lambda r=record:self.assign_line_dialog(r)),'primary'));self.line_table.setCellWidget(index,4,actions);self.line_table.setRowHeight(index,90)
        self.line_more.setVisible(result['total']>len(self.line_results))
    def more_lines(self):self.line_limit=min(2000,self.line_limit+100);self.refresh_lines()
    def open_inbox(self):QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.line_store.inbox)))
    def import_lines(self):
        path,_=QFileDialog.getOpenFileName(self,'Importer des répliques ou un paquet','','Répliques (*.json *.csv)')
        if not path:return
        self.work(lambda:self.line_store.import_file(path),self.inbox_ready,'Import des répliques dans la bibliothèque locale…')
    def check_inbox(self):
        if self.busy:return
        ready=any(p.is_dir() and not p.is_symlink() and not p.name.startswith('.') and p.name!='failed' and (p/'manifest.json').is_file() for p in self.line_store.inbox.iterdir())
        if ready:self.work(self.line_store.process_inbox,self.inbox_ready,'Import de la boîte de réception locale…')
    def inbox_ready(self,results):
        self.reload_line_sources();self.refresh_voices();self.status.setText(f'{sum(r["count"] for r in results)} éléments importés.' if results else 'Aucun paquet importé. Les erreurs sont dans Inbox/failed.')
    def export_lines(self):
        path,_=QFileDialog.getSaveFileName(self,'Exporter les résultats filtrés','repliques.json','JSON (*.json);;CSV (*.csv)')
        if path:self.status.setText(f'{self.line_store.export(path,**self.line_query())} répliques exportées : '+path)
    def delete_lines(self):
        ids=[self.line_results[index.row()]['id'] for index in self.line_table.selectionModel().selectedRows()]
        if not ids:raise ValueError('Sélectionnez les répliques à retirer.')
        if QMessageBox.question(self,'Retirer les répliques',f'Retirer {len(ids)} répliques de la base ? Les attributions existantes sont conservées.')!=QMessageBox.Yes:return
        self.line_store.remove(ids=ids);self.reload_line_sources()
    def delete_line_source(self):
        source=self.line_source.currentData()
        if not source:raise ValueError('Choisissez une source dans le filtre.')
        if QMessageBox.question(self,'Retirer la source','Retirer toutes les répliques de cette source ? Les attributions existantes sont conservées.')!=QMessageBox.Yes:return
        self.line_store.remove(source=source);self.reload_line_sources()
    def play_line(self,record):
        if not record.get('audio') or not Path(record['audio']).is_file():raise ValueError('Audio absent pour cette réplique.')
        self.audio=record['audio'];self.play()
    def assign_line_dialog(self,record):
        projects=self.store.projects()
        if not projects:raise ValueError('Créez un projet avec au moins un personnage.')
        dialog=QDialog(self);dialog.setWindowTitle('Attribuer une réplique');dialog.resize(580,450);layout=QVBoxLayout(dialog);layout.addWidget(label(record['text'],'Name',True))
        project=QComboBox();character=QComboBox()
        for p in projects:project.addItem(p['name'],p['id'])
        project.setCurrentIndex(max(0,project.findData(self.project_id)))
        def changed():
            character.clear()
            for c in self.store.project(project.currentData())['characters']:character.addItem(c['name'],c['id'])
            character.setCurrentIndex(max(0,character.findData(self.character_id)))
        project.currentIndexChanged.connect(changed);changed()
        layout.addWidget(label('Projet / personnage','Muted'));layout.addWidget(project);layout.addWidget(character)
        mode=QComboBox();mode.addItem('Inspiration · texte adapté','inspiration');mode.addItem('Texte original','original');layout.addWidget(mode)
        text=QPlainTextEdit(record['text']);layout.addWidget(text);mode.currentIndexChanged.connect(lambda:text.setEnabled(mode.currentData()=='inspiration'))
        layout.addWidget(label('Conservez les droits et la provenance des extraits que vous utilisez.','Small',True))
        controls=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel);controls.accepted.connect(dialog.accept);controls.rejected.connect(dialog.reject);layout.addWidget(controls)
        if dialog.exec()!=QDialog.Accepted:return
        self.line_store.assign(project.currentData(),character.currentData(),record['id'],mode.currentData(),text.toPlainText());self.refresh_lines()
        if self.project_id==project.currentData() and self.character_id==character.currentData():self.refresh_assigned_lines()
        self.status.setText('Réplique attribuée à '+character.currentText())
    def build_assigned_lines(self,layout):
        layout.addWidget(label('RÉPLIQUES ATTRIBUÉES','Section'));self.assigned_container=QVBoxLayout();layout.addLayout(self.assigned_container)
        layout.addWidget(button('Chercher dans la base',lambda:self.navigate('lines'),'ghost','search'))
    def refresh_assigned_lines(self):
        if not hasattr(self,'assigned_container'):return
        clear(self.assigned_container)
        c=next((c for c in self.store.project(self.project_id)['characters'] if c['id']==self.character_id),None) if self.project_id else None
        if not c or not c.get('assigned'):self.assigned_container.addWidget(label('Aucune réplique attribuée.','Small'));return
        for entry in c['assigned']:
            card,cl=panel('SoftCard',10,7);cl.addWidget(label(entry['text'],'Muted',True));cl.addWidget(label((entry.get('source') or '')+' · '+entry['mode'],'Small'))
            actions,al=row(5);original=button('Original',self.guard(lambda r=entry:self.play_line(r)),'ghost','play');original.setEnabled(bool(entry.get('audio')));al.addWidget(original);al.addWidget(button('Retirer',self.guard(lambda key=entry['id']:self.unassign_line(key)),'ghost','trash'));cl.addWidget(actions)
            cl.addWidget(button('Avec la voix du personnage',self.guard(lambda r=entry:self.generate_assigned(r)),'primary','play'));self.assigned_container.addWidget(card)
    def unassign_line(self,key):self.line_store.unassign(self.project_id,self.character_id,key);self.refresh_assigned_lines()
    def generate_assigned(self,entry):
        c=next(c for c in self.store.project(self.project_id)['characters'] if c['id']==self.character_id)
        if not c.get('voiceID'):raise ValueError('Attribuez d’abord une voix au personnage.')
        self.selected_voice=c['voiceID']
        self.text.setPlainText(entry['text'])
        if entry.get('emotion'):self.style.setText(entry['emotion']);self.delivery_mode.setCurrentIndex(1)
        self.generate()

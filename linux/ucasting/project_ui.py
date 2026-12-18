"""Project and cloned voice management shared by the Qt pages."""
import json
from pathlib import Path
from PySide6.QtWidgets import QDialog,QVBoxLayout,QDialogButtonBox,QLineEdit,QComboBox,QPlainTextEdit,QFileDialog,QInputDialog,QMessageBox
from .catalog import LANGUAGES
from .core import atomic_json
from .widgets import label
from .lines import KINDS

class ProjectUI:
    def project_settings(self):
        if not self.project_id:raise ValueError('Choisissez un projet.')
        p=self.store.project(self.project_id);dialog=QDialog(self);dialog.setWindowTitle('Réglages du projet');dialog.resize(500,350);layout=QVBoxLayout(dialog)
        name=QLineEdit(p['name']);folder=QLineEdit(p.get('folder',''));main=QComboBox();second=QComboBox();second.addItem('Aucune',None)
        for code,info in LANGUAGES.items():main.addItem(info['native'],code);second.addItem(info['native'],code)
        main.setCurrentIndex(main.findData(p['lang']));second.setCurrentIndex(max(0,second.findData(p['langs'][1] if len(p['langs'])>1 else None)))
        for title,field in [('Nom',name),('Dossier du casting',folder),('Langue principale',main),('Deuxième langue',second)]:layout.addWidget(label(title,'Muted'));layout.addWidget(field)
        controls=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel);controls.accepted.connect(dialog.accept);controls.rejected.connect(dialog.reject);layout.addWidget(controls)
        if dialog.exec()!=QDialog.Accepted:return
        if not name.text().strip() or not Path(folder.text()).is_absolute():raise ValueError('Nom et dossier absolu requis.')
        if any(other['id']!=p['id'] and other['name'].casefold()==name.text().strip().casefold() for other in self.store.projects()):raise ValueError('Ce nom de projet existe déjà.')
        languages=[main.currentData()]+([second.currentData()] if second.currentData() else []);self.store.set_languages(p['id'],languages)
        with self.store.lock():
            projects=self.store.projects();project=next(project for project in projects if project['id']==p['id']);project.update(name=name.text().strip(),folder=folder.text());self.store.save('projects',projects)
        self.refresh_projects();self.status.setText('Projet enregistré. Les dialogues de chaque langue sont conservés.')
    def export_project_file(self):
        if not self.project_id:raise ValueError('Choisissez un projet.')
        path,_=QFileDialog.getSaveFileName(self,'Exporter le projet','projet.json','JSON (*.json)')
        if path:atomic_json(path,self.store.export_project(self.project_id));self.status.setText('Projet exporté : '+path)
    def delete_project(self):
        if not self.project_id:raise ValueError('Choisissez un projet.')
        if QMessageBox.question(self,'Supprimer le projet','Supprimer ce projet de uCASTING ? Le dossier exporté et les voix sont conservés.')!=QMessageBox.Yes:return
        self.store.remove_project(self.project_id);self.project_id=None;self.character_id=None;self.refresh_projects();self.navigate('projects')
    def edit_voice_profile(self):
        if not self.selected_voice:raise ValueError('Choisissez une voix clonée.')
        v=self.store.voice(self.selected_voice)
        if not v.get('refAudio'):raise ValueError('Choisissez une voix clonée.')
        dialog=QDialog(self);dialog.setWindowTitle('Fiche de la voix');dialog.resize(500,420);layout=QVBoxLayout(dialog);fields={}
        for key,title in [('name','Nom'),('character','Personnage d’origine'),('person','Personne clonée'),('dubber','Comédien de doublage'),('source','Source'),('tags','Étiquettes, séparées par une virgule')]:
            value=', '.join(v.get('tags',[])) if key=='tags' else v.get(key,'');field=QLineEdit(value or '');field.setObjectName(key);fields[key]=field;layout.addWidget(label(title,'Muted'));layout.addWidget(field)
        kind=QComboBox()
        for key,title in KINDS.items():kind.addItem(title,key)
        kind.setCurrentIndex(max(0,kind.findData(v.get('source_kind','other'))));layout.addWidget(label('Type de source','Muted'));layout.addWidget(kind)
        gender=QComboBox()
        for key,title in [('man','Homme'),('woman','Femme'),('child','Enfant'),('animal','Animal'),('creature','Créature')]:gender.addItem(title,key)
        gender.setCurrentIndex(max(0,gender.findData(v['gender'])));layout.addWidget(label('Genre','Muted'));layout.addWidget(gender)
        controls=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel);controls.accepted.connect(dialog.accept);controls.rejected.connect(dialog.reject);layout.addWidget(controls)
        if dialog.exec()!=QDialog.Accepted:return
        values={key:field.text().strip() for key,field in fields.items()};values['tags']=[t.strip() for t in values['tags'].split(',') if t.strip()];values.update(source_kind=kind.currentData(),gender=gender.currentData());self.store.update_voice(v['id'],**values);self.update_voice_profile(self.store.voice(v['id']));self.refresh_voices()
    def delete_voice_profile(self):
        if not self.selected_voice:raise ValueError('Choisissez une voix clonée.')
        if QMessageBox.question(self,'Supprimer la voix','Retirer cette voix clonée de la bibliothèque ?')!=QMessageBox.Yes:return
        self.store.remove_voice(self.selected_voice);self.selected_voice=None;self.refresh_voices();self.refresh_clones();self.status.setText('Voix retirée. Les fichiers restent conservés pour permettre un retour arrière.')

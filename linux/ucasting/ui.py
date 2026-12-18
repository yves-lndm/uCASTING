"""uCASTING: native Qt desktop, shared project formats and local engine."""
from contextlib import ExitStack
import json
import os
import queue
import threading
from pathlib import Path
from PySide6.QtCore import Qt, QTimer, QSize
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtGui import QFont, QDesktopServices, QIcon
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QFrame,QVBoxLayout,QHBoxLayout,QGridLayout,
    QStackedWidget,QLineEdit,QPlainTextEdit,QComboBox,QTabWidget,QSplitter,QFileDialog,QInputDialog,
    QMessageBox,QCheckBox,QDoubleSpinBox,QProgressBar,QButtonGroup,QSizePolicy)
from . import __version__, engine, media
from .catalog import LANGUAGES, sample_text
from .core import Store,atomic_json
from .style import STYLE
from .delivery import EMOTIONS
from .backends import TITLES,ADDONS,interpreter,DELIVERY_MODELS
from .lines_ui import LinesUI
from .project_ui import ProjectUI
from .effects import PRESETS,render
from .widgets import icon,label,badge,button,panel,row,scroll,clear,ClickCard,Waveform,preserve_scroll

GENDERS={'man':'Homme','woman':'Femme','child':'Enfant','animal':'Animal','creature':'Créature'}
TONES={'dry and deadpan':'Sèche, pince-sans-rire','warm and friendly':'Chaleureuse et amicale','gruff and tired':'Bourrue et fatiguée','cheerful and bright':'Joyeuse et lumineuse','calm and soothing':'Calme et apaisante','authoritative':'Autoritaire','mischievous':'Espiègle','melancholic':'Mélancolique','nervous and fast-talking':'Nerveuse et rapide','pompous and theatrical':'Théâtrale','custom':'Voix clonée'}
AGES={'young':'Jeune','adult':'Adulte','mature':'Mature','senior':'Senior','kid':'Enfant','n/a':'Imaginaire'}

class App(LinesUI,ProjectUI,QMainWindow):
    def __init__(self,store=None):
        super().__init__();self.store=store or Store();self.project_id=self.store.load('ui-state',{}).get('project');self.character_id=None;self.selected_voice=None
        self.player=QMediaPlayer(self);self.audio_output=QAudioOutput(self);self.player.setAudioOutput(self.audio_output)
        self.player.playbackStateChanged.connect(self.update_playback_controls);self.player.errorOccurred.connect(self.playback_error)
        self.audio=None;self.busy=False;self.jobs=queue.Queue();self.error=None;self.replacing=None;self.page='casting';self.limit=24
        self.favorites=set(self.store.load('favorites',[]));self.gender='';self.favorites_only=False;self.compact=False
        self.setAcceptDrops(True);self.setWindowTitle('uCASTING · Ubuntu');self.resize(1680,1000);self.setMinimumSize(1250,800)
        self.setStyleSheet(STYLE)
        asset=Path(__file__).resolve().parents[2]/'assets/ucasting.png'
        if asset.exists():self.setWindowIcon(QIcon(str(asset)))
        root=QWidget();root.setObjectName('Root');self.setCentralWidget(root);outer=QVBoxLayout(root);outer.setContentsMargins(0,0,0,0);outer.setSpacing(0)
        top=QFrame();top.setObjectName('Topbar');top.setFixedHeight(68);t=QHBoxLayout(top);t.setContentsMargins(26,0,26,0)
        brand=label('uCASTING');brand.setTextFormat(Qt.RichText);brand.setText('<span style="color:#ed956f">u</span>CASTING');brand.setStyleSheet('font-size:23px;font-weight:750;color:#f4f6fb;');t.addWidget(brand)
        t.addWidget(badge('UBUNTU','blue'));t.addStretch();t.addWidget(badge('●  MCP · stdio','green'))
        t.addWidget(label('Qwen3-TTS  ·  100 % local','Muted'));outer.addWidget(top)
        body,bl=row(0);outer.addWidget(body,1)
        sidebar=QFrame();sidebar.setObjectName('Sidebar');sidebar.setFixedWidth(224);sl=QVBoxLayout(sidebar);sl.setContentsMargins(18,30,18,18);sl.setSpacing(7)
        sl.addWidget(label('VOTRE STUDIO VOCAL','Section'));sl.addSpacing(15)
        self.nav={}
        for key,text,ico in [('projects','Projets','projects'),('casting','Casting','casting'),('library','Bibliothèque de voix','voices'),('cloned','Voix clonées','clone'),('clone','Cloner une voix','clone'),('lines','Répliques','voices'),('sfx','Bruitages','voices'),('models','Modèles et réglages','models')]:
            b=button(text,lambda k=key:self.navigate(k),'nav',ico);b.setCheckable(True);sl.addWidget(b);self.nav[key]=b
        sl.addSpacing(30);sl.addWidget(label('PROJET ACTIF','Section'));self.project_combo=QComboBox();self.project_combo.setMinimumWidth(0);sl.addWidget(self.project_combo)
        self.project_combo.currentIndexChanged.connect(self.select_project)
        sl.addWidget(button('Réglages du projet',self.guard(self.project_settings),'ghost'));sl.addWidget(button('Exporter le projet',self.guard(self.export_project_file),'ghost'));sl.addWidget(button('Supprimer le projet',self.guard(self.delete_project),'ghost'))
        sl.addSpacing(20);sl.addWidget(label('LANGUE D’ÉCOUTE','Section'));self.lang=QComboBox()
        for code,info in LANGUAGES.items():self.lang.addItem(code.upper()+'  ·  '+info['native'],code)
        self.lang.currentIndexChanged.connect(self.refresh_voices);sl.addWidget(self.lang);sl.addStretch()
        state,st=panel('SoftCard',13,5);self.compute=label('●  Calcul disponible');self.compute.setStyleSheet('color:#74d7aa;font-size:12px;');st.addWidget(self.compute)
        st.addWidget(label('Une génération à la fois','Small'));sl.addWidget(state);sl.addWidget(label('uCASTING  '+__version__,'Small'));sidebar.setFixedWidth(216);sidebar_scroll=scroll(sidebar);sidebar_scroll.setFixedWidth(224);bl.addWidget(sidebar_scroll)
        work=QWidget();wl=QVBoxLayout(work);wl.setContentsMargins(26,25,26,12);wl.setSpacing(18);bl.addWidget(work,1)
        heading,hl=row(10);titlecol=QWidget();tl=QVBoxLayout(titlecol);tl.setContentsMargins(0,0,0,0);tl.setSpacing(5)
        self.title=label('Casting','Title');self.subtitle=label('Donnez une voix à vos personnages.','Muted');tl.addWidget(self.title);tl.addWidget(self.subtitle);hl.addWidget(titlecol,1)
        self.folder_button=button('Dossier',self.guard(self.open_folder),'ghost','folder');hl.addWidget(self.folder_button)
        self.import_button=button('Importer',self.guard(self.import_file),'ghost','import');hl.addWidget(self.import_button);self.export_button=button('Écrire casting.json',self.guard(self.export_casting),'primary','export');hl.addWidget(self.export_button);wl.addWidget(heading)
        self.stack=QStackedWidget();wl.addWidget(self.stack,1)
        self.build_casting();self.build_projects();self.build_clone();self.build_models();self.build_lines();self.build_sfx()
        foot,fl=row();self.pause_button=button('Pause',self.toggle_playback,'ghost');self.pause_button.setEnabled(False);fl.addWidget(self.pause_button)
        self.stop_button=button('Arrêter',self.player.stop,'ghost');self.stop_button.setEnabled(False);fl.addWidget(self.stop_button)
        self.status=label('Prêt. Tout reste sur cet ordinateur.','Small');fl.addWidget(self.status,1)
        self.progress=QProgressBar();self.progress.setRange(0,0);self.progress.setFixedWidth(150);self.progress.hide();fl.addWidget(self.progress);wl.addWidget(foot)
        self.timer=QTimer(self);self.timer.timeout.connect(self.poll);self.timer.start(100)
        self.refresh_projects();self.refresh_voices();self.navigate('casting')
    def guard(self,fn):
        def wrapped():
            try:return fn()
            except Exception as e:self.fail(e)
        return wrapped
    def fail(self,error):
        self.error=str(error);self.status.setText(str(error))
        if not os.environ.get('UCASTING_TEST'):QMessageBox.warning(self,'uCASTING',str(error))
    def build_casting(self):
        self.cast_page=QWidget();self.cast_layout=QHBoxLayout(self.cast_page);self.cast_layout.setContentsMargins(0,0,0,0);self.cast_layout.setSpacing(16)
        self.character_panel=QWidget();cl=QVBoxLayout(self.character_panel);cl.setContentsMargins(0,0,0,0);cl.setSpacing(12)
        cr,crl=row();crl.addWidget(label('PERSONNAGES','Section'));crl.addStretch();self.cast_count=badge('0 / 0');crl.addWidget(self.cast_count);cl.addWidget(cr)
        self.char_container=QWidget();self.char_layout=QVBoxLayout(self.char_container);self.char_layout.setContentsMargins(0,0,3,0);self.char_layout.setSpacing(9)
        self.char_scroll=scroll(self.char_container);cl.addWidget(self.char_scroll,1);cl.addWidget(button('Ajouter un personnage',self.guard(self.add_character),'success','plus'))
        self.character_panel.setMinimumWidth(245);self.character_panel.setMaximumWidth(330);self.cast_layout.addWidget(self.character_panel,3)
        self.detail_panel=QWidget();dl=QVBoxLayout(self.detail_panel);dl.setContentsMargins(0,0,0,0);dl.setSpacing(12)
        dl.addWidget(label('DIRECTION VOCALE','Section'));self.details_tabs=QTabWidget();dl.addWidget(self.details_tabs,1)
        detail,dt=panel();self.character_title=label('Choisissez un personnage','Name');self.character_title.setWordWrap(True);dt.addWidget(self.character_title)
        self.character_role=label('Sélectionnez un personnage pour écouter et attribuer sa voix.','Muted',True);dt.addWidget(self.character_role)
        self.assigned_badge=badge('Aucune voix attribuée');dt.addWidget(self.assigned_badge);dt.addSpacing(10);dt.addWidget(label('INTENTION DE JEU','Section'))
        self.style=QLineEdit();self.style.setPlaceholderText('Ex. posée, basse, un peu fatiguée');dt.addWidget(self.style)
        self.delivery_mode,self.emotion,self.delivery_hint=self.delivery_controls(dt,self.style)
        dt.addSpacing(8);dt.addWidget(label('RÉPLIQUE À ÉCOUTER','Section'))
        self.text=QPlainTextEdit();self.text.setPlaceholderText('Écrivez une réplique…');self.text.setPlainText('Bonjour, bienvenue dans notre nouveau projet.');self.text.setMinimumHeight(85);self.text.setMaximumHeight(150);dt.addWidget(self.text)
        self.generate_button=button('Générer la réplique',self.guard(self.generate),'primary','voices');dl.addWidget(self.generate_button)
        dl.addWidget(button('Réécouter le dernier audio',self.guard(self.play),'ghost','play'));dt.addSpacing(8)
        self.voice_hint=label('Choisissez une voix dans la bibliothèque.','Muted',True);dt.addWidget(self.voice_hint);dt.addStretch()
        dt.addWidget(button('Retirer la voix du personnage',self.guard(self.unassign),'ghost'))
        self.details_tabs.addTab(scroll(detail),'Choisir une voix')
        form,ff=panel();ff.addWidget(label('FICHE DU PERSONNAGE','Section'));self.name=QLineEdit();self.role=QLineEdit();self.lines=QPlainTextEdit();self.lines.setMinimumHeight(100);self.notes=QPlainTextEdit();self.notes.setMaximumHeight(100);self.fx=QComboBox();self.fx.addItem('Aucun effet',None)
        for key,values in PRESETS.items():self.fx.addItem(values[0],key)
        for title,field in [('Nom',self.name),('Rôle',self.role),('Répliques · une par ligne',self.lines),('Notes',self.notes),('Effet créature / animal',self.fx)]:ff.addWidget(label(title,'Muted'));ff.addWidget(field)
        self.build_assigned_lines(ff)
        ff.addWidget(button('Enregistrer',self.guard(self.save_character),'primary','check'));ff.addWidget(button('Supprimer ce personnage',self.guard(self.remove_character),'ghost','trash'));ff.addStretch();self.details_tabs.addTab(scroll(form),'Fiche')
        self.detail_panel.setMinimumWidth(300);self.detail_panel.setMaximumWidth(410);self.cast_layout.addWidget(self.detail_panel,4)
        self.library_panel=QWidget();vl=QVBoxLayout(self.library_panel);vl.setContentsMargins(0,0,0,0);vl.setSpacing(12)
        lr,lrl=row();lrl.addWidget(label('BIBLIOTHÈQUE DE VOIX','Section'));lrl.addStretch();self.voice_count=label('600 voix','Small');lrl.addWidget(self.voice_count);vl.addWidget(lr)
        filters,fs=panel('SoftCard',15,10);self.search=QLineEdit();self.search.setPlaceholderText('Chercher une voix, une tonalité…');self.search.addAction(icon('search'),QLineEdit.LeadingPosition);self.search.textChanged.connect(self.refresh_voices);fs.addWidget(self.search)
        chips=QGridLayout();chips.setSpacing(6);self.gender_buttons=QButtonGroup(self);self.gender_buttons.setExclusive(True)
        for i,(key,title) in enumerate([('','Tous'),('man','Homme'),('woman','Femme'),('child','Enfant'),('animal','Animal'),('creature','Créature'),('clones','Clonées')]):
            b=button(title,lambda k=key:self.set_gender(k),'chip');b.setCheckable(True);b.setChecked(key=='');self.gender_buttons.addButton(b);chips.addWidget(b,i//4,i%4)
        fs.addLayout(chips);fr,frl=row();self.age=QComboBox();self.age.addItem('Tous les âges','')
        for k,v in AGES.items():self.age.addItem(v,k)
        self.age.currentIndexChanged.connect(self.refresh_voices);frl.addWidget(self.age,1)
        self.pitch=QComboBox();self.pitch.addItem('Toutes les hauteurs','')
        for k,v in [('low','Grave'),('medium','Médium'),('high','Aiguë')]:self.pitch.addItem(v,k)
        self.pitch.currentIndexChanged.connect(self.refresh_voices);frl.addWidget(self.pitch,1)
        self.usage=QComboBox();self.usage.addItem('Toute utilisation','');self.usage.addItem('Utilisées','used');self.usage.addItem('Jamais utilisées','unused');self.usage.currentIndexChanged.connect(self.refresh_voices);frl.addWidget(self.usage,1)
        self.favorite_filter=button('☆ Favoris',self.toggle_favorites_filter,'chip');self.favorite_filter.setCheckable(True);frl.addWidget(self.favorite_filter);self.compact_button=button('Vue compacte',self.toggle_compact,'chip');self.compact_button.setCheckable(True);frl.addWidget(self.compact_button);# Two columns keep every filter reachable at the minimum desktop width.
        for control in (self.age,self.pitch,self.usage,self.favorite_filter,self.compact_button):frl.removeWidget(control)
        grid=QGridLayout();grid.setSpacing(7)
        for i,control in enumerate((self.age,self.pitch,self.usage,self.favorite_filter,self.compact_button)):
            control.setMinimumWidth(0);control.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed);grid.addWidget(control,i//2,i%2)
        fs.addLayout(grid)
        extra,el=row();self.source_filter=QLineEdit();self.source_filter.setPlaceholderText('Source, personnage, personne, comédien ou étiquette…');self.source_filter.textChanged.connect(self.refresh_voices);el.addWidget(self.source_filter,1);self.batch_button=button('Générer la bibliothèque',self.guard(self.generate_library_batch),'ghost','voices');el.addWidget(self.batch_button);self.batch_stop=button('Pause',self.pause_library_batch,'ghost');self.batch_stop.hide();el.addWidget(self.batch_stop);fs.addWidget(extra);vl.addWidget(filters)
        self.voice_container=QWidget();self.voice_grid=QGridLayout(self.voice_container);self.voice_grid.setContentsMargins(0,0,4,0);self.voice_grid.setSpacing(12);self.voice_grid.setAlignment(Qt.AlignTop)
        self.voice_scroll=scroll(self.voice_container);vl.addWidget(self.voice_scroll,1);self.more=button('Afficher davantage de voix',self.show_more,'ghost');vl.addWidget(self.more)
        self.cast_layout.addWidget(self.library_panel,6)
        profile,pl=panel();pl.addWidget(label('FICHE DE LA VOIX','Section'));self.profile_name=label('Choisissez une voix','Name',True);pl.addWidget(self.profile_name)
        self.profile_info=label('Écoutez un extrait pour examiner son timbre et sa recette.','Muted',True);pl.addWidget(self.profile_info)
        self.profile_recipe=QPlainTextEdit();self.profile_recipe.setReadOnly(True);self.profile_recipe.setMaximumHeight(210);pl.addWidget(self.profile_recipe)
        pl.addWidget(label('ESSAYER UNE RÉPLIQUE','Section'));self.library_text=QPlainTextEdit();self.library_text.setPlainText('Bonjour, voici un essai avec cette voix.');self.library_text.setMinimumHeight(100);pl.addWidget(self.library_text)
        self.library_style=QLineEdit();self.library_style.setPlaceholderText('Intonation ou émotion, facultatif');pl.addWidget(self.library_style)
        self.library_mode,self.library_emotion,self.library_hint=self.delivery_controls(pl,self.library_style,preview=True)
        pl.addWidget(button('Générer l’essai',self.guard(self.generate_library),'primary','play'))
        pl.addWidget(button('Choisir pour le personnage',self.guard(lambda:self.assign()),'success','check'))
        self.edit_voice_button=button('Modifier la fiche',self.guard(self.edit_voice_profile),'ghost');pl.addWidget(self.edit_voice_button);self.delete_voice_button=button('Supprimer la voix',self.guard(self.delete_voice_profile),'ghost','trash');pl.addWidget(self.delete_voice_button)
        self.replace_button=button('Remplacer la référence',self.guard(self.prepare_replacement),'ghost','import');pl.addWidget(self.replace_button);pl.addStretch()
        self.profile_panel=scroll(profile);self.profile_panel.setMinimumWidth(280);self.profile_panel.setMaximumWidth(360);self.cast_layout.addWidget(self.profile_panel,3)
        self.stack.addWidget(self.cast_page)
    def delivery_controls(self,layout,style_field,preview=False):
        controls,cl=row();mode=QComboBox()
        if preview:mode.addItem('Automatique','auto')
        mode.addItem('Fidèle · Qwen','faithful');mode.addItem('Expressif · VoxCPM2','expressive')
        for key in ('chatterbox','omnivoice','fish'):mode.addItem('Chatterbox V3' if key=='chatterbox' else TITLES[key],key)
        mode.setMinimumWidth(0);mode.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed);cl.addWidget(mode,1)
        emotion=QComboBox()
        for key,(title,_) in EMOTIONS.items():emotion.addItem(title,key)
        emotion.setMinimumWidth(0);emotion.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed);cl.addWidget(emotion,1);layout.addWidget(controls)
        hint=label('', 'Small',True);layout.addWidget(hint)
        def changed():
            key=mode.currentData()
            emotion.setEnabled(key=='expressive')
            style_field.setEnabled(key in ('auto','expressive','chatterbox','fish'))
            hint.setText({
                'auto':'Essai avec Fish local configuré ou Chatterbox, sinon Qwen ou OmniVoice. La ponctuation guide le jeu selon le moteur.',
                'fish':'Serveur local requis. Intonation par phrase, balises manuelles conservées.',
                'chatterbox':'Une exclamation ou une consigne augmente l’intensité du jeu, sans imposer une émotion précise.',
                'expressive':'Émotion et intonation guidées par la consigne et la ponctuation. Le timbre peut varier légèrement.',
            }.get(key, 'Timbre de référence, sans émotion imposée.'))
        mode.currentIndexChanged.connect(changed)
        changed();return mode,emotion,hint
    def delivery_values(self,mode,emotion,style):
        return dict(delivery=mode.currentData(),emotion=emotion.currentData(),style=style.text())
    def build_projects(self):
        page=QWidget();layout=QVBoxLayout(page);layout.setContentsMargins(0,0,0,0);layout.setSpacing(18)
        self.project_cards=QGridLayout();self.project_cards.setSpacing(16);self.project_cards.setAlignment(Qt.AlignTop);layout.addLayout(self.project_cards);layout.addStretch();self.projects_page=scroll(page);self.stack.addWidget(self.projects_page)
    def build_clone(self):
        page=QWidget();layout=QVBoxLayout(page);layout.setContentsMargins(0,0,8,0);layout.setSpacing(16)
        layout.addWidget(label('Une référence, un timbre. Tout le traitement reste sur votre ordinateur.','Muted'))
        source,sl=panel();sl.addWidget(label('01   SOURCE AUDIO','Section'))
        self.clone_file=QLineEdit();self.clone_file.setPlaceholderText('Choisissez un fichier WAV, MP3 ou M4A…');line,ll=row();ll.addWidget(self.clone_file,1);ll.addWidget(button('Parcourir',self.choose_audio,'primary','folder'));sl.addWidget(line)
        url,ul=row();self.clone_url=QLineEdit();self.clone_url.setPlaceholderText('Ou collez un lien web audio / vidéo…');ul.addWidget(self.clone_url,1);ul.addWidget(button('Importer le lien',self.guard(self.import_audio_url),'ghost','import'));sl.addWidget(url)
        sl.addWidget(label('Glissez aussi un fichier audio ou un lien dans cette fenêtre.','Small'))
        sl.addWidget(label('Utilisez une voix dont vous possédez les droits.','Small'));layout.addWidget(source)
        middle,ml=row(16);clip,cl=panel();cl.addWidget(label('02   EXTRAIT DE RÉFÉRENCE','Section'))
        self.start=QDoubleSpinBox();self.start.setRange(0,86400);self.start.setSuffix(' s');self.seconds=QDoubleSpinBox();self.seconds.setRange(1,30);self.seconds.setValue(20);self.seconds.setSuffix(' s')
        controls=QGridLayout();controls.addWidget(label('Début','Muted'),0,0);controls.addWidget(label('Durée','Muted'),0,1);controls.addWidget(self.start,1,0);controls.addWidget(self.seconds,1,1);cl.addLayout(controls);cl.addWidget(button('Écouter l’extrait',self.guard(self.listen_excerpt),'ghost','play'))
        cl.addWidget(label('Transcription exacte de cet extrait','Muted'));self.transcript=QPlainTextEdit();self.transcript.setPlaceholderText('Recopiez les mots réellement prononcés dans l’extrait.');self.transcript.setMinimumHeight(160);cl.addWidget(self.transcript)
        asr_row,ar=row();self.asr_language=QComboBox();self.asr_language.addItem('Détecter la langue',None)
        for code,info in LANGUAGES.items():self.asr_language.addItem(info['native'],code)
        ar.addWidget(self.asr_language,1);self.transcribe_button=button('Transcrire l’extrait',self.guard(self.transcribe_excerpt),'primary','voices');ar.addWidget(self.transcribe_button);cl.addWidget(asr_row)
        self.auto_transcribe=QCheckBox('Transcrire automatiquement si le texte est vide');self.auto_transcribe.setChecked(True);cl.addWidget(self.auto_transcribe)
        self.asr_hint=label('Whisper local · relisez le texte reconnu avant de cloner.','Small',True);cl.addWidget(self.asr_hint);ml.addWidget(clip,3)
        record,rl=panel();rl.addWidget(label('03   AJOUT À LA BIBLIOTHÈQUE','Section'));rl.addWidget(label('Nom de la voix','Muted'));self.clone_name=QLineEdit();self.clone_name.setPlaceholderText('Ex. La voix du narrateur');rl.addWidget(self.clone_name)
        self.clone_person=QLineEdit()
        self.clone_dubber=QLineEdit()
        for title, field in [('Personne clonée', self.clone_person), ('Comédien de doublage', self.clone_dubber)]:
            rl.addWidget(label(title,'Muted'))
            rl.addWidget(field)
        rl.addWidget(label('Ou remplacer une référence existante','Muted'));self.clone_target=QComboBox();self.clone_target.currentIndexChanged.connect(self.clone_target_changed);rl.addWidget(self.clone_target)
        self.clone_mode=label('Nouvelle voix','Small',True);rl.addWidget(self.clone_mode);rl.addStretch();self.rights=QCheckBox('Je dispose des droits sur cette voix.');rl.addWidget(self.rights)
        rl.addWidget(button('Enregistrer la référence',self.guard(self.clone),'primary','clone'));ml.addWidget(record,2);layout.addWidget(middle);layout.addStretch();self.clone_page=scroll(page);self.stack.addWidget(self.clone_page)
    def build_models(self):
        page=QWidget();layout=QVBoxLayout(page);layout.setContentsMargins(0,0,8,0);layout.setSpacing(16)
        layout.addWidget(label('Les modèles restent sur cet ordinateur. CUDA est utilisé après vérification par un calcul réel.','Muted',True))
        cache,cl=row()
        self.cache_button=button('Vider le cache des essais',self.guard(self.clear_previews),'ghost','trash')
        self.cache_info=label('', 'Small')
        cl.addWidget(self.cache_button);cl.addWidget(self.cache_info,1);layout.addWidget(cache)
        self.model_cards=QVBoxLayout();self.model_cards.setSpacing(14);layout.addLayout(self.model_cards)
        mcp,ml=panel();ml.addWidget(label('SERVEUR MCP','Section'));ml.addWidget(label('Votre casting, accessible aux agents','Name'));ml.addWidget(label('Le serveur stdio partage les mêmes projets et la même bibliothèque.','Muted',True))
        line,ll=row();cmd=str(Path.home()/'.local/bin/ucasting-mcp');field=QLineEdit(cmd);field.setReadOnly(True);ll.addWidget(field,1);ll.addWidget(button('Copier',lambda:QApplication.clipboard().setText(cmd),'ghost','copy'));ml.addWidget(line);layout.addWidget(mcp)
        about,al=panel('SoftCard');al.addWidget(label('uCASTING · Ubuntu '+__version__,'Name'));al.addWidget(label('Projet amont : Starbudweiser & Claude Code · MIT.\nPortage Ubuntu : Yves et ChatGPT (OpenAI) — GPT-6, via Codex.\nCo-auteur du portage Ubuntu : ChatGPT (OpenAI) — GPT-6, via Codex.\nQwen3-TTS · Apache-2.0. Interface Qt native.','Muted',True));layout.addWidget(about);layout.addStretch();self.models_page=scroll(page);self.stack.addWidget(self.models_page)
    def navigate(self,page):
        self.page=page
        for k,b in self.nav.items():b.setChecked(k==page)
        self.batch_button.setVisible(page=='library');self.character_panel.setVisible(page=='casting');self.detail_panel.setVisible(page=='casting');self.profile_panel.setVisible(page in ('library','cloned'))
        if page in ('casting','library','cloned'):self.stack.setCurrentWidget(self.cast_page);self.refresh_voices()
        else:self.stack.setCurrentWidget({'projects':self.projects_page,'clone':self.clone_page,'models':self.models_page,'lines':self.lines_page,'sfx':self.sfx_page}[page])
        if page=='projects':self.refresh_project_cards()
        if page=='clone':self.refresh_clones()
        if page=='models':self.refresh_models()
        if page=='lines':self.reload_line_sources()
        self.update_heading();
        if self.selected_voice:self.update_voice_profile(self.store.voice(self.selected_voice))
        self.cast_layout.invalidate();self.cast_layout.activate();QTimer.singleShot(0,self.adapt_cards)
    def update_heading(self):
        p=self.store.project(self.project_id) if self.project_id else None
        self.title.setText(p['name'] if self.page=='casting' and p else {'projects':'Vos projets','casting':'Votre casting','library':'Bibliothèque de voix','cloned':'Voix clonées','clone':'Cloner une voix','models':'Modèles et réglages','lines':'Répliques','sfx':'Bruitages'}[self.page])
        if self.page=='casting' and p:
            count=sum(bool(c.get('voiceID')) for c in p['characters']);self.subtitle.setText(f'{len(p["characters"])} personnages  ·  {count} voix attribuées  ·  '+', '.join(l.upper() for l in p['langs']))
        else:self.subtitle.setText({'projects':'De la première réplique au casting final.','casting':'Créez un projet pour commencer à distribuer les voix.','library':'Écoutez, comparez et trouvez le bon timbre.','cloned':'Vos références vocales, prêtes à retrouver leur rôle.','clone':'Préparez une référence pour créer ou retrouver une voix.','models':'Votre atelier vocal, entièrement local.','lines':'Retrouvez, écoutez et attribuez vos répliques.','sfx':'Générez un son depuis sa description, en local.'}[self.page])
        self.folder_button.setVisible(self.page in ('projects','casting'));self.export_button.setVisible(self.page=='casting');self.import_button.setVisible(self.page in ('projects','casting'))
    def refresh_projects(self):
        projects=self.store.projects();self.project_combo.blockSignals(True);self.project_combo.clear()
        for p in projects:self.project_combo.addItem(p['name'],p['id'])
        index=next((i for i,p in enumerate(projects) if p['id']==self.project_id),0)
        if projects:self.project_combo.setCurrentIndex(index)
        self.project_combo.blockSignals(False)
        if projects:self.select_project(index)
        else:self.project_id=None;self.character_id=None;self.refresh_characters();self.refresh_assigned_lines()
        self.refresh_project_cards()
    def select_project(self,index=0):
        key=self.project_combo.itemData(index)
        if not key:return
        self.project_id=key;self.store.save('ui-state',{'project':key});p=self.store.project(key);self.lang.blockSignals(True);self.lang.setCurrentIndex(max(0,self.lang.findData(p.get('active') or p['lang'])));self.lang.blockSignals(False)
        if self.character_id not in {c['id'] for c in p['characters']}:self.character_id=p['characters'][0]['id'] if p['characters'] else None
        self.refresh_characters();self.select_character(self.character_id);self.update_heading()
    def refresh_project_cards(self):
        clear(self.project_cards)
        for i,p in enumerate(self.store.projects()):
            card=ClickCard(lambda key=p['id']:self.open_project(key));l=QVBoxLayout(card);l.setContentsMargins(22,22,22,22);l.setSpacing(12)
            head,hl=row();avatar=label(p['name'][:1].upper(),'Avatar');avatar.setAlignment(Qt.AlignCenter);avatar.setFixedSize(44,44);hl.addWidget(avatar);hl.addStretch();hl.addWidget(badge(' / '.join(s.upper() for s in p['langs'])));l.addWidget(head)
            l.addWidget(label(p['name'],'Name',True));count=sum(bool(c.get('voiceID')) for c in p['characters']);l.addWidget(label(f'{len(p["characters"])} personnages · {count} voix attribuées','Muted'))
            bar=QProgressBar();bar.setRange(0,max(1,len(p['characters'])));bar.setValue(count);bar.setTextVisible(False);l.addWidget(bar);card.setMinimumHeight(170);self.project_cards.addWidget(card,i//3,i%3)
        add=button('Nouveau projet',self.guard(self.new_project),'ghost','plus');add.setMinimumHeight(80);i=len(self.store.projects());self.project_cards.addWidget(add,i//3,i%3)
        for col in range(3):self.project_cards.setColumnStretch(col,1)
    def open_project(self,key):
        self.project_combo.setCurrentIndex(self.project_combo.findData(key));self.navigate('casting')
    def refresh_characters(self):
        p=self.store.project(self.project_id) if self.project_id else None
        signature=[(c['id'],c['name'],c['role'],c.get('voiceID')) for c in p['characters']] if p else []
        if getattr(self,'_character_signature',None)==signature:
            for key,card in self._character_cards.items():
                card.setProperty('selected',key==self.character_id);card.style().unpolish(card);card.style().polish(card)
            return
        self._character_signature=signature;self._character_cards={}
        with preserve_scroll(self.char_scroll):self.rebuild_characters()
    def rebuild_characters(self):
        clear(self.char_layout);p=self.store.project(self.project_id) if self.project_id else None;voices={v['id']:v for v in self.store.voices()}
        if p:
            count=sum(bool(c.get('voiceID')) for c in p['characters']);self.cast_count.setText(f'{count} / {len(p["characters"])}')
            for c in p['characters']:
                card=ClickCard(lambda key=c['id']:self.select_character(key),'Character',c['id']==self.character_id);layout=QVBoxLayout(card);layout.setContentsMargins(13,14,13,14);layout.setSpacing(9)
                line,ll=row(11);avatar=label(c['name'][:1].upper(),'Avatar');avatar.setFixedSize(38,38);avatar.setAlignment(Qt.AlignCenter);ll.addWidget(avatar)
                text=QWidget();tx=QVBoxLayout(text);tx.setContentsMargins(0,0,0,0);tx.setSpacing(5);tx.addWidget(label(c['name'],'Name',True));role=c['role'];tx.addWidget(label((role[:65]+'…') if len(role)>65 else role,'Small',True));ll.addWidget(text,1);layout.addWidget(line)
                v=voices.get(c.get('voiceID'));layout.addWidget(badge(v['name'] if v else 'À distribuer','green' if v else 'amber'));self.char_layout.addWidget(card);self._character_cards[c['id']]=card
        self.char_layout.addStretch()
    def select_character(self,key):
        with ExitStack() as stack:
            for area in (self.char_scroll,self.voice_scroll,self.details_tabs.currentWidget()):stack.enter_context(preserve_scroll(area))
            self.load_character(key)
    def load_character(self,key):
        self.character_id=key
        self.refresh_assigned_lines()
        if not key:return
        c=next(c for c in self.store.project(self.project_id)['characters'] if c['id']==key)
        self.notes.setPlainText(c.get('notes',''));self.fx.setCurrentIndex(max(0,self.fx.findData(c.get('fx'))));self.name.setText(c['name']);self.role.setText(c['role']);self.style.setText(c.get('style',''));self.delivery_mode.setCurrentIndex(max(0,self.delivery_mode.findData(c.get('delivery','faithful'))));self.emotion.setCurrentIndex(max(0,self.emotion.findData(c.get('emotion','neutral'))));self.lines.setPlainText('\n'.join(c['lines']))
        self.character_title.setText(c['name']);self.character_role.setText(c['role']);self.selected_voice=c.get('voiceID')
        if c['lines']:self.text.setPlainText(c['lines'][0])
        v=self.store.voice(c['voiceID']) if c.get('voiceID') else None
        self.assigned_badge.setText(v['name'] if v else 'Aucune voix attribuée');self.assigned_badge.setProperty('state','green' if v else 'amber');self.assigned_badge.style().unpolish(self.assigned_badge);self.assigned_badge.style().polish(self.assigned_badge)
        self.refresh_characters();self.refresh_voices()
    def set_gender(self,key):self.gender=key;self.limit=24;self.refresh_voices()
    def toggle_favorites_filter(self):self.favorites_only=self.favorite_filter.isChecked();self.refresh_voices()
    def toggle_compact(self):
        self.compact=self.compact_button.isChecked();self.refresh_voices()
    def show_more(self):self.limit+=24;self.refresh_voices()
    def toggle_favorite(self,key):
        if key in self.favorites:self.favorites.remove(key)
        else:self.favorites.add(key)
        with self.store.lock():self.store.save('favorites',sorted(self.favorites))
        self.refresh_voices()
    def filtered_voices(self):
        query=self.search.text().casefold();result=[];used={c.get('voiceID') for p in self.store.projects() for c in p['characters']};metadata=self.source_filter.text().casefold()
        for v in self.store.voices():
            if self.usage.currentData()=='used' and v['id'] not in used:continue
            if self.usage.currentData()=='unused' and v['id'] in used:continue
            if metadata and metadata not in ' '.join([v.get('source',''),v.get('character',''),v.get('person') or '',v.get('dubber') or '',' '.join(v.get('tags',[]))]).casefold():continue
            if self.page=='cloned' and not v.get('refAudio'):continue
            if self.gender=='clones' and not v.get('refAudio'):continue
            if self.gender not in ('','clones') and v['gender']!=self.gender:continue
            if self.age.currentData() and v['age']!=self.age.currentData():continue
            if self.pitch.currentData() and v['pitch']!=self.pitch.currentData():continue
            if self.favorites_only and v['id'] not in self.favorites:continue
            haystack=json.dumps(v,ensure_ascii=False)+' '+GENDERS.get(v['gender'],'')+' '+TONES.get(v['tone'],'')
            if query not in haystack.casefold():continue
            result.append(v)
        # Keep catalogue order stable when selecting a voice or character.
        result.sort(key=lambda v:not bool(v['samples'].get(self.lang.currentData())))
        return result
    def refresh_voices(self,*_):
        if not hasattr(self,'voice_grid'):return
        with preserve_scroll(self.voice_scroll):self.rebuild_voices()
    def rebuild_voices(self):
        clear(self.voice_grid);voices=self.filtered_voices();self.voice_count.setText(f'{len(voices)} voix · {len(self.favorites)} favoris')
        assigned=None
        if self.project_id and self.character_id:
            assigned=next((c.get('voiceID') for c in self.store.project(self.project_id)['characters'] if c['id']==self.character_id),None)
        columns=(3 if self.page in ('library','cloned') and self.library_panel.width()>1050 else 2 if self.library_panel.width()>535 else 1);self._columns=columns
        for i,v in enumerate(voices[:self.limit]):
            key=v['id'];chosen=key==assigned;card=ClickCard(lambda k=key:self.pick_voice(k),'Voice',chosen);layout=QVBoxLayout(card);layout.setContentsMargins(15,15,15,15);layout.setSpacing(10)
            head,hl=row(6);name=label(v['name'],'Name');hl.addWidget(name,1);star=button('★' if key in self.favorites else '☆',lambda k=key:self.toggle_favorite(k),'star');star.setCheckable(True);star.setChecked(key in self.favorites);star.setFixedSize(28,27);hl.addWidget(star);layout.addWidget(head)
            tone=TONES.get(v['tone'],v['tone'])
            if self.page=='cloned' and v.get('person'):
                tone=v['person']+' · '+tone
            if self.compact:
                layout.setContentsMargins(12,10,12,10);layout.setSpacing(5);layout.addWidget(label(tone,'Small'))
                compact_row,co=row(8);b=button('',lambda k=key:self.preview_voice(k),'play','play');b.setFixedSize(30,30);co.addWidget(b)
                rel=v['samples'].get(self.lang.currentData()) or v.get('refAudio');co.addWidget(Waveform(self.store.audio/rel if rel else None),1)
                if self.page=='casting':co.addWidget(button('✓' if chosen else 'Choisir',lambda k=key:self.assign(k),'success' if chosen else 'ghost'))
                layout.addWidget(compact_row);card.setFixedHeight(120);self.voice_grid.addWidget(card,i//columns,i%columns);continue
            layout.addWidget(label(GENDERS.get(v['gender'],v['gender'])+' · '+AGES.get(v['age'],v['age']),'Small'))
            layout.addWidget(label(tone,'Muted',True))
            rel=v['samples'].get(self.lang.currentData()) or v.get('refAudio');path=self.store.audio/rel if rel else None
            audio,al=row(10);play=button('',lambda k=key:self.preview_voice(k),'play','play');play.setFixedSize(34,34);al.addWidget(play);al.addWidget(Waveform(path),1);layout.addWidget(audio)
            bottom,bo=row(5);bo.addWidget(label(' · '.join(l.upper() for l in v['samples']) or 'Extrait à créer','Small'),1)
            if self.page=='casting':
                b=button('Choisie ✓' if chosen else 'Choisir',lambda k=key:self.assign(k),'success' if chosen else 'ghost');b.setMinimumHeight(32);bo.addWidget(b)
            else:bo.addWidget(button('Écouter',lambda k=key:self.preview_voice(k),'ghost'))
            layout.addWidget(bottom);card.setFixedHeight(214);self.voice_grid.addWidget(card,i//columns,i%columns)
        rows=max(1,(min(len(voices),self.limit)+columns-1)//columns);self.voice_container.setMinimumHeight(rows*(132 if self.compact else 226))
        if not voices:self.voice_grid.addWidget(label('Aucune voix pour ces filtres.\nEssayez un autre terme ou retirez un filtre.','Muted',True),0,0)
        for c in range(columns):self.voice_grid.setColumnStretch(c,1)
        self.more.setVisible(len(voices)>self.limit)
    def pick_voice(self,key):
        self.selected_voice=key;v=self.store.voice(key);self.voice_hint.setText(v['name']+' · '+TONES.get(v['tone'],v['tone']));self.update_voice_profile(v);self.refresh_voices()
    def update_voice_profile(self,v):
        self.profile_name.setText(v['name']);self.profile_info.setText(GENDERS.get(v['gender'],v['gender'])+' · '+TONES.get(v['tone'],v['tone'])+'\nÉchantillons : '+(' · '.join(l.upper() for l in v['samples']) or 'à générer'))
        self.profile_recipe.setPlainText(v.get('refText') or v['recipe']);self.replace_button.setVisible(bool(v.get('refAudio')));self.edit_voice_button.setVisible(bool(v.get('refAudio')));self.delete_voice_button.setVisible(bool(v.get('refAudio')))
        if v.get('source') or v.get('character'):self.profile_info.setText(self.profile_info.text()+'\n'+v.get('source','')+' · '+v.get('character',''))
        for key, title in [('person','Personne clonée'), ('dubber','Comédien de doublage')]:
            if v.get(key):
                self.profile_info.setText(self.profile_info.text()+'\n'+title+' : '+v[key])
    def generate_library(self):
        self.generate_audio(self.library_text.toPlainText(),self.library_mode,self.library_emotion,self.library_style)
    def generate_library_batch(self):
        if self.busy:raise ValueError('Attendez la fin de l’opération audio en cours.')
        languages=self.store.project(self.project_id)['langs'] if self.project_id else [self.lang.currentData()]
        if QMessageBox.question(self,'Générer la bibliothèque','Créer les extraits manquants des 600 recettes en '+', '.join(languages)+' ? Ce calcul peut durer plusieurs heures. Vous pouvez le mettre en pause et le reprendre.')!=QMessageBox.Yes:return
        self.batch_event=threading.Event();self.batch_progress=(0,0);self.batch_running=True;self.batch_stop.show()
        def progress(done,total):self.batch_progress=(done,total)
        def done(result):
            self.batch_running=False;self.batch_stop.hide();self.refresh_voices();self.status.setText(f'{result["completed"]} nouveaux extraits créés.'+(' Bibliothèque en pause ; relancez pour reprendre.' if result['paused'] else ' Bibliothèque prête.'))
        self.work(lambda:engine.generate_catalog(self.store,languages,self.batch_event,progress),done,'Préparation de la bibliothèque…')
    def pause_library_batch(self):
        if hasattr(self,'batch_event'):self.batch_event.set()
    def new_project(self):
        name,ok=QInputDialog.getText(self,'Nouveau projet','Nom du projet')
        if not ok or not name.strip():return
        folder=QFileDialog.getExistingDirectory(self,'Dossier de destination du casting')
        if not folder:return
        self.project_id=self.store.import_project(dict(name=name,folder=folder,lang=self.lang.currentData(),characters=[]))['project'];self.character_id=None;self.refresh_projects();self.navigate('casting')
    def import_file(self):
        path,_=QFileDialog.getOpenFileName(self,'Importer un projet ou des dialogues','','Projets et dialogues (*.json *.csv *.tsv *.txt)')
        if not path:return
        file=Path(path);name=None
        if file.suffix.lower()=='.json':spec=json.loads(file.read_text())
        else:
            from .dialogues import convert
            spec=convert(file.read_text(),file.suffix,self.lang.currentData(),file.stem)
        if isinstance(spec,list) or not spec.get('name'):
            name,ok=QInputDialog.getText(self,'Importer','Nom du projet')
            if not ok or not name.strip():return
        self.project_id=self.store.import_project(spec,name=name)['project'];self.character_id=None;self.refresh_projects();self.navigate('casting');self.status.setText('Projet importé. Les attributions existantes sont conservées.')
    def export_casting(self):
        if not self.project_id:raise ValueError('Créez un projet pour exporter le casting.')
        if self.character_id:
            self.store.edit_character(self.project_id,self.character_id,fx=self.fx.currentData(),**self.delivery_values(self.delivery_mode,self.emotion,self.style))
        self.status.setText('Casting exporté : '+self.store.write_casting(self.project_id))
    def open_folder(self):
        if not self.project_id:return
        folder=self.store.project(self.project_id).get('folder')
        if folder:QDesktopServices.openUrl(QUrl.fromLocalFile(folder))
    def add_character(self):
        if not self.project_id:raise ValueError('Créez un projet avant d’ajouter un personnage.')
        name,ok=QInputDialog.getText(self,'Nouveau personnage','Nom du personnage')
        if not ok or not name.strip():return
        p=self.store.project(self.project_id);self.store.import_project(dict(name=p['name'],languages=p['langs'],characters=[dict(name=name)]))
        self.character_id=next(c['id'] for c in self.store.project(self.project_id)['characters'] if c['name']==name);self.select_character(self.character_id);self.update_heading()
    def save_character(self):
        if not self.character_id:raise ValueError('Choisissez un personnage.')
        if not self.name.text().strip():raise ValueError('Le personnage doit avoir un nom.')
        self.store.edit_character(self.project_id,self.character_id,name=self.name.text(),role=self.role.text(),lines=self.lines.toPlainText().strip().splitlines(),notes=self.notes.toPlainText(),fx=self.fx.currentData(),**self.delivery_values(self.delivery_mode,self.emotion,self.style));self.select_character(self.character_id);self.status.setText('Fiche du personnage enregistrée.')
    def remove_character(self):
        if not self.character_id:return
        if QMessageBox.question(self,'Supprimer le personnage','Supprimer ce personnage du casting ?')!=QMessageBox.Yes:return
        self.store.remove_character(self.project_id,self.character_id);self.character_id=None;self.refresh_projects()
    def assign(self,key=None):
        if not self.character_id:raise ValueError('Choisissez un personnage auquel attribuer cette voix.')
        key=key or self.selected_voice
        if not key:raise ValueError('Choisissez une voix.')
        self.store.edit_character(self.project_id,self.character_id,voiceID=key,**self.delivery_values(self.delivery_mode,self.emotion,self.style));self.select_character(self.character_id);self.update_heading();self.status.setText('Voix attribuée au personnage.')
    def unassign(self):
        if self.character_id:self.store.edit_character(self.project_id,self.character_id,voiceID=None);self.select_character(self.character_id);self.update_heading()
    def work(self,fn,done,message=None):
        if self.busy:raise ValueError('Une opération audio est déjà en cours.')
        self.cache_button.setEnabled(False)
        self.busy=True;self.error=None;self.compute.setText('●  Calcul en cours');self.progress.show();self.generate_button.setEnabled(False);self.status.setText(message or 'Génération locale en cours. Le premier calcul peut télécharger un modèle.');self.transcribe_button.setEnabled(False)
        def run():
            try:self.jobs.put((done,fn(),None))
            except Exception as e:self.jobs.put((done,None,e))
        threading.Thread(target=run,daemon=True).start()
    def poll(self):
        if getattr(self,'batch_running',False):
            done,total=getattr(self,'batch_progress',(0,0));self.status.setText(f'Bibliothèque : {done} / {total} nouveaux extraits. La pause prend effet après le calcul en cours.')
        try:done,value,error=self.jobs.get_nowait()
        except queue.Empty:return
        self.busy=False;self.compute.setText('●  Calcul disponible');self.progress.hide();self.generate_button.setEnabled(True);self.transcribe_button.setEnabled(True)
        if self.page=='models':self.refresh_cache()
        if error:
            self.batch_running=False;self.batch_stop.hide();self.fail(error)
        else:done(value)
    def ready_audio(self,path):self.audio=path;self.refresh_voices();self.play()
    def preview_voice(self,key):
        try:
            self.pick_voice(key);v=self.store.voice(key);lang=self.lang.currentData();rel=v['samples'].get(lang)
            if rel and (self.store.audio/rel).exists():self.audio=str(self.store.audio/rel);self.play();return
            text=sample_text(v,lang) if not v.get('refAudio') else 'Bonjour, voici un extrait de cette voix.'
            backend='auto' if v.get('refAudio') or v['samples'] else 'base'
            self.work(lambda:engine.generate(self.store,key,text,lang,backend=backend,preview=True),self.ready_audio)
        except Exception as e:self.fail(e)
    def preview(self):
        if not self.selected_voice:raise ValueError('Choisissez une voix.')
        self.preview_voice(self.selected_voice)
    def generate(self):
        self.generate_audio(self.text.toPlainText(),self.delivery_mode,self.emotion,self.style)
    def generate_audio(self,text,mode,emotion,style):
        if not self.selected_voice:raise ValueError('Choisissez une voix dans la bibliothèque.')
        key=self.selected_voice;text=text.strip();lang=self.lang.currentData();backend=mode.currentData();mood=emotion.currentData();direction=style.text()
        if not text:raise ValueError('Écrivez une réplique à générer.')
        preview=mode is self.library_mode
        backend='auto' if backend=='auto' else DELIVERY_MODELS[backend]
        fx=None if preview else self.fx.currentData()
        self.work(lambda:render(self.store,engine.generate(self.store,key,text,lang,style=direction,emotion=mood,backend=backend,preview=preview),fx),self.ready_audio)
    def play(self):
        if not self.audio:raise ValueError('Aucun audio n’a encore été généré.')
        self.player.stop();self.player.setSource(QUrl.fromLocalFile(str(Path(self.audio).resolve())))
        self.player.play();self.status.setText('Lecture · '+Path(self.audio).name)
    def toggle_playback(self):
        state=self.player.playbackState()
        if state==QMediaPlayer.PlayingState:self.player.pause()
        elif state==QMediaPlayer.PausedState:self.player.play()
    def update_playback_controls(self,state):
        active=state!=QMediaPlayer.StoppedState
        self.pause_button.setEnabled(active);self.stop_button.setEnabled(active)
        self.pause_button.setText('Reprendre' if state==QMediaPlayer.PausedState else 'Pause')
    def playback_error(self,error,message):
        if error!=QMediaPlayer.NoError:self.status.setText('Lecture impossible : '+message)
    def choose_audio(self):
        path,_=QFileDialog.getOpenFileName(self,'Choisir une référence audio','','Audio (*.wav *.mp3 *.m4a *.flac *.ogg);;Tous les fichiers (*)')
        if path:self.clone_file.setText(path)
    def import_audio_url(self):
        url=self.clone_url.text()
        def done(path):self.clone_file.setText(path);self.status.setText('Audio importé localement. Choisissez l’extrait à utiliser.')
        self.work(lambda:media.download(self.store,url),done,'Import du média depuis le lien web…')
    def listen_excerpt(self):
        file,start,seconds=self.clone_file.text(),self.start.value(),self.seconds.value()
        self.work(lambda:media.clip(self.store,file,start,seconds),self.ready_audio,'Préparation de l’extrait à écouter…')
    def dragEnterEvent(self,event):
        if self.page=='clone' and (event.mimeData().hasUrls() or event.mimeData().hasText()):event.acceptProposedAction()
    def dropEvent(self,event):
        urls=event.mimeData().urls()
        if urls:
            if urls[0].isLocalFile():self.clone_file.setText(urls[0].toLocalFile())
            else:self.clone_url.setText(urls[0].toString())
        else:self.clone_url.setText(event.mimeData().text().strip())
        event.acceptProposedAction()
    def transcribe_excerpt(self):
        file=self.clone_file.text();start=self.start.value();seconds=self.seconds.value();language=self.asr_language.currentData()
        if not file:raise ValueError('Choisissez d’abord le fichier audio.')
        if self.transcript.toPlainText().strip() and not os.environ.get('UCASTING_TEST'):
            if QMessageBox.question(self,'Transcription','Remplacer le texte actuel par la transcription de cet extrait ?')!=QMessageBox.Yes:return
        self.work(lambda:engine.transcribe(self.store,file,language,start,seconds),self.transcription_ready,'Transcription locale de l’extrait avec Whisper…')
    def transcription_ready(self,result):
        self.transcript.setPlainText(result['text']);code=result['language'];index=self.lang.findData(code)
        if index>=0:self.lang.setCurrentIndex(index)
        self.asr_hint.setText('Langue détectée : '+code.upper()+' · transcription locale prête à relire.');self.status.setText('Transcription terminée. Vous pouvez corriger le texte avant de cloner.')
    def refresh_clones(self):
        self.clone_target.blockSignals(True);self.clone_target.clear();self.clone_target.addItem('Créer une nouvelle voix',None)
        for v in self.store.voices():
            if v.get('refAudio'):self.clone_target.addItem(v['name'],v['id'])
        self.clone_target.blockSignals(False)
        self.clone_target_changed(0)
    def clone_target_changed(self,index):
        self.replacing=self.clone_target.itemData(index)
        for field in (self.clone_person, self.clone_dubber):
            field.setEnabled(not self.replacing)
        if self.replacing:
            v=self.store.voice(self.replacing)
            self.clone_person.setText(v.get('person') or '')
            self.clone_dubber.setText(v.get('dubber') or '')
            self.clone_name.setText(v['name']);self.transcript.setPlainText(v.get('refText',''));self.clone_mode.setText('Remplacement : identité, fiche et casting conservés.');self.clone_name.setEnabled(False)
        else:
            self.clone_mode.setText('Nouvelle voix')
            self.clone_name.setEnabled(True)
            self.clone_person.clear()
            self.clone_dubber.clear()
        self.rights.setChecked(False)
    def prepare_replacement(self):
        if not self.selected_voice or not self.store.voice(self.selected_voice).get('refAudio'):raise ValueError('Choisissez une voix clonée.')
        key=self.selected_voice;self.navigate('clone');self.clone_target.setCurrentIndex(self.clone_target.findData(key))
    def clone(self):
        if not self.rights.isChecked():raise ValueError('Confirmez vos droits sur cette référence vocale.')
        file,name,text,lang=self.clone_file.text(),self.clone_name.text(),self.transcript.toPlainText().strip(),self.lang.currentData();start,seconds=self.start.value(),self.seconds.value();replace=self.replacing
        if not file or not text and not self.auto_transcribe.isChecked():raise ValueError('Choisissez un fichier puis transcrivez l’extrait ou activez la transcription automatique.')
        person, dubber = self.clone_person.text(), self.clone_dubber.text()
        auto_language=self.asr_language.currentData()
        def done(v):
            code=next(iter(v['samples']),None);index=self.lang.findData(code)
            if index>=0:self.lang.setCurrentIndex(index)
            self.transcript.setPlainText(v['refText']);self.replacing=None;self.selected_voice=v['id'];self.gender='';self.search.clear();self.refresh_voices();self.navigate('casting');self.status.setText('Référence enregistrée · '+v['name'])
        def prepare():
            transcript=text;actual_lang=lang
            if not transcript:
                result=engine.transcribe(self.store,file,auto_language,start,seconds);transcript=result['text'];actual_lang=result['language']
                if actual_lang not in LANGUAGES:raise ValueError('Langue reconnue non disponible pour le clonage fidèle : '+actual_lang)
            return engine.replace_clone(self.store,replace,file,transcript,actual_lang,start,seconds) if replace else engine.import_clone(self.store,file,name,transcript,actual_lang,start,seconds,person=person,dubber=dubber)
        self.work(prepare,done,'Préparation locale de la référence et transcription si nécessaire…')
    def build_sfx(self):
        page=QWidget();layout=QVBoxLayout(page);layout.setContentsMargins(0,0,0,0)
        card,cl=panel();cl.addWidget(label('STABLE AUDIO 3 SMALL SFX','Section'));cl.addWidget(label('Décrivez le son souhaité, de préférence en anglais.','Muted',True));self.sfx_prompt=QPlainTextEdit();self.sfx_prompt.setPlaceholderText('A low dragon growl echoing in a cave.');cl.addWidget(self.sfx_prompt)
        controls,co=row();self.sfx_duration=QDoubleSpinBox();self.sfx_duration.setRange(1,120);self.sfx_duration.setValue(5);self.sfx_duration.setSuffix(' s');co.addWidget(label('Durée','Muted'));co.addWidget(self.sfx_duration);co.addStretch();cl.addWidget(controls)
        cl.addWidget(button('Générer le bruitage',self.guard(self.generate_sfx),'primary','play'));cl.addWidget(button('Réécouter',self.guard(self.play),'ghost','play'));cl.addWidget(button('Associer au personnage actif',self.guard(self.assign_sfx),'success','check'))
        cl.addWidget(label('Les poids sont téléchargés depuis Modèles, après activation de votre accès Hugging Face. Les bruitages restent locaux.','Small',True));layout.addWidget(card);layout.addStretch();self.sfx_page=page;self.stack.addWidget(page)
    def generate_sfx(self):
        prompt,duration=self.sfx_prompt.toPlainText(),self.sfx_duration.value()
        def done(path):self.last_sfx=path;self.ready_audio(path)
        self.work(lambda:engine.generate_sfx(self.store,prompt,duration),done,'Génération locale du bruitage…')
    def assign_sfx(self):
        if not self.project_id or not self.character_id:raise ValueError('Choisissez un personnage dans le casting.')
        if not getattr(self,'last_sfx',None):raise ValueError('Générez d’abord un bruitage.')
        self.store.edit_character(self.project_id,self.character_id,sfx=str(Path(self.last_sfx).relative_to(self.store.audio)));self.status.setText('Bruitage associé au personnage ; il sera inclus dans casting.json.')
    def manage_model(self,key,remove=False):
        if remove and QMessageBox.question(self,'Supprimer le modèle','Supprimer uniquement les poids privés de ce modèle ? Ils pourront être téléchargés à nouveau. Les voix et projets seront conservés.')!=QMessageBox.Yes:return
        def done(_):self.refresh_models();self.status.setText('Modèle retiré.' if remove else 'Modèle disponible et vérifié.')
        self.work(lambda:engine.remove_model(self.store,key) if remove else engine.download_model(self.store,key),done,'Suppression du modèle privé…' if remove else 'Vérification du modèle et téléchargement si nécessaire…')
    def refresh_cache(self):
        files=engine.preview_files(self.store)
        size=sum(p.stat().st_size for p in files)
        self.cache_info.setText(f'{len(files)} fichiers · {size/1_000_000:.2f} Mo')
        self.cache_button.setEnabled(bool(files) and not self.busy)

    def clear_previews(self):
        if self.busy:return
        if QMessageBox.question(self,'Vider le cache des essais',
                'Supprimer les essais temporaires ? Les voix, extraits de bibliothèque et prises du casting seront conservés.')!=QMessageBox.Yes:
            return
        if self.audio and Path(self.audio) in engine.preview_files(self.store):
            self.player.stop()
            self.audio=None
        self.work(lambda:engine.clear_previews(self.store),
                  lambda count:self.status.setText(f'{count} fichiers supprimés du cache des essais.'),
                  'Nettoyage des essais…')

    def refresh_models(self):
        self.refresh_cache()
        clear(self.model_cards);runtime=Path(os.environ.get('UCASTING_RUNTIME',engine.ROOT/'.runtime'))
        for key,title,desc in [('design','Qwen3-TTS 1.7B · VoiceDesign','Crée une voix à partir de sa description. Les extraits sont ensuite réutilisés.'),('base','Qwen3-TTS 0.6B · Base','Clonage vocal et répliques avec le timbre de votre référence.'),('asr','Whisper large-v3-turbo','Transcription automatique locale, avec détection de langue.'),('expressive','VoxCPM2 · Interprétation expressive','Émotions et consignes de jeu avec votre référence vocale ; timbre susceptible de varier légèrement.')]+[(k,TITLES[k],{'chatterbox':'Clonage multilingue V3, environnement Python séparé.','omnivoice':'Clonage et création de voix, environnement Python séparé.','fish':'Poids partagés ; serveur SGLang-Omni requis. Ne tient pas en VRAM sur une RTX 5080 16 Go.','sfx':'Bruitages depuis une description. Accès Hugging Face soumis aux conditions du fournisseur.'}[k]) for k in TITLES]:
            model=engine.MODELS[key];state=engine.model_status(key);installed=state['installed']
            card,layout=panel();head,hl=row();hl.addWidget(label(title,'Name'),1);hl.addWidget(badge(('Poids prêts · serveur requis' if installed else 'À télécharger') if key=='fish' else ('Poids prêts · accès activé' if installed else 'Accès HF requis') if key=='sfx' else '● Installé' if installed else 'À installer','green' if installed and key not in ('fish','sfx') else 'amber'));layout.addWidget(head);layout.addWidget(label(desc,'Muted',True));
            if key in ADDONS:layout.addWidget(label('Moteur privé prêt' if interpreter(key).is_file() else 'Moteur privé à installer','Small'))
            if installed:
                layout.addWidget(label(('Partagé · vérification SHA-256 avant calcul · ' if state['shared'] else 'Cache · ')+state['location'],'Small',True))
            layout.addWidget(label(model['license']+' · '+model['repo']+f' · {state["bytes"]/1e9:.2f} Go en cache privé','Small'));actions,al=row();al.addStretch();al.addWidget(button('Installer / télécharger',self.guard(lambda k=key:self.manage_model(k,False)),'ghost','import'));remove=button('Supprimer',self.guard(lambda k=key:self.manage_model(k,True)),'ghost','trash');remove.setEnabled(state['removable']);al.addWidget(remove);layout.addWidget(actions);self.model_cards.addWidget(card)
        self.model_cards.addWidget(label('L’inférence utilise le moteur privé mCASTING. Aucun environnement Python tiers n’est modifié.','Small',True))
    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'voice_grid'):QTimer.singleShot(0,self.adapt_cards)
    def adapt_cards(self):
        columns=3 if self.page in ('library','cloned') and self.library_panel.width()>1050 else 2 if self.library_panel.width()>535 else 1
        if getattr(self,'_columns',0)!=columns:self.refresh_voices()
    def closeEvent(self,event):
        if self.busy and not os.environ.get('UCASTING_TEST'):
            if QMessageBox.question(self,'Calcul en cours','Quitter pendant la génération ?')!=QMessageBox.Yes:event.ignore();return
        self.player.stop()
        event.accept()

def main():
    app=QApplication.instance() or QApplication([]);app.setStyle('Fusion');app.setFont(QFont('Inter',11));window=App();window.show();return app.exec()
if __name__=='__main__':raise SystemExit(main())

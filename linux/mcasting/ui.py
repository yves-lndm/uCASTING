"""Ubuntu desktop interface, sharing the store and engine with MCP."""
import json
import queue
import subprocess
import threading
import tkinter as tk
from tkinter import ttk, filedialog, simpledialog, messagebox
from pathlib import Path
from .catalog import LANGUAGES, sample_text
from .core import Store, atomic_json
from . import engine, __version__

class App:
    def __init__(self, root, store=None):
        self.root=root; self.store=store or Store(); self.project_id=None; self.character_id=None; self.audio=None
        self.jobs=queue.Queue(); self.busy=False; self.replacing=None
        root.title('mCASTING · Ubuntu'); root.geometry('1250x820'); root.minsize(1100,820)
        style=ttk.Style(); style.theme_use('clam')
        style.configure('.',font=('Sans',11),background='#eee9df',foreground='#283746')
        style.configure('Treeview',background='#fffdf8',fieldbackground='#fffdf8',rowheight=29)
        style.configure('TButton',padding=(10,7)); style.configure('Title.TLabel',font=('Sans',21,'bold'))
        base=ttk.Frame(root,padding=18); base.pack(fill='both',expand=True)
        ttk.Label(base,text='mCASTING',style='Title.TLabel').pack(anchor='w')
        ttk.Label(base,text='Casting vocal local · Qwen3-TTS · Ubuntu',padding=(0,0,0,12)).pack(anchor='w')
        bar=ttk.Frame(base); bar.pack(fill='x')
        self.project_var=tk.StringVar(); self.project_combo=ttk.Combobox(bar,textvariable=self.project_var,state='readonly',width=34)
        self.project_combo.pack(side='left',padx=(0,8)); self.project_combo.bind('<<ComboboxSelected>>',lambda _:self.select_project())
        for label, fn in [('Nouveau projet',self.new_project),('Importer JSON',self.import_file),('Exporter projet',self.export_file),('Exporter casting.json',self.export_casting)]:
            ttk.Button(bar,text=label,command=self.guard(fn)).pack(side='left',padx=3)
        self.tabs=ttk.Notebook(base); self.tabs.pack(fill='both',expand=True,pady=14)
        casting=ttk.Frame(self.tabs,padding=12); self.tabs.add(casting,text='  Personnages et casting  ')
        split=ttk.Panedwindow(casting,orient='horizontal'); split.pack(fill='both',expand=True)
        left=ttk.Frame(split); right=ttk.Frame(split); split.add(left,weight=1); split.add(right,weight=2)
        ttk.Label(left,text='Personnages').pack(anchor='w')
        self.characters=self.tree(left,('role','voice'),('Rôle','Voix'),height=3)
        self.characters.bind('<<TreeviewSelect>>',lambda _:self.select_character())
        row=ttk.Frame(left); row.pack(fill='x',pady=8)
        for label,fn in [('Ajouter',self.add_character),('Supprimer',self.remove_character)]: ttk.Button(row,text=label,command=self.guard(fn)).pack(side='left',padx=3)
        self.name=tk.StringVar(); self.role=tk.StringVar(); self.style=tk.StringVar()
        for label,var in [('Nom',self.name),('Rôle',self.role),('Consigne de jeu (export uniquement)',self.style)]:
            ttk.Label(left,text=label).pack(anchor='w'); ttk.Entry(left,textvariable=var).pack(fill='x',pady=(0,5))
        ttk.Label(left,text='Répliques (une par ligne)').pack(anchor='w')
        self.lines=tk.Text(left,height=4,wrap='word',font=('Sans',11)); self.lines.pack(fill='x')
        ttk.Button(left,text='Enregistrer le personnage',command=self.guard(self.save_character)).pack(anchor='w',pady=8)
        filters=ttk.Frame(right); filters.pack(fill='x')
        self.search=tk.StringVar(); self.gender=tk.StringVar(value='Tous'); self.lang=tk.StringVar(value='fr')
        ttk.Entry(filters,textvariable=self.search,width=25).pack(side='left',fill='x',expand=True)
        self.search.trace_add('write',lambda *_:self.refresh_voices())
        for var,values,width in [(self.gender,['Tous','man','woman','child','animal','creature','clones'],10),(self.lang,list(LANGUAGES),5)]:
            cb=ttk.Combobox(filters,textvariable=var,values=values,state='readonly',width=width); cb.pack(side='left',padx=4); cb.bind('<<ComboboxSelected>>',lambda _:self.refresh_voices())
        self.voices=self.tree(right,('type','tone','sample'),('Type','Tonalité','Extrait'),height=6)
        self.voices.bind('<<TreeviewSelect>>',lambda _:self.voice_details())
        self.details=tk.StringVar(value='Choisissez une voix pour voir sa recette.')
        detail_label=ttk.Label(right,textvariable=self.details,wraplength=570); detail_label.pack(fill='x',pady=8)
        right.bind('<Configure>',lambda e:detail_label.configure(wraplength=max(200,e.width-12)))
        actions=ttk.Frame(right); actions.pack(fill='x')
        ttk.Button(actions,text='Écouter / créer extrait',command=self.guard(self.preview)).pack(side='left',padx=3)
        ttk.Button(actions,text='Attribuer la voix',command=self.guard(self.assign)).pack(side='left',padx=3)
        ttk.Button(actions,text='Retirer',command=self.guard(self.unassign)).pack(side='left',padx=3)
        ttk.Label(right,text='Texte à générer avec cette voix').pack(anchor='w',pady=(12,0))
        self.text=tk.Text(right,height=3,wrap='word',font=('Sans',11)); self.text.insert('1.0','Bonjour, bienvenue dans notre nouveau projet.'); self.text.pack(fill='x')
        actions=ttk.Frame(right); actions.pack(fill='x',pady=8)
        ttk.Button(actions,text='Générer localement',command=self.guard(self.generate)).pack(side='left',padx=3)
        ttk.Button(actions,text='Lire le dernier audio',command=self.guard(self.play)).pack(side='left',padx=3)
        clone_tab=ttk.Frame(self.tabs); self.tabs.add(clone_tab,text='  Clonage vocal  ')
        canvas=tk.Canvas(clone_tab,highlightthickness=0,background='#eee9df')
        scrollbar=ttk.Scrollbar(clone_tab,orient='vertical',command=canvas.yview); canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right',fill='y'); canvas.pack(side='left',fill='both',expand=True)
        clone=ttk.Frame(canvas,padding=20); clone_window=canvas.create_window(0,0,window=clone,anchor='nw')
        clone.bind('<Configure>',lambda _:canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>',lambda e:canvas.itemconfigure(clone_window,width=e.width))
        ttk.Label(clone,text='Importer une référence vocale',style='Title.TLabel').pack(anchor='w')
        ttk.Label(clone,text='Utilisez une voix que vous avez le droit d’utiliser. WAV, MP3 et M4A sont convertis localement avec FFmpeg.\nLa transcription doit correspondre exactement à l’extrait sélectionné.').pack(anchor='w',pady=12)
        self.clone_name=tk.StringVar(); self.clone_file=tk.StringVar(); self.start=tk.StringVar(value='0'); self.seconds=tk.StringVar(value='20')
        for label,var in [('Nom de la voix',self.clone_name),('Fichier audio',self.clone_file),('Début en secondes',self.start),('Durée (1 à 30 secondes)',self.seconds)]:
            ttk.Label(clone,text=label).pack(anchor='w'); ttk.Entry(clone,textvariable=var,width=75).pack(anchor='w',pady=(0,8))
        ttk.Button(clone,text='Choisir le fichier',command=lambda:self.clone_file.set(filedialog.askopenfilename() or self.clone_file.get())).pack(anchor='w')
        ttk.Label(clone,text='Transcription exacte · langue choisie dans le casting').pack(anchor='w',pady=(15,0))
        self.transcript=tk.Text(clone,height=4,width=80); self.transcript.pack(anchor='w')
        self.rights=tk.BooleanVar(); ttk.Checkbutton(clone,text='Je dispose des droits sur cette référence vocale.',variable=self.rights).pack(anchor='w',pady=12)
        ttk.Button(clone,text='Préparer le remplacement de la voix sélectionnée',command=self.guard(self.prepare_replacement)).pack(anchor='w',pady=4)
        ttk.Button(clone,text='Enregistrer la référence (ajout ou remplacement)',command=self.guard(self.clone)).pack(anchor='w')
        ttk.Button(clone,text='Annuler le remplacement / nouvelle voix',command=self.cancel_replacement).pack(anchor='w',pady=4)
        self.clone_mode=tk.StringVar(value='Nouvelle voix'); ttk.Label(clone,textvariable=self.clone_mode).pack(anchor='w')
        info=ttk.Frame(self.tabs,padding=20); self.tabs.add(info,text='  Installation et informations  ')
        info_text=(f'mCASTING Ubuntu {__version__}\nSources amont : Starbudweiser · licence MIT (LICENSE).\n\nDonnées : {self.store.home}\nMoteur privé : {engine.python()}\n\nLe premier extrait télécharge Qwen VoiceDesign (~4 Go). Les répliques utilisent Qwen Base\npour préserver le timbre de l’extrait. Le premier calcul peut prendre plusieurs minutes.\nCUDA est utilisé uniquement après un calcul de vérification ; repli CPU sinon.\n\nServeur MCP : linux/mcasting-mcp (stdio).\nMises à jour : publication distante en attente de validation du propriétaire GitHub.\n\nPortage initial : émotions conservées dans l’export, mais non appliquées par Qwen Base.\nBase de répliques, bruitages, services cloud et transcription automatique non portés.\n\nCode MIT : Copyright (c) 2026 Starbudweiser. Modèles Qwen : Apache-2.0.\nRéférences audio : droits à vérifier pour chaque source. Aucune voix tierce fournie.')
        ttk.Label(info,text=info_text,justify='left').pack(anchor='w')
        self.status=tk.StringVar(value='Prêt · aucune génération en cours'); ttk.Label(base,textvariable=self.status).pack(fill='x')
        self.refresh_projects(); self.refresh_voices(); root.after(100,self.poll)
    def tree(self,parent,columns,labels,height):
        frame=ttk.Frame(parent); frame.pack(fill='both',expand=True,pady=8)
        tree=ttk.Treeview(frame,columns=columns,height=height,selectmode='browse'); tree.heading('#0',text='Nom'); tree.column('#0',width=150)
        for c,l in zip(columns,labels): tree.heading(c,text=l); tree.column(c,width=105)
        sb=ttk.Scrollbar(frame,orient='vertical',command=tree.yview); tree.configure(yscrollcommand=sb.set)
        tree.pack(side='left',fill='both',expand=True); sb.pack(side='right',fill='y'); return tree
    def guard(self,fn):
        def wrapped():
            try: return fn()
            except Exception as e: self.status.set(str(e)); messagebox.showerror('mCASTING',str(e),parent=self.root)
        return wrapped
    def refresh_projects(self):
        self.projects=self.store.projects(); self.project_combo['values']=[p['name'] for p in self.projects]
        if self.projects:
            p=next((p for p in self.projects if p['id']==self.project_id),self.projects[0]); self.project_var.set(p['name']); self.select_project()
    def select_project(self):
        p=self.store.project(self.project_var.get()); self.project_id=p['id']; self.lang.set(p['lang']); self.refresh_characters()
    def refresh_characters(self):
        self.characters.delete(*self.characters.get_children())
        if not self.project_id:return
        for c in self.store.project(self.project_id)['characters']:
            self.characters.insert('', 'end',iid=c['id'],text=c['name'],values=(c['role'],c.get('voiceID','—')))
    def select_character(self):
        sel=self.characters.selection()
        if not sel:return
        self.character_id=sel[0]; c=next(c for c in self.store.project(self.project_id)['characters'] if c['id']==self.character_id)
        self.name.set(c['name']); self.role.set(c['role']); self.style.set(c.get('style','')); self.lines.delete('1.0','end'); self.lines.insert('1.0','\n'.join(c['lines']))
        if c.get('voiceID') in self.voices.get_children(): self.voices.selection_set(c['voiceID']); self.voices.see(c['voiceID'])
    def refresh_voices(self):
        if not hasattr(self,'voices'):return
        self.voices.delete(*self.voices.get_children()); query=self.search.get().casefold(); gender=self.gender.get()
        for v in self.store.voices():
            if query not in json.dumps(v,ensure_ascii=False).casefold():continue
            if gender=='clones' and not v.get('refAudio'):continue
            if gender not in ('Tous','clones') and v['gender']!=gender:continue
            self.voices.insert('','end',iid=v['id'],text=v['name'],values=(v['gender'],v['tone'],'✓' if self.lang.get() in v['samples'] else 'à créer'))
    def voice_id(self):
        sel=self.voices.selection()
        if not sel: raise ValueError('Choisissez une voix')
        return sel[0]
    def voice_details(self):
        if self.voices.selection():
            v=self.store.voice(self.voice_id()); self.details.set(v['recipe'] or 'Référence clonée : '+v.get('refText',''))
    def new_project(self):
        name=simpledialog.askstring('Nouveau projet','Nom du projet',parent=self.root)
        if not name:return
        folder=filedialog.askdirectory(title='Dossier cible du casting')
        if not folder:return
        r=self.store.import_project(dict(name=name,folder=folder,lang=self.lang.get(),characters=[])); self.project_id=r['project']; self.refresh_projects()
    def import_file(self):
        path=filedialog.askopenfilename(filetypes=[('Projet JSON','*.json')])
        if not path:return
        spec=json.loads(Path(path).read_text()); name=None
        if isinstance(spec,list):name=simpledialog.askstring('Importer','Nom du projet',parent=self.root)
        r=self.store.import_project(spec,name=name); self.project_id=r['project']; self.refresh_projects(); self.status.set('Projet importé ; casting existant conservé')
    def export_file(self):
        path=filedialog.asksaveasfilename(defaultextension='.json',initialfile='project.json')
        if path: atomic_json(Path(path),self.store.export_project(self.project_id)); self.status.set('Projet exporté : '+path)
    def export_casting(self):
        if not self.project_id:raise ValueError('Choisissez un projet')
        folder=filedialog.askdirectory(title='Dossier de destination du casting.json')
        if folder:self.status.set('Casting exporté : '+self.store.write_casting(self.project_id,folder))
    def add_character(self):
        if not self.project_id:raise ValueError('Créez un projet')
        name=simpledialog.askstring('Personnage','Nom',parent=self.root)
        if name:
            p=self.store.project(self.project_id); self.store.import_project(dict(name=p['name'],languages=p['langs'],characters=[dict(name=name)])); self.refresh_characters()
    def save_character(self):
        if not self.character_id:raise ValueError('Choisissez un personnage')
        if not self.name.get().strip():raise ValueError('Nom requis')
        self.store.edit_character(self.project_id,self.character_id,name=self.name.get(),role=self.role.get(),style=self.style.get(),lines=self.lines.get('1.0','end').strip().splitlines()); self.refresh_characters(); self.status.set('Personnage enregistré')
    def remove_character(self):
        if not self.character_id:raise ValueError('Choisissez un personnage')
        if messagebox.askyesno('Supprimer','Supprimer ce personnage du casting ?'):
            self.store.remove_character(self.project_id,self.character_id); self.character_id=None; self.refresh_characters()
    def assign(self):
        if not self.character_id:raise ValueError('Choisissez un personnage')
        self.store.edit_character(self.project_id,self.character_id,voiceID=self.voice_id(),style=self.style.get()); self.refresh_characters(); self.status.set('Voix attribuée')
    def unassign(self):
        if not self.character_id:raise ValueError('Choisissez un personnage')
        self.store.edit_character(self.project_id,self.character_id,voiceID=None); self.refresh_characters()
    def work(self,fn,done):
        if self.busy:raise ValueError('Une opération audio est déjà en cours')
        self.busy=True; self.status.set('Calcul local en cours… Le premier téléchargement peut prendre plusieurs minutes.')
        def run():
            try:self.jobs.put((done,fn(),None))
            except Exception as e:self.jobs.put((done,None,e))
        threading.Thread(target=run,daemon=True).start()
    def poll(self):
        try:
            done,value,error=self.jobs.get_nowait(); self.busy=False
            if error:self.status.set('Échec : '+str(error)); messagebox.showerror('Moteur vocal',str(error),parent=self.root)
            else:done(value)
        except queue.Empty:pass
        self.root.after(100,self.poll)
    def ready_audio(self,path):
        self.audio=path; self.status.set('Audio généré : '+path); self.refresh_voices(); self.play()
    def preview(self):
        v=self.store.voice(self.voice_id()); lang=self.lang.get(); sample=v['samples'].get(lang) or v.get('refAudio')
        if sample:self.audio=str(self.store.audio/sample); self.play(); return
        self.work(lambda:engine.generate(self.store,v['id'],sample_text(v,lang),lang),self.ready_audio)
    def generate(self):
        v=self.voice_id(); text=self.text.get('1.0','end').strip(); lang=self.lang.get()
        self.work(lambda:engine.generate(self.store,v,text,lang),self.ready_audio)
    def play(self):
        if not self.audio:raise ValueError('Aucun audio généré')
        if hasattr(self,'player') and self.player.poll() is None:self.player.terminate()
        self.player=subprocess.Popen(['ffplay','-nodisp','-autoexit','-loglevel','error',self.audio],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        self.status.set('Lecture : '+self.audio)
    def prepare_replacement(self):
        v=self.store.voice(self.voice_id())
        if not v.get('refAudio'):raise ValueError('Sélectionnez une voix clonée dans le casting')
        self.replacing=v['id']; self.clone_name.set(v['name']); self.transcript.delete('1.0','end'); self.transcript.insert('1.0',v.get('refText','')); self.rights.set(False)
        self.clone_mode.set('Remplacement : '+v['name']+' · identité, fiche et casting conservés')
        self.tabs.select(1)
    def cancel_replacement(self):
        self.replacing=None; self.clone_mode.set('Nouvelle voix')
    def clone(self):
        if not self.rights.get():raise ValueError('Confirmez vos droits sur la voix')
        file,name,text,lang=self.clone_file.get(),self.clone_name.get(),self.transcript.get('1.0','end').strip(),self.lang.get()
        start,seconds=float(self.start.get()),float(self.seconds.get())
        replacing=self.replacing
        def done(v):
            self.cancel_replacement(); self.refresh_voices(); self.tabs.select(0); self.status.set('Référence enregistrée : '+v['name'])
        self.work(lambda:engine.replace_clone(self.store,replacing,file,text,lang,start,seconds) if replacing else engine.import_clone(self.store,file,name,text,lang,start,seconds),done)

def main():
    root=tk.Tk(); App(root); root.mainloop()
if __name__=='__main__':main()

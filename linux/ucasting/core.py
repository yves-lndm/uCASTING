"""Project/casting formats adapted from Sources/Core (MIT, Starbudweiser)."""
import copy
import fcntl
import json
import os
import tempfile
import uuid
from contextlib import contextmanager
from pathlib import Path
from .catalog import recipes, LANGUAGES, sample_text

def set_clone_names(voice, person=None, dubber=None):
    for key, value in (('person', person), ('dubber', dubber)):
        if value is None:
            continue
        if not isinstance(value, str):
            raise ValueError('Nom invalide')
        if value.strip():
            voice[key] = value.strip()
        else:
            voice.pop(key, None)

def uid(): return str(uuid.uuid4()).upper()

def atomic_json(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.'+path.name)
    try:
        with os.fdopen(fd, 'w') as f:
            json.dump(value, f, ensure_ascii=False, indent=2, sort_keys=True); f.write('\n'); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

class Store:
    def __init__(self, home=None):
        self.home = Path(home or os.environ.get('UCASTING_DATA', Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local/share'))/'ucasting')).expanduser().resolve()
        self.home.mkdir(parents=True, exist_ok=True)
        self.audio = self.home/'audio'; self.audio.mkdir(exist_ok=True)
    @contextmanager
    def lock(self, name='data'):
        with (self.home/(name+'.lock')).open('a') as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            yield
    def load(self, name, default):
        path = self.home/(name+'.json')
        # Corrupt files are surfaced, never silently replaced.
        return json.loads(path.read_text()) if path.exists() else copy.deepcopy(default)
    def save(self, name, value): atomic_json(self.home/(name+'.json'),value)
    def projects(self): return self.load('projects',[])
    def voices(self): return self.load('voices',recipes())
    def project(self, key): return find(self.projects(),key)
    def voice(self, key): return find(self.voices(),key)
    @staticmethod
    def validate_voice_fields(values):
        allowed={'name','person','dubber','character','source_kind','source','gender','tags'}
        if set(values)-allowed:raise ValueError('Champ de voix inconnu')
        if 'name' in values and not values['name'].strip():raise ValueError('Nom de voix requis')
        if values.get('source_kind','other') not in ('game','film','series','other'):raise ValueError('Type de source inconnu')
        if values.get('gender','man') not in ('man','woman','child','animal','creature'):raise ValueError('Genre de voix inconnu')
        if 'tags' in values and (not isinstance(values['tags'],list) or any(not isinstance(t,str) for t in values['tags'])):raise ValueError('Étiquettes invalides')
        for key in ('source', 'character'):
            if key in values and not isinstance(values[key], str):
                raise ValueError('Champ de voix invalide')
    def update_voice(self,key,**values):
        self.validate_voice_fields(values)
        with self.lock():
            voices=self.voices();voice=find(voices,key)
            if not voice.get('refAudio'):raise ValueError('Seules les fiches des voix clonées sont modifiables')
            set_clone_names(voice, values.pop('person', None), values.pop('dubber', None))
            voice.update(values);self.save('voices',voices);return voice
    def remove_voice(self,key):
        with self.lock():
            voices=self.voices();voice=find(voices,key)
            if not voice.get('refAudio'):raise ValueError('Les recettes de la bibliothèque sont conservées')
            projects=self.projects()
            if any(c.get('voiceID')==voice['id'] for p in projects for c in p['characters']):raise ValueError('Cette voix est attribuée : retirez ses attributions avant de la supprimer')
            voices.remove(voice);self.save('voices',voices)
    def remove_project(self,key):
        with self.lock():
            projects=self.projects();project=find(projects,key);projects.remove(project);self.save('projects',projects)
    def set_languages(self,key,languages):
        if not 1<=len(languages)<=2 or len(set(languages))!=len(languages) or any(l not in LANGUAGES for l in languages):raise ValueError('Une ou deux langues distinctes requises')
        with self.lock():
            projects=self.projects();p=find(projects,key)
            for c in p['characters']:
                c.setdefault('altLines',{})[p['lang']]=c.get('lines',[])
                c['lines']=c['altLines'].get(languages[0],[])
            p['lang']=languages[0];p['langs']=languages;self.save('projects',projects);return p
    def import_project(self, spec, name=None, dry_run=False, mode='merge'):
        if isinstance(spec,list): spec={'characters':spec}
        if spec.get('format', 'mcasting-project/1') != 'mcasting-project/1': raise ValueError('Format de projet inconnu')
        name = name or spec.get('name')
        if not isinstance(name,str) or not name.strip(): raise ValueError('Nom du projet requis')
        if mode not in ('merge','replace'): raise ValueError('Mode inconnu')
        languages = spec.get('languages') or [spec.get('lang','fr')]
        if not isinstance(languages,list) or not 1<=len(languages)<=2 or len(set(languages))!=len(languages) or any(l not in LANGUAGES for l in languages): raise ValueError('Choisir une ou deux langues Qwen valides')
        folder = spec.get('folder')
        if folder and not Path(folder).is_absolute(): raise ValueError('Le dossier cible doit être absolu')
        with self.lock():
            projects = self.projects()
            p = next((p for p in projects if p['name'].casefold()==name.casefold()),None)
            created = p is None
            if created:
                p = dict(id=uid(),name=name,lang=languages[0],langs=languages,characters=[]); projects.append(p)
            if p['lang']!=languages[0]:
                for character in p['characters']:
                    character.setdefault('altLines',{})[p['lang']]=character.get('lines',[])
                    character['lines']=character['altLines'].get(languages[0],[])
            p['lang']=languages[0]; p['langs']=languages
            if folder: p['folder']=folder
            seen=set(); added=[]; updated=[]
            items=spec.get('characters',[])
            if not isinstance(items,list): raise ValueError('characters doit être un tableau')
            for it in items:
                if not isinstance(it,dict) or not isinstance(it.get('name'),str) or not it['name'].strip(): raise ValueError('Personnage sans nom')
                key=it.get('id') or it.get('key')
                c = next((c for c in p['characters'] if key and (c.get('key')==key or c['id']==key)),None)
                if c is None: c=next((c for c in p['characters'] if c['name'].casefold()==it['name'].casefold()),None)
                if c is None:
                    c=dict(id=uid(),name=it['name'],role='',lines=[],style=''); p['characters'].append(c); added.append(it['name'])
                else: updated.append(it['name'])
                if c['id'] in seen: raise ValueError('Personnage en double dans cet import')
                seen.add(c['id']); c['name']=it['name']
                if key: c['key']=key
                for src,dst in [('role','role'),('notes','notes'),('kind','kind'),('line_count','lineCount'),('current_voice','current'),('assigned_lines','assigned'),('fx','fx'),('sfx','sfx')]:
                    if src in it: c[dst]=it[src]
                if 'lines' in it:
                    lines=it['lines']
                    if isinstance(lines,dict):
                        if any(not isinstance(v,list) or any(not isinstance(s,str) for s in v) for v in lines.values()): raise ValueError('Répliques invalides')
                        c['altLines']=lines; lines=lines.get(p['lang'],next(iter(lines.values()),[]))
                    if not isinstance(lines,list) or any(not isinstance(s,str) for s in lines): raise ValueError('Répliques invalides')
                    c['lines']=lines
                # Round-trip exports may supply casting; existing assignments always win.
                if not c.get('voiceID') and it.get('casting'):
                    casting=it['casting']; self.voice(casting['voice_id']); c['voiceID']=casting['voice_id']; c['style']=casting.get('style','');c['delivery']=casting.get('delivery','faithful');c['emotion']=casting.get('emotion','neutral')
            if mode=='replace': p['characters']=[c for c in p['characters'] if c['id'] in seen]
            if not dry_run: self.save('projects',projects)
            return dict(project=p['id'],project_created=created,created=added,updated=updated,dry_run=dry_run)
    def edit_character(self, project, character, **values):
        with self.lock():
            projects=self.projects(); p=find(projects,project); c=find(p['characters'],character)
            if 'voiceID' in values and values['voiceID']: self.voice(values['voiceID'])
            if any(k not in ('name','role','lines','style','voiceID','notes','delivery','emotion','fx','kind','sfx') for k in values): raise ValueError('Champ non modifiable')
            if values.get('delivery','faithful') not in ('faithful','expressive','chatterbox','omnivoice','fish'):raise ValueError('Mode de génération invalide')
            if 'emotion' in values:
                from .delivery import EMOTIONS
                if values['emotion'] not in EMOTIONS:raise ValueError('Émotion inconnue')
            if 'fx' in values and values['fx']:
                from .effects import PRESETS
                if values['fx'] not in PRESETS:raise ValueError('Effet inconnu')
            c.update(values)
            if 'lines' in values and c.get('altLines') is not None:c['altLines'][p['lang']]=values['lines']
            self.save('projects',projects)
            return c
    def remove_character(self, project, character):
        with self.lock():
            projects=self.projects(); p=find(projects,project); c=find(p['characters'],character)
            p['characters'].remove(c); self.save('projects',projects)
    def export_project(self, key):
        p=self.project(key)
        chars=[]
        for c in p['characters']:
            lines = c['lines']
            if c.get('altLines'):
                lines = dict(c['altLines'])
                if c['lines']:
                    lines[p['lang']] = c['lines']
            it=dict(id=c.get('key',c['id']),name=c['name'],role=c['role'],lines=lines)
            for a,b in [('notes','notes'),('kind','kind'),('lineCount','line_count'),('current','current_voice'),('assigned','assigned_lines'),('fx','fx'),('sfx','sfx')]:
                if a in c: it[b]=c[a]
            if c.get('voiceID'): it['casting']=dict(voice_id=c['voiceID'],style=c.get('style',''),delivery=c.get('delivery','faithful'),emotion=c.get('emotion','neutral'))
            chars.append(it)
        return dict(format='mcasting-project/1',name=p['name'],lang=p['lang'],languages=p['langs'],folder=p.get('folder'),characters=chars)
    def casting(self,key):
        p=self.project(key); voices={v['id']:v for v in self.voices()}; out={}
        for c in p['characters']:
            if not c.get('voiceID'): continue
            v=voices[c['voiceID']]
            samples={l:str((self.audio/f).resolve()) for l,f in v['samples'].items()}
            timbre='fr' if 'fr' in samples else next(iter(sorted(samples)),p['lang'])
            lang=p['lang'] if p['lang'] in samples else timbre
            e=dict(voice_id=v['id'],engine=v['engine'],recipe=v['recipe'],style=c.get('style',''),name=c['name'],role=c['role'],samples=samples)
            if samples:
                e['sample']=samples[lang]
                if not v.get('refAudio'):
                    e.update(timbre_ref_audio=samples[timbre],timbre_ref_text=sample_text(v,timbre))
            if v.get('refAudio'): e.update(ref_audio=str((self.audio/v['refAudio']).resolve()),ref_text=v.get('refText',''))
            if c.get('altLines'): e['lines_alt']=c['altLines']
            if c.get('assigned'): e['assigned_lines']=c['assigned']
            if c.get('fx'):
                from .effects import filter_for
                e.update(fx=c['fx'],fx_ffmpeg=filter_for(c['fx']))
            if v['engine'].startswith('qwen3'): e['acting_model']='Qwen/Qwen3-TTS-12Hz-0.6B-Base'
            if c.get('sfx'):e['sfx']=str((self.audio/c['sfx']).resolve())
            if c.get('delivery') in ('chatterbox','omnivoice','fish'):
                from .backends import MODELS,DELIVERY_MODELS
                e['acting_model']=MODELS[DELIVERY_MODELS[c['delivery']]]['repo']
            if c.get('delivery')=='expressive':
                from .delivery import instruction
                e['acting_model']='openbmb/VoxCPM2';e['style']=instruction(c.get('emotion','neutral'),c.get('style',''))
            out[c['id']]=e
        return dict(format='mcasting/1',project=p['name'],lang=p['lang'],languages=p['langs'],characters=out)
    def write_casting(self,key,folder=None):
        p=self.project(key); folder=folder or p.get('folder')
        if not folder or not Path(folder).is_absolute(): raise ValueError('Choisir un dossier cible absolu')
        path=Path(folder)/'casting.json'; atomic_json(path,self.casting(key)); return str(path)

def find(items,key):
    for item in items:
        if item['id']==key or item['name'].casefold()==str(key).casefold(): return item
    raise ValueError(f'Identifiant inconnu : {key}')

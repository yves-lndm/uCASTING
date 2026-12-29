"""Local line library: upstream SQLite/FTS5 schema and mcasting-inbox/1 packets.

Adapted from Starbudweiser's LinesStore/InboxImporter (MIT). Audio and databases
stay in the user's data directory; publication never contains their contents.
"""
from contextlib import contextmanager
import csv
import io
import json
import math
import re
import shutil
import sqlite3
import time
import uuid
from pathlib import Path
from .core import atomic_json, find, uid

TAGS={'laugh':'Rire','scream':'Cri','insult':'Insulte','greeting':'Salut','question':'Question','threat':'Menace','exclamation':'Exclamation'}
KINDS={'game':'Jeu','film':'Film','series':'Série','other':'Autre'}

def safe(value):
    return ''.join(c if c.isalnum() or c=='-' else '-' for c in str(value).lower()) or 'source'

def packet_file(root,rel):
    root=Path(root).resolve()
    if not isinstance(rel,str) or not rel or Path(rel).is_absolute() or '..' in Path(rel).parts:
        raise ValueError('Chemin audio de paquet invalide')
    path=root/rel
    if not path.resolve().is_relative_to(root) or not path.is_file() or any(p.is_symlink() for p in (path,*path.parents) if p!=root and p.is_relative_to(root)):
        raise ValueError('Audio absent ou lien hors du paquet : '+rel)
    return path

class Lines:
    def __init__(self,store):
        self.store=store;self.home=store.home/'lines';self.home.mkdir(exist_ok=True)
        self.inbox=store.home/'Inbox';self.inbox.mkdir(exist_ok=True)
        with self.connect() as db:
            db.executescript('''
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS sources(id TEXT PRIMARY KEY,title TEXT,kind TEXT,imported REAL);
            CREATE TABLE IF NOT EXISTS lines(id INTEGER PRIMARY KEY,source TEXT,key TEXT,text TEXT,character TEXT,lang TEXT,duration REAL,tags TEXT,audio TEXT);
            CREATE INDEX IF NOT EXISTS lines_source ON lines(source);
            CREATE VIRTUAL TABLE IF NOT EXISTS lines_fts USING fts5(text,character,tokenize='unicode61 remove_diacritics 2');
            ''')
    @contextmanager
    def connect(self):
        db=sqlite3.connect(self.store.home/'lines.sqlite',timeout=10);db.row_factory=sqlite3.Row
        try:
            with db:yield db
        finally:db.close()
    def sources(self):
        with self.connect() as db:
            out=[]
            for row in db.execute('SELECT s.*,COUNT(l.id) AS count,GROUP_CONCAT(DISTINCT l.lang) AS langs FROM sources s LEFT JOIN lines l ON l.source=s.id GROUP BY s.id ORDER BY s.title'):
                value=dict(row);value['langs']=sorted(filter(None,(value['langs'] or '').split(',')));out.append(value)
            return out
    def characters(self,source=None):
        with self.connect() as db:
            return [dict(row) for row in db.execute('SELECT character,COUNT(*) AS count FROM lines WHERE character<>?'+(' AND source=?' if source else '')+' GROUP BY character ORDER BY count DESC',('',source) if source else ('',))]
    def record(self,row):
        out=dict(row);out['tags']=list(filter(None,(out['tags'] or '').split(',')))
        out['audio']=str((self.home/out['audio']).resolve()) if out['audio'] else None
        return out
    def search(self,text='',sources=None,character='',lang='',tags=None,min_duration=None,max_duration=None,limit=200,offset=0):
        where=[];values=[];words=re.findall(r'[^\W_]+',text.lower(),re.UNICODE)
        if words:
            where.append('l.id IN (SELECT rowid FROM lines_fts WHERE lines_fts MATCH ?)');values.append(' '.join('"'+w+'"*' for w in words))
        if sources:
            where.append('l.source IN ('+','.join('?' for _ in sources)+')');values.extend(sources)
        if character:where.append('l.character LIKE ?');values.append('%'+character+'%')
        if lang:where.append('l.lang=?');values.append(lang)
        for tag in tags or []:where.append('l.tags LIKE ?');values.append('%,'+tag+',%')
        for op,value in [('>=',min_duration),('<',max_duration)]:
            if value is not None:
                value=float(value)
                if not math.isfinite(value) or value<0:raise ValueError('Durée invalide')
                where.append('l.duration '+op+' ?');values.append(value)
        clause=' WHERE '+' AND '.join(where) if where else ''
        with self.connect() as db:
            total=db.execute('SELECT COUNT(*) FROM lines l'+clause,values).fetchone()[0]
            sql='SELECT l.*,s.title AS sourceTitle,s.kind AS sourceKind FROM lines l LEFT JOIN sources s ON s.id=l.source'+clause+' ORDER BY (l.text=\'\'),l.source,l.id'
            if limit is not None:sql+=' LIMIT ? OFFSET ?';values.extend([max(1,min(2000,int(limit))),max(0,int(offset))])
            return dict(total=total,lines=[self.record(r) for r in db.execute(sql,values)])
    def get(self,key):
        with self.connect() as db:
            row=db.execute('SELECT l.*,s.title AS sourceTitle,s.kind AS sourceKind FROM lines l LEFT JOIN sources s ON s.id=l.source WHERE l.id=?',(int(key),)).fetchone()
            if row is None:raise ValueError('Réplique inconnue')
            return self.record(row)
    def replace(self,source,title,kind,rows):
        if not title.strip() or kind not in KINDS or not rows:raise ValueError('Source, type et répliques requis')
        source=safe(source);clean=[];keys=set()
        for index,row in enumerate(rows):
            key=str(row.get('key') or f'{index+1:05d}')
            if key in keys:raise ValueError('Clé de réplique en double : '+key)
            keys.add(key);duration=float(row.get('duration') or 0)
            if not math.isfinite(duration) or duration<0:raise ValueError('Durée de réplique invalide')
            tags=row.get('tags') or []
            if not isinstance(tags,list) or any(not isinstance(t,str) or ',' in t or '%' in t for t in tags):raise ValueError('Étiquettes invalides')
            clean.append((source,key,str(row.get('text') or ''),str(row.get('character') or ''),str(row.get('lang') or '').lower(),duration,','+','.join(tags)+',' if tags else '',row.get('audio')))
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('DELETE FROM lines_fts WHERE rowid IN (SELECT id FROM lines WHERE source=?)',(source,));db.execute('DELETE FROM lines WHERE source=?',(source,))
            db.execute('INSERT OR REPLACE INTO sources VALUES(?,?,?,?)',(source,title,kind,time.time()))
            # Never reuse deleted rowids: selected/deleted ids must not identify a new source.
            next_id=max(int(time.time_ns()//1000),db.execute('SELECT COALESCE(MAX(id),0)+1 FROM lines').fetchone()[0])
            for index,row in enumerate(clean):
                key=next_id+index;db.execute('INSERT INTO lines VALUES(?,?,?,?,?,?,?,?,?)',(key,*row));db.execute('INSERT INTO lines_fts(rowid,text,character) VALUES(?,?,?)',(key,row[2],row[3]))
        return dict(kind='lines',title=title,count=len(rows),source=source)
    def remove(self,ids=None,source=None):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if source:keys=[r[0] for r in db.execute('SELECT id FROM lines WHERE source=?',(source,))]
            else:keys=[int(key) for key in ids or []]
            count=0
            for key in keys:
                db.execute('DELETE FROM lines_fts WHERE rowid=?',(key,));count+=db.execute('DELETE FROM lines WHERE id=?',(key,)).rowcount
            db.execute('DELETE FROM sources WHERE id NOT IN (SELECT DISTINCT source FROM lines)')
        # Assigned lines hold snapshots including audio. Keep files for these and rollback.
        return count
    def assign(self,project,character,key,mode='inspiration',text='',emotion=''):
        if mode not in ('inspiration','original'):raise ValueError('Mode d’attribution inconnu')
        record=self.get(key)
        if mode=='inspiration' and not text.strip():raise ValueError('Saisissez le texte à dire en mode inspiration')
        entry=dict(id=uid(),text=text.strip() if mode=='inspiration' else record['text'],original=record['text'],source=record['sourceTitle'],key=record['key'],speaker=record['character'],audio=record['audio'],mode=mode,emotion=emotion or None)
        with self.store.lock():
            projects=self.store.projects();p=find(projects,project);c=find(p['characters'],character);c.setdefault('assigned',[]).append(entry);self.store.save('projects',projects)
        return entry
    def unassign(self,project,character,key):
        with self.store.lock():
            projects=self.store.projects();p=find(projects,project);c=find(p['characters'],character);c['assigned']=[a for a in c.get('assigned',[]) if a['id']!=key];self.store.save('projects',projects)
    def import_package(self,directory):
        directory=Path(directory)
        if directory.is_symlink():raise ValueError('Un paquet ne peut pas être un lien')
        manifest=json.loads(packet_file(directory,'manifest.json').read_text())
        if manifest.get('format')!='mcasting-inbox/1':raise ValueError('Format de paquet inconnu')
        source=manifest.get('source') or {};title=source.get('title') or directory.name
        if manifest.get('kind')=='voice':
            from . import engine
            voice=manifest.get('voice') or {};audio=packet_file(directory,voice.get('audio'))
            if not voice.get('name') or not voice.get('text'):raise ValueError('Nom et transcription de la voix requis')
            app = (manifest.get('origin') or {}).get('app')
            origin = ' · '.join([app, title]) if app else title
            fields = {k: voice[k] for k in ('character','gender','tags') if voice.get(k) is not None}
            fields.update(source=origin, source_kind=source.get('kind','other'))
            engine.import_clone(self.store, str(audio), voice['name'], voice['text'],
                                voice.get('lang','fr'), 0, 30, inbox=fields)
            return dict(kind='voice',title=title,count=1,voiceName=voice['name'])
        if manifest.get('kind')!='lines':raise ValueError('Type de paquet inconnu')
        rows=manifest.get('lines')
        if not isinstance(rows,list) or not rows:raise ValueError('Paquet sans répliques')
        # Validate all references before copying or replacing the existing source.
        files={i:packet_file(directory,r['audio']) for i,r in enumerate(rows) if r.get('audio')}
        sid=safe(source.get('id') or title);destination=self.home/(sid+'-'+uuid.uuid4().hex)
        destination.mkdir();prepared=[]
        try:
            for i,row in enumerate(rows):
                item=dict(row);item['audio']=None
                if i in files:
                    dest=destination/(str(i)+files[i].suffix);shutil.copyfile(files[i],dest);item['audio']=str(dest.relative_to(self.home))
                prepared.append(item)
            return self.replace(sid,title,source.get('kind','other'),prepared)
        except Exception:
            shutil.rmtree(destination);raise
    def process_inbox(self):
        result=[]
        with self.store.lock('inbox'):
            for directory in sorted(self.inbox.iterdir()):
                if directory.name.startswith('.') or directory.name=='failed' or not directory.is_dir():continue
                if not (directory/'manifest.json').exists():continue
                try:
                    value=self.import_package(directory);result.append(value);shutil.rmtree(directory)
                except Exception as error:
                    # Reject symlinks without moving/writing through the target.
                    if directory.is_symlink():continue
                    failed=self.inbox/'failed';failed.mkdir(exist_ok=True);target=failed/(directory.name+'-'+uuid.uuid4().hex[:8]);directory.rename(target);(target/'error.txt').write_text(str(error))
        return result
    def import_file(self,path):
        path=Path(path)
        if path.name=='manifest.json':return [self.import_package(path.parent)]
        if path.suffix.lower()=='.csv':
            rows=list(csv.DictReader(io.StringIO(path.read_text(encoding='utf-8-sig'))))
            for row in rows:row['tags']=row.get('tags','').split()
        else:
            rows=json.loads(path.read_text())
            if isinstance(rows,dict):rows=rows.get('lines')
        if not isinstance(rows,list):raise ValueError('Liste de répliques attendue')
        groups={}
        for row in rows:
            if not isinstance(row,dict):raise ValueError('Réplique invalide')
            row=dict(row);source=row.get('source') or path.stem;groups.setdefault(source,[]).append(row)
        results=[]
        for source,items in groups.items():
            # Convert manual Mac JSON/CSV imports to a private packet. Absolute audio
            # paths are accepted only in this explicitly selected local file import.
            import tempfile
            with tempfile.TemporaryDirectory() as tmp:
                tmp=Path(tmp);prepared=[]
                for i,item in enumerate(items):
                    row=dict(item)
                    if row.get('audio'):
                        origin=Path(row['audio']);origin=origin if origin.is_absolute() else packet_file(path.parent,row['audio'])
                        target=tmp/(str(i)+origin.suffix);shutil.copyfile(origin,target);row['audio']=target.name
                    prepared.append(row)
                title=items[0].get('sourceTitle') or source
                source_id=next((s['id'] for s in self.sources() if s['title']==title),source)
                atomic_json(tmp/'manifest.json',dict(format='mcasting-inbox/1',kind='lines',source=dict(id=source_id,title=title,kind=items[0].get('sourceKind') or 'other'),lines=prepared))
                results.append(self.import_package(tmp))
        return results
    def export(self,path,**query):
        path=Path(path);query.pop('offset',None);query['limit']=None;rows=self.search(**query)['lines']
        if path.suffix.lower()=='.csv':
            out=io.StringIO();writer=csv.writer(out);writer.writerow(['source','key','character','lang','duration','tags','text','audio'])
            for r in rows:writer.writerow([r['sourceTitle'],r['key'],r['character'],r['lang'],r['duration'],' '.join(r['tags']),r['text'],r['audio'] or ''])
            path.write_text(out.getvalue(),encoding='utf-8')
        else:atomic_json(path,rows)
        return len(rows)

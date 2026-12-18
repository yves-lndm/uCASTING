"""MCP stdio server. Tool names/arguments follow upstream Sources/MCP/main.swift."""
import json
import sys
from pathlib import Path
from .core import Store
from . import __version__
from .catalog import LANGUAGES
from .engine import generate,transcribe
from .lines import Lines

SPECS={
 'list_line_sources':({},[]),
 'search_lines':({'text':'Prefix words, accents ignored','source':'Source id or title, comma separated','character':'Original speaker','lang':'ISO language','tags':'Comma-separated tags','min_duration':'Seconds inclusive','max_duration':'Seconds exclusive','limit':'Default 30 max 200'},[]),
 'get_line':({'id':'Line id'},['id']),
 'assign_line':({'project':'Project name or id','character':'Character name or id','id':'Line id','mode':'inspiration|original','text':'Adapted text for inspiration','emotion':'Delivery instruction'},['project','character','id']),
 'unassign_line':({'project':'Project name or id','character':'Character name or id','assigned_id':'Assignment id'},['project','character','assigned_id']),
 'process_inbox':({},[]),
 'set_project_languages':({'project':'Name or id','languages':'One or two comma-separated codes'},['project','languages']),
 'update_voice':({'voice_id':'Cloned voice id','name':'Name','character':'Original speaker','person':'Person whose voice is cloned','dubber':'Dubbing actor in the user language','source_kind':'game|film|series|other','source':'Source title','gender':'man|woman|child|animal|creature','tags':'Comma separated tags'},['voice_id']),
 'list_projects':({},[]),
 'list_languages':({},[]),
 'create_project':({'name':'Project name','languages':'Comma-separated languages','lang':'Main language','folder':'Absolute target directory'},['name']),
 'get_import_guide':({},[]),
 'import_project':({'project_json':'mcasting-project/1 JSON','json':'Alias for project_json','path':'Absolute JSON file','name':'Project name override','dry_run':'true|false','mode':'merge|replace'},[]),
 'export_project':({'project':'Name or id'},['project']),
 'add_characters':({'project':'Name or id','characters_json':'Array of {name,role,lines}'},['project','characters_json']),
 'list_characters':({'project':'Name or id'},['project']),
 'search_voices':({'text':'Free text','gender':'man|woman|child|animal|creature','age':'Age','pitch':'Pitch','tone':'Tone','species':'Species','lang':'Ready sample language','cloned':'true|false','source':'Source title','source_kind':'game|film|series|other','character':'Original character','tags':'Comma-separated','limit':'Default 20'},[]),
 'set_casting':({'project':'Name or id','character':'Name or id','voice_id':'Voice id','style':'Delivery instruction','delivery':'faithful|expressive|chatterbox|omnivoice|fish','emotion':'neutral|happy|sad|angry|tired|whisper|excited'},['project','character','voice_id']),
 'unset_casting':({'project':'Name or id','character':'Name or id'},['project','character']),
 'preview_voice':({'voice_id':'Voice id','text':'Text','lang':'Language code','style':'Additional delivery instruction','backend':'auto|base|expressive|chatterbox|omnivoice|fish','expressive':'true applies emotion with VoxCPM2; false uses Qwen reference timbre','emotion':'neutral|happy|sad|angry|tired|whisper|excited'},['voice_id','text']),
 'generate_sfx':({'prompt':'Sound description','seconds':'Duration, default 5','seed':'Seed, default 0'},['prompt']),
 'transcribe_audio':({'path':'Absolute audio file','lang':'Optional language code; omit for auto detection','start':'Start in seconds, default 0','seconds':'Clip length from 1 to 30, default 20'},['path']),
 'write_casting':({'project':'Name or id'},['project']),
}
GUIDE='''Format mcasting-project/1: {"format":"mcasting-project/1","name":"My project","languages":["fr","en"],"folder":"/absolute/path","characters":[{"id":"hero","name":"Hero","role":"Narrator","lines":{"fr":["Bonjour"],"en":["Hello"]}}]}. Reimports match stable id/key then name, preserving existing casting. import_project accepts project_json or path and dry_run="true". Then search_voices, set_casting, preview_voice, write_casting. Only use reference voices you have rights to use.'''

def call(store,name,a):
    if name not in SPECS:raise ValueError('Unknown tool')
    for key in SPECS[name][1]:
        if key not in a:raise ValueError('Missing argument: '+key)
    if name=='set_project_languages':return store.set_languages(a['project'],[x.strip() for x in a['languages'].split(',')])
    if name=='update_voice':return store.update_voice(a['voice_id'],**{k:(v.split(',') if k=='tags' else v) for k,v in a.items() if k!='voice_id'})
    if name in ('list_line_sources','search_lines','get_line','assign_line','unassign_line','process_inbox'):
        lines=Lines(store)
        if name=='list_line_sources':return [{**s,'top_speakers':lines.characters(s['id'])[:12]} for s in lines.sources()]
        if name=='get_line':return lines.get(a['id'])
        if name=='assign_line':return lines.assign(a['project'],a['character'],a['id'],a.get('mode','inspiration'),a.get('text',''),a.get('emotion',''))
        if name=='unassign_line':lines.unassign(a['project'],a['character'],a['assigned_id']);return 'OK'
        if name=='process_inbox':return lines.process_inbox()
        sources=[]
        for value in a.get('source','').split(','):
            if value.strip():sources.append(next((s['id'] for s in lines.sources() if value.strip().casefold() in (s['id'].casefold(),s['title'].casefold())),value.strip()))
        return lines.search(text=a.get('text',''),sources=sources,character=a.get('character',''),lang=a.get('lang',''),tags=list(filter(None,(t.strip() for t in a.get('tags','').split(',')))),min_duration=a.get('min_duration'),max_duration=a.get('max_duration'),limit=min(200,int(a.get('limit',30))))
    if name=='list_projects':return store.projects()
    if name=='list_languages':return LANGUAGES
    if name=='get_import_guide':return GUIDE
    if name=='create_project':
        langs=a.get('languages',a.get('lang','fr')).split(',')
        r=store.import_project(dict(name=a['name'],languages=[s.strip() for s in langs],folder=a.get('folder'),characters=[]));return store.project(r['project'])
    if name=='import_project':
        raw=Path(a['path']).read_text() if a.get('path') else a.get('project_json',a.get('json',''))
        return store.import_project(json.loads(raw),a.get('name'),str(a.get('dry_run','false')).lower()=='true',a.get('mode','merge'))
    if name=='export_project':return store.export_project(a['project'])
    if name=='list_characters':return store.project(a['project'])['characters']
    if name=='add_characters':
        p=store.project(a['project']);return store.import_project(dict(name=p['name'],languages=p['langs'],characters=json.loads(a['characters_json'])))
    if name in ('set_casting','unset_casting'):
        return store.edit_character(a['project'],a['character'],voiceID=a.get('voice_id') if name=='set_casting' else None,style=a.get('style',''),delivery=a.get('delivery','faithful'),emotion=a.get('emotion','neutral'))
    if name=='search_voices':
        result=[]
        for v in store.voices():
            if any(a.get(k) and a[k].casefold() not in str(v.get(k,'')).casefold() for k in ('gender','age','pitch','tone','species')):continue
            if a.get('text','').casefold() not in json.dumps(v,ensure_ascii=False).casefold():continue
            if any(a.get(k) and a[k].casefold() not in str(v.get(k,'')).casefold() for k in ('source','source_kind','character')):continue
            if any(t.strip() not in v.get('tags',[]) for t in a.get('tags','').split(',') if t.strip()):continue
            if a.get('lang') and a['lang'] not in v['samples']:continue
            if a.get('cloned')=='true' and not v.get('refAudio'):continue
            if v.get('refAudio'):
                v = dict(v, person=v.get('person') or '', dubber=v.get('dubber') or '')
            result.append(v)
        return result[:max(1,min(200,int(a.get('limit',20))))]
    if name=='preview_voice':return {'audio':generate(store,a['voice_id'],a['text'],a.get('lang','fr'),style=a.get('style',''),expressive=str(a.get('expressive','false')).lower()=='true',emotion=a.get('emotion','neutral'),backend=a.get('backend') or (None if 'expressive' in a else 'auto'),preview=True)}
    if name=='generate_sfx':
        from .engine import generate_sfx
        return {'audio':generate_sfx(store,a['prompt'],float(a.get('seconds',5)),int(a.get('seed',0)))}
    if name=='transcribe_audio':return transcribe(store,a['path'],a.get('lang') or None,float(a.get('start',0)),float(a.get('seconds',20)))
    if name=='write_casting':return {'path':store.write_casting(a['project'])}

def handle(store,msg):
    if not isinstance(msg,dict):return {'jsonrpc':'2.0','id':None,'error':{'code':-32600,'message':'Invalid request'}}
    if 'id' not in msg:return None
    response={'jsonrpc':'2.0','id':msg['id']}
    method=msg.get('method'); args=msg.get('params',{})
    if method=='initialize':response['result']={'protocolVersion':'2024-11-05','capabilities':{'tools':{}},'serverInfo':{'name':'ucasting','version':__version__}}
    elif method=='ping':response['result']={}
    elif method=='tools/list':response['result']={'tools':[{'name':name,'description':name.replace('_',' '),'inputSchema':{'type':'object','properties':{k:{'type':'string','description':d} for k,d in props.items()},'required':required}} for name,(props,required) in SPECS.items()]}
    elif method=='tools/call':
        try:response['result']={'content':[{'type':'text','text':json.dumps(call(store,args['name'],args.get('arguments',{})),ensure_ascii=False)}]}
        except Exception as e:response['result']={'content':[{'type':'text','text':str(e)}],'isError':True}
    else:response['error']={'code':-32601,'message':'Method not found'}
    return response

def main():
    store=Store()
    for line in sys.stdin:
        try:out=handle(store,json.loads(line))
        except (ValueError,TypeError):out={'jsonrpc':'2.0','id':None,'error':{'code':-32700,'message':'Parse error'}}
        if out is not None:print(json.dumps(out,ensure_ascii=False),flush=True)
if __name__=='__main__':main()

"""MCP stdio server. Tool names/arguments follow upstream Sources/MCP/main.swift."""
import json
import sys
from pathlib import Path
from .core import Store
from . import __version__
from .catalog import LANGUAGES
from .engine import generate,transcribe

SPECS={
 'list_projects':({},[]),
 'list_languages':({},[]),
 'create_project':({'name':'Project name','languages':'Comma-separated languages','lang':'Main language','folder':'Absolute target directory'},['name']),
 'get_import_guide':({},[]),
 'import_project':({'project_json':'mcasting-project/1 JSON','json':'Alias for project_json','path':'Absolute JSON file','name':'Project name override','dry_run':'true|false','mode':'merge|replace'},[]),
 'export_project':({'project':'Name or id'},['project']),
 'add_characters':({'project':'Name or id','characters_json':'Array of {name,role,lines}'},['project','characters_json']),
 'list_characters':({'project':'Name or id'},['project']),
 'search_voices':({'text':'Free text','gender':'man|woman|child|animal|creature','age':'Age','pitch':'Pitch','tone':'Tone','species':'Species','lang':'Ready sample language','cloned':'true|false','limit':'Default 20'},[]),
 'set_casting':({'project':'Name or id','character':'Name or id','voice_id':'Voice id','style':'Delivery instruction','delivery':'faithful|expressive','emotion':'neutral|happy|sad|angry|tired|whisper|excited'},['project','character','voice_id']),
 'unset_casting':({'project':'Name or id','character':'Name or id'},['project','character']),
 'preview_voice':({'voice_id':'Voice id','text':'Text','lang':'Language code','style':'Additional delivery instruction','expressive':'true applies emotion with VoxCPM2; false uses Qwen reference timbre','emotion':'neutral|happy|sad|angry|tired|whisper|excited'},['voice_id','text']),
 'transcribe_audio':({'path':'Absolute audio file','lang':'Optional language code; omit for auto detection','start':'Start in seconds, default 0','seconds':'Clip length from 1 to 30, default 20'},['path']),
 'write_casting':({'project':'Name or id'},['project']),
}
GUIDE='''Format mcasting-project/1: {"format":"mcasting-project/1","name":"My project","languages":["fr","en"],"folder":"/absolute/path","characters":[{"id":"hero","name":"Hero","role":"Narrator","lines":{"fr":["Bonjour"],"en":["Hello"]}}]}. Reimports match stable id/key then name, preserving existing casting. import_project accepts project_json or path and dry_run="true". Then search_voices, set_casting, preview_voice, write_casting. Only use reference voices you have rights to use.'''

def call(store,name,a):
    if name not in SPECS:raise ValueError('Unknown tool')
    for key in SPECS[name][1]:
        if key not in a:raise ValueError('Missing argument: '+key)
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
            if a.get('lang') and a['lang'] not in v['samples']:continue
            if a.get('cloned')=='true' and not v.get('refAudio'):continue
            result.append(v)
        return result[:max(1,min(200,int(a.get('limit',20))))]
    if name=='preview_voice':return {'audio':generate(store,a['voice_id'],a['text'],a.get('lang','fr'),style=a.get('style',''),expressive=str(a.get('expressive','false')).lower()=='true',emotion=a.get('emotion','neutral'))}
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

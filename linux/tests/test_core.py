import json
import tempfile
import unittest
from pathlib import Path
from ucasting.core import Store, atomic_json
from ucasting.catalog import recipes
from ucasting.mcp import handle

class CastingTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.store=Store(Path(self.tmp.name)/'data')
        self.spec=dict(format='mcasting-project/1',name='Projet de validation',languages=['fr','en'],folder=self.tmp.name,
                       characters=[dict(id='hero',name='Héroïne',role='Narratrice',lines={'fr':['Bonjour'],'en':['Hello']})])
    def test_catalog_matches_upstream_ids_and_counts(self):
        voices=recipes(); self.assertEqual(len(voices),600); self.assertEqual(len({v['id'] for v in voices}),600)
        self.assertEqual([sum(v['gender']==g for v in voices) for g in ['man','woman','child','animal','creature']],[150,150,60,120,120])
        self.assertEqual(voices[0]['id'],'man-young-low-0'); self.assertEqual(voices[0]['name'],'Lucien 1')
        self.assertEqual(voices[0]['recipe'],'A French-speaking person, in their early twenties, deep, low-pitched male voice, dry and deadpan delivery, natural conversational pace, clear diction.')
    def test_casting_reimport_and_export(self):
        report=self.store.import_project(self.spec); pid=report['project']; c=self.store.project(pid)['characters'][0]
        v=recipes()[0]; v['samples']={'fr':'test.wav','en':'english.wav'}; self.store.save('voices',[v])
        self.store.edit_character(pid,c['id'],voiceID=v['id'],style='calme')
        self.spec['characters'][0]['name']='Nouvelle héroïne'; self.store.import_project(self.spec)
        p=self.store.project(pid); self.assertEqual(len(p['characters']),1); self.assertEqual(p['characters'][0]['voiceID'],v['id'])
        path=self.store.write_casting(pid); export=json.loads(Path(path).read_text()); self.assertEqual(export['format'],'mcasting/1')
        e=export['characters'][c['id']]; self.assertEqual(e['style'],'calme'); self.assertEqual(e['engine'],'qwen3-voicedesign')
        self.assertEqual(e['lines_alt']['en'],['Hello']); self.assertTrue(Path(e['sample']).is_absolute()); self.assertIn('timbre_ref_text',e)
        self.assertEqual(e['name'],'Nouvelle héroïne'); self.assertEqual(export['languages'],['fr','en'])
    def test_dry_run_and_invalid_input_do_not_write(self):
        self.store.import_project(self.spec,dry_run=True); self.assertEqual(self.store.projects(),[])
        self.spec['characters'].append({'name':'Broken','lines':42})
        with self.assertRaises(ValueError):self.store.import_project(self.spec)
        self.assertEqual(self.store.projects(),[])
    def test_clone_export(self):
        pid=self.store.import_project(self.spec)['project']; c=self.store.project(pid)['characters'][0]
        v=recipes()[0]; v.update(engine='qwen3-base',refAudio='ref.wav',refText='Exact text',custom=True)
        self.store.save('voices',[v]); self.store.edit_character(pid,c['id'],voiceID=v['id'])
        e=self.store.casting(pid)['characters'][c['id']]; self.assertEqual(e['ref_text'],'Exact text'); self.assertNotIn('timbre_ref_text',e)
    def test_unknown_voice_rejected(self):
        pid=self.store.import_project(self.spec)['project']; c=self.store.project(pid)['characters'][0]
        with self.assertRaises(ValueError):self.store.edit_character(pid,c['id'],voiceID='missing')
    def test_roundtrip_and_remove(self):
        pid=self.store.import_project(self.spec)['project']; c=self.store.project(pid)['characters'][0]
        self.store.edit_character(pid,c['id'],voiceID=recipes()[0]['id'])
        exported=self.store.export_project(pid); self.store.remove_character(pid,c['id']); self.store.import_project(exported)
        self.assertEqual(self.store.project(pid)['characters'][0]['voiceID'],recipes()[0]['id'])
    def test_corruption_not_overwritten(self):
        (self.store.home/'projects.json').write_text('bad')
        with self.assertRaises(json.JSONDecodeError):self.store.import_project(self.spec)
        self.assertEqual((self.store.home/'projects.json').read_text(),'bad')
    def test_mcp(self):
        init=handle(self.store,{'id':1,'method':'initialize'}); self.assertIn('tools',init['result']['capabilities'])
        self.assertIsNone(handle(self.store,{'method':'notifications/initialized'}))
        def call(name,a):return handle(self.store,{'id':2,'method':'tools/call','params':{'name':name,'arguments':a}})['result']
        self.assertNotIn('isError',call('import_project',{'project_json':json.dumps(self.spec)}))
        self.assertTrue(call('set_casting',{'project':'Projet de validation','character':'Héroïne','voice_id':'bad'})['isError'])
        self.assertNotIn('isError',call('set_casting',{'project':'Projet de validation','character':'Héroïne','voice_id':recipes()[0]['id']}))
        out=call('write_casting',{'project':'Projet de validation'}); self.assertTrue(Path(json.loads(out['content'][0]['text'])['path']).exists())
if __name__=='__main__':unittest.main()

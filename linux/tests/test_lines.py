import json
import tempfile
import unittest
import wave
from pathlib import Path
from ucasting.core import Store
from ucasting.lines import Lines
from ucasting.mcp import call
from ucasting.dialogues import convert

class LineLibraryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.store=Store(self.root/'data');self.lines=Lines(self.store)
        self.rows=[dict(key='hello',text='Écoutez, voilà le départ !',character='Hélène',lang='fr',duration=1.5,tags=['greeting','exclamation']),dict(key='train',text='Le train nous attend.',character='Lucien',lang='fr',duration=4,tags=['question']),dict(key='night',text='Good night.',character='Helen',lang='en',duration=8,tags=[])]
        self.lines.replace('test-source','Source de test','game',self.rows)
        self.pid=self.store.import_project(dict(name='Projet test',languages=['fr','en'],characters=[dict(name='Guide',lines={'fr':['Bonjour'],'en':['Hello']})]))['project'];self.cid=self.store.project(self.pid)['characters'][0]['id']
    def tearDown(self):self.tmp.cleanup()
    def test_accent_prefix_character_combined_filters(self):
        self.assertEqual(self.lines.search(text='ecou dep')['total'],1)
        self.assertEqual(self.lines.search(text='helene')['total'],1)
        self.assertEqual(self.lines.search(sources=['test-source'],lang='fr',tags=['greeting','exclamation'],max_duration=2)['total'],1)
        self.assertEqual(self.lines.search(lang='fr',min_duration=2,max_duration=6)['total'],1)
        self.assertEqual(self.lines.search(text='" OR * - (')['total'],0)
        self.assertEqual(self.lines.search(character='Lucien')['lines'][0]['key'],'train')
    def test_replacement_is_atomic_and_ids_are_not_reused(self):
        first=self.lines.search()['lines'][0]['id']
        with self.assertRaises(ValueError):self.lines.replace('test-source','Changed','game',[dict(self.rows[0]),dict(self.rows[0])])
        self.assertEqual(self.lines.search()['total'],3)
        self.lines.replace('test-source','Changed','game',[self.rows[1]])
        self.assertEqual(self.lines.search()['total'],1)
        with self.assertRaises(ValueError):self.lines.get(first)
    def test_snapshot_assignment_survives_source_removal_and_roundtrip(self):
        row=self.lines.search()['lines'][0]
        assigned=self.lines.assign(self.pid,self.cid,row['id'],'inspiration','Une nouvelle aventure commence.','joyeux')
        self.store.edit_character(self.pid,self.cid,voiceID=self.store.voices()[0]['id'])
        self.lines.remove(source='test-source')
        casting=self.store.casting(self.pid)['characters'][self.cid]
        self.assertEqual(casting['assigned_lines'][0]['text'],'Une nouvelle aventure commence.')
        self.assertEqual(casting['assigned_lines'][0]['original'],row['text'])
        exported=self.store.export_project(self.pid);self.store.remove_project(self.pid);new=self.store.import_project(exported)['project']
        character=self.store.project(new)['characters'][0];self.assertEqual(character['assigned'][0],assigned)
        self.lines.unassign(new,character['id'],assigned['id']);self.assertEqual(self.store.project(new)['characters'][0]['assigned'],[])
    def test_inbox_audio_reimport_and_failure_quarantine(self):
        packet=self.lines.inbox/'ready';packet.mkdir();audio=packet/'test.wav'
        with wave.open(str(audio),'w') as f:f.setparams((1,2,24000,0,'NONE',''));f.writeframes(b'\0\0'*2400)
        manifest=dict(format='mcasting-inbox/1',kind='lines',source=dict(id='packet',title='Inbox test',kind='film'),lines=[dict(self.rows[0],audio='test.wav')])
        (packet/'manifest.json').write_text(json.dumps(manifest));self.assertEqual(self.lines.process_inbox()[0]['count'],1);self.assertFalse(packet.exists())
        record=self.lines.search(sources=['packet'])['lines'][0];self.assertTrue(Path(record['audio']).is_file())
        self.lines.assign(self.pid,self.cid,record['id'],'original');self.lines.remove(source='packet');self.assertTrue(Path(record['audio']).is_file())
        bad=self.lines.inbox/'bad';bad.mkdir();manifest['lines'][0]['audio']='../../outside.wav';(bad/'manifest.json').write_text(json.dumps(manifest));self.assertEqual(self.lines.process_inbox(),[]);self.assertTrue(list((self.lines.inbox/'failed').glob('*/error.txt')))
    def test_inbox_replaces_clone_and_preserves_credits(self):
        packet = self.root/'voice'
        packet.mkdir()
        with wave.open(str(packet/'test.wav'), 'wb') as f:
            f.setparams((1,2,24000,0,'NONE',''))
            f.writeframes(b'\0\0'*2400)
        voice = dict(name='Guide', audio='test.wav', text='Bonjour')
        manifest = dict(format='mcasting-inbox/1', kind='voice', origin=dict(app='Studio'),
                        source=dict(title='Test'), voice=voice)
        def send():
            (packet/'manifest.json').write_text(json.dumps(manifest))
            self.lines.import_package(packet)
        send()
        old = self.store.voices()[-1]
        key = old['id']
        self.store.update_voice(key, person='Alice', dubber='Lou', tags=['jeu'], character='Ada')
        self.store.edit_character(self.pid, self.cid, voiceID=key)
        preview = self.store.audio/'preview'/('line-'+'a'*24+'.wav')
        preview.parent.mkdir(exist_ok=True)
        preview.touch()
        preview.with_suffix('.wav.json').write_text(json.dumps(dict(voice_id=key)))
        voice.update(text='Hello', lang='en')
        send()
        new = self.store.voice(key)
        self.assertEqual([v for v in self.store.voices() if v.get('custom')], [new])
        self.assertEqual((new['person'],new['dubber'],new['tags'],new['character']), ('Alice','Lou',['jeu'],'Ada'))
        self.assertEqual(new['samples'], {'en':new['refAudio']})
        self.assertEqual(new['refText'], 'Hello')
        self.assertEqual(self.store.project(self.pid)['characters'][0]['voiceID'], key)
        self.assertFalse((self.store.audio/old['refAudio']).exists())
        self.assertFalse(preview.exists())
        voice.update(tags='invalid')
        with self.assertRaises(ValueError):
            send()
        self.assertEqual(self.store.voice(key), new)
        voice.update(tags=['new'], character='Max')
        manifest['origin']['app'] = 'Other'
        send()
        other = self.store.voices()[-1]
        self.assertNotEqual(other['id'], key)
        other['samples']['fr'] = new['refAudio']
        self.store.save('voices', [new, other])
        manifest['origin']['app'] = 'Studio'
        send()
        self.assertTrue((self.store.audio/new['refAudio']).exists())
        self.assertEqual(self.store.voice(key)['tags'], ['new'])

    def test_export_after_primary_language_merge(self):
        self.store.import_project(dict(name='Projet test', characters=[
            dict(name='Guide', kind='creature', lines=['Salut']), dict(name='Ami', lines=['Oui'])]))
        exported = self.store.export_project(self.pid)
        guide, friend = exported['characters']
        self.assertEqual(guide['lines'], {'fr':['Salut'], 'en':['Hello']})
        self.assertEqual(friend['lines'], ['Oui'])
        self.store.remove_project(self.pid)
        pid = self.store.import_project(exported)['project']
        self.assertEqual(self.store.project(pid)['characters'][0]['kind'], 'creature')
        self.assertEqual(self.store.export_project(pid)['characters'][0]['lines'], guide['lines'])

    def test_symlink_audio_is_rejected(self):
        outside=self.root/'outside.wav';outside.write_bytes(b'private');packet=self.root/'symlink';packet.mkdir();(packet/'audio.wav').symlink_to(outside)
        (packet/'manifest.json').write_text(json.dumps(dict(format='mcasting-inbox/1',kind='lines',source=dict(title='Bad'),lines=[dict(self.rows[0],audio='audio.wav')])))
        with self.assertRaises(ValueError):self.lines.import_package(packet)
        self.assertEqual(self.lines.search()['total'],3)
    def test_exports_all_filtered_results_and_reimports_mac_json_csv(self):
        json_path=self.root/'lines.json';csv_path=self.root/'lines.csv'
        self.assertEqual(self.lines.export(json_path,lang='fr',limit=1),2);self.assertEqual(len(json.loads(json_path.read_text())),2)
        self.lines.export(csv_path);self.lines.remove(source='test-source');self.lines.import_file(csv_path);self.assertEqual(self.lines.search()['total'],3)
        self.lines.import_file(json_path);self.assertEqual(self.lines.search()['total'],2)
    def test_mcp_upstream_line_contract(self):
        row=call(self.store,'search_lines',dict(text='ecoutez',source='Source de test'))['lines'][0]
        self.assertEqual(call(self.store,'get_line',dict(id=str(row['id'])))['key'],'hello')
        a=call(self.store,'assign_line',dict(project=self.pid,character=self.cid,id=str(row['id']),mode='original'))
        self.assertEqual(a['text'],row['text']);call(self.store,'unassign_line',dict(project=self.pid,character=self.cid,assigned_id=a['id']))
        self.assertEqual(call(self.store,'list_line_sources',{})[0]['top_speakers'][0]['count'],1)
    def test_inspiration_requires_nonempty_text(self):
        with self.assertRaises(ValueError):self.lines.assign(self.pid,self.cid,self.lines.search()['lines'][0]['id'])
    def test_language_change_does_not_destroy_other_dialogues(self):
        self.store.set_languages(self.pid,['en','fr']);c=self.store.project(self.pid)['characters'][0];self.assertEqual(c['lines'],['Hello'])
        self.store.edit_character(self.pid,c['id'],lines=['A new line']);self.store.set_languages(self.pid,['fr','en']);self.assertEqual(self.store.project(self.pid)['characters'][0]['lines'],['Bonjour'])
        self.assertEqual(self.store.project(self.pid)['characters'][0]['altLines']['en'],['A new line'])
    def test_csv_quotes_and_multiline_dialogue_import(self):
        result=convert('character;line;lang\nALICE;"Bonjour; comment vas-tu ?";fr\nALICE;"Hello\nthere";en','csv')
        self.assertEqual(result['characters'][0]['lines']['en'],['Hello\nthere']);self.assertEqual(result['languages'],['fr','en'])
        self.assertEqual(convert('BOB : Bonjour : bienvenue !','txt')['characters'][0]['lines']['fr'],['Bonjour : bienvenue !'])
    def test_project_reimport_language_change_preserves_lines(self):
        self.store.import_project(dict(name='Projet test',languages=['en','fr'],characters=[]))
        c=self.store.project(self.pid)['characters'][0];self.assertEqual(c['lines'],['Hello']);self.assertEqual(c['altLines']['fr'],['Bonjour'])
    def test_clone_metadata_and_safe_removal(self):
        v=dict(self.store.voices()[0]);v.update(id='clone-test',custom=True,refAudio='reference.wav');self.store.save('voices',[v])
        self.store.update_voice(v['id'],character='Guide',source='Studio',source_kind='game',tags=['calme'])
        self.assertEqual(call(self.store,'search_voices',dict(source='studio',tags='calme'))[0]['character'],'Guide')
        self.store.edit_character(self.pid,self.cid,voiceID=v['id'])
        with self.assertRaises(ValueError):self.store.remove_voice(v['id'])
        self.store.edit_character(self.pid,self.cid,voiceID=None);self.store.remove_voice(v['id']);self.assertEqual(self.store.voices(),[])
    def test_unrelated_files_are_not_deleted(self):
        external=self.root/'outside.wav';external.write_bytes(b'keep')
        self.lines.replace('external','Ext','other',[dict(self.rows[0],audio=str(external))]);self.lines.remove(source='external');self.assertEqual(external.read_bytes(),b'keep')
if __name__=='__main__':unittest.main()

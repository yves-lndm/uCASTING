import json
import tempfile
import unittest
import wave
from pathlib import Path
from ucasting.core import Store,atomic_json
from ucasting.mcp import call, SPECS
from ucasting.engine import import_clone,replace_clone
class ReplaceReference(unittest.TestCase):
    def test_reference_replacement_preserves_identity_details_casting(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp);store=Store(tmp/'data');source=tmp/'source.wav'
            with wave.open(str(source),'wb') as w:w.setparams((1,2,24000,0,'NONE','not compressed'));w.writeframes(b'\x00\x10'*48000)
            v=import_clone(store,source,'Original name','Original text',seconds=1,person=' Ali ',dubber='Lou');old=store.audio/v['refAudio']
            v.update(sourceTitle='Synthetic test',sourceKind='other',tags=['test'],character='Narrateur');store.save('voices',[v])
            pid=store.import_project(dict(name='Replace test',characters=[dict(name='Hero')]))['project'];c=store.project(pid)['characters'][0]
            store.edit_character(pid,c['id'],voiceID=v['id'])
            cache=store.audio/'line-cache.wav';cache.write_bytes(b'old');atomic_json(cache.with_suffix('.wav.json'),{'voice_id':v['id']})
            new=replace_clone(store,v['id'],source,'New text',lang='en',seconds=1)
            self.assertEqual((new['person'],new['dubber']),('Ali','Lou'))
            self.assertEqual(new['id'],v['id']);self.assertEqual(new['name'],'Original name');self.assertEqual(new['tags'],['test']);self.assertEqual(new['sourceTitle'],'Synthetic test')
            self.assertEqual(new['refText'],'New text');self.assertEqual(set(new['samples']),{'en'});self.assertFalse(old.exists());self.assertFalse(cache.exists())
            self.assertEqual(store.project(pid)['characters'][0]['voiceID'],v['id']);self.assertTrue((store.audio/new['refAudio']).exists())
            before=store.voices()
            with self.assertRaises(Exception):replace_clone(store,v['id'],tmp/'missing.wav','Bad file',seconds=1)
            self.assertEqual(store.voices(),before)

    def test_legacy_voice_names_and_exports(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(tmp)
            v=dict(store.voices()[0],refAudio='existing.wav',engine='qwen3-base',tags=['test'])
            store.save('voices',[v])
            pid=store.import_project(dict(name='Legacy',characters=[dict(name='Guide')]))['project']
            cid=store.project(pid)['characters'][0]['id']
            store.edit_character(pid,cid,voiceID=v['id'])
            before=store.casting(pid),store.export_project(pid)
            self.assertEqual(before[0]['characters'][cid]['acting_model'],'Qwen/Qwen3-TTS-12Hz-0.6B-Base')
            def search(text=''):
                return call(store,'search_voices',dict(cloned='true',text=text))
            self.assertEqual(search()[0]['person'],'')
            self.assertTrue({'person','dubber'} <= SPECS['update_voice'][0].keys())
            call(store,'update_voice',dict(voice_id=v['id'],person=' Éva ',dubber='Sam'))
            self.assertEqual(search('ÉVA')[0]['dubber'],'Sam')
            self.assertEqual(search('sam')[0]['person'],'Éva')
            self.assertEqual(before,(store.casting(pid),store.export_project(pid)))
            call(store,'update_voice',dict(voice_id=v['id'],person=' '))
            self.assertEqual(search()[0]['dubber'],'Sam')
            call(store,'update_voice',dict(voice_id=v['id'],dubber=''))
            self.assertEqual(store.voice(v['id']),v)
if __name__=='__main__':unittest.main()

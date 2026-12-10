import json
import tempfile
import unittest
import wave
from pathlib import Path
from mcasting.core import Store,atomic_json
from mcasting.engine import import_clone,replace_clone
class ReplaceReference(unittest.TestCase):
    def test_reference_replacement_preserves_identity_details_casting(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp);store=Store(tmp/'data');source=tmp/'source.wav'
            with wave.open(str(source),'wb') as w:w.setparams((1,2,24000,0,'NONE','not compressed'));w.writeframes(b'\x00\x10'*48000)
            v=import_clone(store,source,'Original name','Original text',seconds=1);old=store.audio/v['refAudio']
            v.update(sourceTitle='Synthetic test',sourceKind='other',tags=['test'],character='Narrateur');store.save('voices',[v])
            pid=store.import_project(dict(name='Replace test',characters=[dict(name='Hero')]))['project'];c=store.project(pid)['characters'][0]
            store.edit_character(pid,c['id'],voiceID=v['id'])
            cache=store.audio/'line-cache.wav';cache.write_bytes(b'old');atomic_json(cache.with_suffix('.wav.json'),{'voice_id':v['id']})
            new=replace_clone(store,v['id'],source,'New text',lang='en',seconds=1)
            self.assertEqual(new['id'],v['id']);self.assertEqual(new['name'],'Original name');self.assertEqual(new['tags'],['test']);self.assertEqual(new['sourceTitle'],'Synthetic test')
            self.assertEqual(new['refText'],'New text');self.assertEqual(set(new['samples']),{'en'});self.assertFalse(old.exists());self.assertFalse(cache.exists())
            self.assertEqual(store.project(pid)['characters'][0]['voiceID'],v['id']);self.assertTrue((store.audio/new['refAudio']).exists())
            before=store.voices()
            with self.assertRaises(Exception):replace_clone(store,v['id'],tmp/'missing.wav','Bad file',seconds=1)
            self.assertEqual(store.voices(),before)
if __name__=='__main__':unittest.main()

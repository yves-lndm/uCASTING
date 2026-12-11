import io,json,os,tempfile,unittest,wave
from pathlib import Path
from unittest.mock import patch
from ucasting.core import Store
from ucasting import engine
from ucasting.fish import speak

class BackendTests(unittest.TestCase):
    def test_delivery_export_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(tmp);pid=store.import_project(dict(name='Optionnels',characters=[dict(name='Guide')]))['project'];cid=store.project(pid)['characters'][0]['id'];voice=store.voices()[0]
            for delivery in ('chatterbox','omnivoice','fish'):
                store.edit_character(pid,cid,voiceID=voice['id'],delivery=delivery,sfx='sound.wav')
                exported=store.casting(pid)['characters'][cid];self.assertEqual(exported['acting_model'],engine.MODELS[delivery]['repo']);self.assertEqual(exported['sfx'],str(store.audio/'sound.wav'))
                project=store.export_project(pid);store.remove_project(pid);pid=store.import_project(project)['project'];cid=store.project(pid)['characters'][0]['id'];self.assertEqual(store.project(pid)['characters'][0]['delivery'],delivery)
    def test_optional_cache_is_separate_and_reuses_canonical_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(tmp);voice=store.voices()[0];voice['samples']={'fr':'ref.wav'};store.save('voices',[voice]);(store.audio/'ref.wav').write_bytes(b'reference')
            def run(request):Path(request['output']).write_bytes(b'audio');return dict(mode=request['kind'])
            with patch('ucasting.engine.require_model'),patch('ucasting.engine.interpreter',return_value=Path('/usr/bin/python3')),patch('ucasting.engine.python',return_value=Path('/usr/bin/python3')),patch('ucasting.engine._run',side_effect=run) as worker:
                a=engine.generate(store,voice['id'],'Bonjour','fr',backend='omnivoice');self.assertEqual(worker.call_args.args[0]['ref_audio'],str(store.audio/'ref.wav'))
                b=engine.generate(store,voice['id'],'Bonjour','fr',backend='chatterbox');self.assertNotEqual(a,b);self.assertEqual(worker.call_args.args[0]['kind'],'chatterbox')
                self.assertEqual(engine.generate(store,voice['id'],'Bonjour','fr',backend='omnivoice'),a);self.assertEqual(worker.call_count,2)
    def test_fish_never_sends_audio_to_remote_host(self):
        with patch.dict(os.environ,{'UCASTING_FISH_URL':'https://example.com'}):
            with self.assertRaises(ValueError):speak(dict(text='private',output='/tmp/never.wav'))
    def test_new_languages_are_rejected_by_qwen_with_actionable_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError,'Chatterbox ou OmniVoice'):engine.generate(Store(tmp),'unused','Bonjour','ar',backend='base')
if __name__=='__main__':unittest.main()

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from ucasting.core import Store
from ucasting.engine import generate,transcribe
from ucasting.delivery import instruction

class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.store=Store(self.tmp.name)
        interpreter=patch('ucasting.engine.python',return_value=Path(sys.executable));interpreter.start();self.addCleanup(interpreter.stop)
        self.voice=self.store.voices()[0];self.voice['samples']={'fr':'ref.wav'};self.store.save('voices',[self.voice]);(self.store.audio/'ref.wav').write_bytes(b'reference')
    def fake_worker(self,request):
        Path(request['output']).write_bytes(b'generated')
        return dict(model='openbmb/VoxCPM2' if request['kind']=='expressive' else 'Qwen/Base',mode=request['kind'],instruction=request.get('instruction'),device='cuda:0')
    def test_expression_routes_real_reference_and_separates_cache(self):
        with patch('ucasting.engine._run',side_effect=self.fake_worker) as run,patch('ucasting.engine.emotion_python',return_value=Path(sys.executable)):
            happy=generate(self.store,self.voice['id'],'Bonjour','fr',expressive=True,emotion='happy',seed=42)
            request=run.call_args.args[0];self.assertEqual(request['kind'],'expressive');self.assertEqual(request['ref_audio'],str(self.store.audio/'ref.wav'))
            self.assertIn('joyful',request['instruction']);self.assertEqual(request['seed'],42)
            cached=generate(self.store,self.voice['id'],'Bonjour','fr',expressive=True,emotion='happy',seed=42);self.assertEqual(happy,cached);self.assertEqual(run.call_count,1)
            sad=generate(self.store,self.voice['id'],'Bonjour','fr',expressive=True,emotion='sad',seed=42);self.assertNotEqual(happy,sad);self.assertEqual(run.call_count,2)
            self.assertIn('sadly',run.call_args.args[0]['instruction'])
            receipt=json.loads(Path(happy+'.json').read_text());self.assertEqual(receipt['voice_id'],self.voice['id']);self.assertEqual(receipt['model'],'openbmb/VoxCPM2')
    def test_faithful_mode_does_not_inject_emotion_into_text(self):
        with patch('ucasting.engine._run',side_effect=self.fake_worker) as run:
            generate(self.store,self.voice['id'],'Bonjour','fr',style='triste',emotion='sad',expressive=False)
            r=run.call_args.args[0];self.assertEqual(r['kind'],'base');self.assertEqual(r['text'],'Bonjour');self.assertEqual(r['style'],'')
    def test_casting_roundtrip_preserves_delivery_and_emotion(self):
        pid=self.store.import_project(dict(name='Emotional cast',characters=[dict(name='Hero')]))['project'];c=self.store.project(pid)['characters'][0]
        self.store.edit_character(pid,c['id'],voiceID=self.voice['id'],delivery='expressive',emotion='happy',style='lively')
        entry=self.store.casting(pid)['characters'][c['id']];self.assertEqual(entry['acting_model'],'openbmb/VoxCPM2');self.assertIn('joyful',entry['style'])
        exported=self.store.export_project(pid);self.assertEqual(exported['characters'][0]['casting']['emotion'],'happy')
        self.store.remove_character(pid,c['id']);self.store.import_project(exported);self.assertEqual(self.store.project(pid)['characters'][0]['delivery'],'expressive')
    def test_invalid_emotion_and_empty_audio_are_rejected(self):
        with self.assertRaises(ValueError):instruction('unknown')
        with self.assertRaises(ValueError):transcribe(self.store,'missing.wav')
        with self.assertRaises(ValueError):transcribe(self.store,'missing.wav',seconds=40)
        pid=self.store.import_project(dict(name='Invalid',characters=[dict(name='Hero')]))['project'];c=self.store.project(pid)['characters'][0]
        with self.assertRaises(ValueError):self.store.edit_character(pid,c['id'],emotion='unknown')
if __name__=='__main__':unittest.main()

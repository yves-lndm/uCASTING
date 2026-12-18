import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from ucasting.core import Store
from ucasting.engine import generate,transcribe
from ucasting.delivery import instruction, controls, tagged
from ucasting import engine

class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.store=Store(self.tmp.name)
        interpreter=patch('ucasting.engine.python',return_value=Path(sys.executable));interpreter.start();self.addCleanup(interpreter.stop)
        self.voice=self.store.voices()[0];self.voice['samples']={'fr':'ref.wav'};self.store.save('voices',[self.voice]);(self.store.audio/'ref.wav').write_bytes(b'reference')
    def fake_worker(self,request):
        Path(request['output']).write_bytes(b'generated')
        return dict(model='openbmb/VoxCPM2' if request['kind']=='expressive' else 'Qwen/Base',mode=request['kind'],instruction=request.get('instruction'),device='cuda:0')
    def test_credits_preserve_existing_audio(self):
        self.voice.update(refAudio='ref.wav',refText='Bonjour')
        self.store.save('voices',[self.voice])
        with patch('ucasting.engine._run',side_effect=self.fake_worker) as run:
            path=generate(self.store,self.voice['id'],'Bonjour')
            self.store.update_voice(self.voice['id'],person='Alix',dubber='Lou')
            self.assertEqual(generate(self.store,self.voice['id'],'Bonjour'),path)
            self.assertEqual(run.call_count,1)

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
    def test_delivery_cues_and_manual_tags(self):
        self.assertEqual(tagged('Oui ! Qui ? Euh…', 'soft, slow, shy, ignored'),
                         '[soft, slow, shy, excited, emphatic] Oui ! [curious, rising intonation] Qui ? [hesitant, trailing off] Euh…')
        self.assertEqual(tagged('[laugh] Salut !', ''), '[laugh] Salut !')
        direction = controls('expressive', 'Oui ! Qui ? Euh...', 'soft', 'happy')['instruction']
        for hint in ('joyful', 'soft', 'exclamations', 'questions', 'ellipses'):
            self.assertIn(hint, direction)
        self.assertEqual(controls('chatterbox', 'Oui.', '', 'neutral')['exaggeration'], 0.5)

    def test_preview_routing(self):
        installed = {'base', 'omnivoice', 'chatterbox'}
        with patch.dict('os.environ', UCASTING_FISH_URL='http://127.0.0.1:8093'), \
             patch('ucasting.fish.available', return_value=True) as fish, \
             patch.object(engine, 'interpreter', return_value=Path(sys.executable)), \
             patch.object(engine, 'model_status', side_effect=lambda key: {'installed': key in installed}):
            self.assertEqual(engine.preview_backend('fr'), 'fish')
            self.assertEqual(engine.preview_backend('sv'), 'chatterbox')
            fish.return_value = False
            self.assertEqual(engine.preview_backend('fr'), 'chatterbox')
            installed.remove('chatterbox')
            self.assertEqual(engine.preview_backend('fr'), 'base')
            self.assertEqual(engine.preview_backend('sv'), 'omnivoice')

    def test_preview_cache_is_separate_and_protects_saved_samples(self):
        args = (self.store, self.voice['id'], 'Bonjour !')
        with patch.object(engine, '_run', side_effect=self.fake_worker) as run, \
             patch.object(engine, 'preview_backend', return_value='chatterbox'), \
             patch.object(engine, 'require_model'), \
             patch.object(engine, 'interpreter', return_value=Path(sys.executable)):
            first = Path(generate(*args, backend='auto', preview=True))
            self.assertEqual(run.call_args.args[0]['exaggeration'], 0.7)
            second = Path(generate(*args, backend='auto', preview=True, style='joyeux'))
            self.assertEqual(run.call_args.args[0]['exaggeration'], 0.85)
            self.assertNotEqual(first, second)
            self.assertEqual(str(first), generate(*args, backend='chatterbox', preview=True))
            self.assertEqual(run.call_count, 2)
            take = Path(generate(*args, backend='chatterbox'))
            self.assertEqual(take.name, first.name)
            self.assertNotEqual(first.parent, take.parent)
        foreign = first.parent / 'other.wav'
        foreign.touch()
        link = first.parent / ('line-' + '0'*24 + '.wav')
        link.symlink_to(take)
        self.voice['samples']['en'] = str(second.relative_to(self.store.audio))
        self.store.save('voices', [self.voice])
        engine.clear_previews(self.store)
        self.assertFalse(first.exists())
        self.assertFalse(Path(str(first)+'.json').exists())
        for path in (take, second, foreign, link, self.store.audio/'ref.wav'):
            self.assertTrue(path.is_file())
        self.assertFalse(engine.preview_files(self.store))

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

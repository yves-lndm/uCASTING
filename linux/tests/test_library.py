import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from ucasting.core import Store
from ucasting import engine

class LibraryTests(unittest.TestCase):
    def test_batch_pauses_between_samples_and_resumes_without_repeating(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(tmp);voice=store.voices()[0];store.save('voices',[voice]);stop=threading.Event();calls=[]
            def generate(store,key,text,lang):
                calls.append(lang);path=store.audio/(lang+'.wav');path.write_bytes(b'complete audio');return str(path)
            with patch('ucasting.engine.generate',side_effect=generate):
                first=engine.generate_catalog(store,['fr','en'],stop,lambda *_:stop.set());self.assertEqual(first,dict(completed=1,total=2,paused=True));self.assertEqual(calls,['fr'])
                stop.clear();second=engine.generate_catalog(store,['fr','en'],stop);self.assertEqual(second,dict(completed=1,total=1,paused=False));self.assertEqual(calls,['fr','en'])
                self.assertEqual(engine.generate_catalog(store,['fr','en'])['total'],0)
    def test_shared_model(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ', UCASTING_MODEL_DIR=tmp, UCASTING_RUNTIME=tmp):
            model=engine.MODELS['base']
            path=Path(tmp)/model['repo'].split('/')[-1]
            path.mkdir()
            with patch.dict(model,local_files={'weights':[3,hashlib.sha256(b'abc').hexdigest()]}):
                self.assertIsNone(engine.shared_model('base'))
                (path/'weights').write_bytes(b'abc')
                store=Store(Path(tmp)/'data')
                with patch('subprocess.run') as run:
                    engine.download_model(store,'base')
                    run.assert_not_called()
                self.assertEqual(engine.model_status('base')['location'],str(path))
                with self.assertRaises(ValueError):engine.remove_model(store,'base')
                (path/'weights').write_bytes(b'xyz')
                with self.assertRaises(ValueError):engine.shared_model('base',verify=True)

    @patch.dict('os.environ', UCASTING_MODEL_DIR='')
    def test_model_removal_stays_in_private_cache_and_detects_missing_shards(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp);store=Store(tmp/'data');hub=tmp/'huggingface/hub';hub.mkdir(parents=True);model=engine.MODELS['base'];cache=hub/('models--'+model['repo'].replace('/','--'));snapshot=cache/'snapshots'/model['revision'];snapshot.mkdir(parents=True)
            (snapshot/'first.safetensors').write_bytes(b'weights');(snapshot/'model.safetensors.index.json').write_text(json.dumps(dict(weight_map=dict(a='first.safetensors',b='missing.safetensors'))))
            with patch('ucasting.engine.runtime_env',return_value=dict(HF_HUB_CACHE=str(hub),UCASTING_RUNTIME=str(tmp))):
                self.assertFalse(engine.model_status('base')['installed']);(snapshot/'missing.safetensors').write_bytes(b'weights');self.assertTrue(engine.model_status('base')['installed'])
                with self.assertRaises(ValueError):engine.remove_model(store,'base')
                (cache/'.ucasting-owned').touch()
                engine.remove_model(store,'base');self.assertFalse(cache.exists())
                outside=tmp/'outside';outside.mkdir();(outside/'keep').write_bytes(b'other data');cache.symlink_to(outside,target_is_directory=True)
                with self.assertRaises(ValueError):engine.remove_model(store,'base')
                self.assertEqual((outside/'keep').read_bytes(),b'other data')
if __name__=='__main__':unittest.main()

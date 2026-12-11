import array
import functools
import http.server
import math
import tempfile
import threading
import unittest
import wave
from pathlib import Path
from ucasting.core import Store
from ucasting import media

class MediaTests(unittest.TestCase):
    def test_real_local_http_download_and_excerpt(self):
        import shutil
        if not shutil.which('yt-dlp'):self.skipTest('Ubuntu yt-dlp is not installed')
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp);source=tmp/'source.wav'
            with wave.open(str(source),'w') as f:f.setparams((1,2,24000,0,'NONE',''));f.writeframes(array.array('h',(int(8000*math.sin(2*math.pi*220*i/24000)) for i in range(72000))).tobytes())
            class Handler(http.server.SimpleHTTPRequestHandler):
                def log_message(self,*_):pass
            server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(tmp)));thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                store=Store(tmp/'data');downloaded=media.download(store,f'http://127.0.0.1:{server.server_port}/source.wav');excerpt=media.clip(store,downloaded,1,1)
                self.assertEqual(source.read_bytes(),Path(downloaded).read_bytes())
                with wave.open(excerpt) as f:self.assertEqual(f.getnframes(),24000);self.assertEqual(f.getframerate(),24000)
            finally:server.shutdown();server.server_close();thread.join()
    def test_reject_unsafe_url(self):
        with tempfile.TemporaryDirectory() as tmp:
            for url in ['file:///etc/passwd','https://user:secret@example.com/audio.wav','--exec ls']:
                with self.assertRaises(ValueError):media.download(Store(tmp),url)
if __name__=='__main__':unittest.main()

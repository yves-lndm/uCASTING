"""Private media preparation using Ubuntu's FFmpeg and yt-dlp executables."""
import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

def download(store,url):
    parsed=urlsplit(url.strip())
    if parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username or parsed.password:raise ValueError('Lien HTTP(S) valide requis, sans identifiant dans l’adresse')
    if not shutil.which('yt-dlp'):raise ValueError('Le programme Ubuntu yt-dlp est nécessaire pour importer un lien web.')
    target=store.home/'imports';target.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.download-',dir=target) as tmp:
        subprocess.run(['yt-dlp','--ignore-config','--no-plugin-dirs','--no-playlist','--max-filesize','500M','--no-progress','--quiet','--no-warnings','-f','bestaudio/best','--restrict-filenames','-o',str(Path(tmp)/'source.%(ext)s'),'--',url.strip()],check=True,capture_output=True,timeout=600)
        files=[p for p in Path(tmp).iterdir() if p.is_file() and p.suffix not in ('.part','.ytdl','.json')]
        if len(files)!=1:raise ValueError('Aucun audio importable reçu depuis ce lien')
        path=files[0];digest=hashlib.sha256(path.read_bytes()).hexdigest()[:24];dest=target/(digest+path.suffix);path.replace(dest);return str(dest)
def clip(store,path,start,seconds):
    path=Path(path).expanduser().resolve()
    if not path.is_file() or start<0 or not 1<=seconds<=30:raise ValueError('Fichier et intervalle de 1 à 30 secondes requis')
    key=hashlib.sha256(str((path,path.stat().st_mtime_ns,path.stat().st_size,start,seconds)).encode()).hexdigest()[:24];dest=store.audio/('clip-'+key+'.wav')
    with store.lock('compute'):
        if not dest.exists():
            temp=dest.with_suffix('.tmp.wav')
            try:
                subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-ss',str(start),'-i',str(path),'-t',str(seconds),'-ar','24000','-ac','1','-acodec','pcm_s16le',str(temp)],check=True,capture_output=True,timeout=120);temp.replace(dest)
            finally:temp.unlink(missing_ok=True)
    return str(dest)

#!/usr/bin/env python3
"""Explicit, checksum-pinned Chatterbox auxiliary tokenizer download."""
import hashlib
import io
import os
import tempfile
import urllib.request
import zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def prepare():
    runtime=Path(os.environ.get('UCASTING_RUNTIME',ROOT/'.runtime'));target=runtime/'homes/chatterbox/.pkuseg/spacy_ontonotes';target.mkdir(parents=True,exist_ok=True)
    if all((target/name).is_file() for name in ('features.msgpack','weights.npz')):return
    url='https://github.com/explosion/spacy-pkuseg/releases/download/v0.0.26/spacy_ontonotes.zip'
    with urllib.request.urlopen(url,timeout=120) as response:data=response.read()
    if hashlib.sha256(data).hexdigest()!='b216e7f92de7ae285aeab8feba2faa8ea8216e5995ff6fb3d391cc8356db1bfe':raise ValueError('Tokenizer checksum mismatch')
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for name in ('features.msgpack','weights.npz'):
            with tempfile.NamedTemporaryFile(dir=target,delete=False) as f:f.write(archive.read(name));temp=Path(f.name)
            temp.replace(target/name)
if __name__=='__main__':prepare()

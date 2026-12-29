"""Offline update test: temporary signing key, two releases, rollback and hostile inputs."""
import importlib.util
import io
import json
import subprocess
import tarfile
import tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def module(name):
    s=importlib.util.spec_from_file_location(name,ROOT/'linux/scripts'/f'{name}.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
build=module('build'); update=module('update')
def run():
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp); private=tmp/'test-private.pem'; key=tmp/'test-public.pem'; root=tmp/'installed'
        subprocess.run(['openssl','genpkey','-algorithm','ED25519','-out',str(private)],check=True,capture_output=True)
        subprocess.run(['openssl','pkey','-in',str(private),'-pubout','-out',str(key)],check=True,capture_output=True)
        report=dict(sfx_audio=True,optional_speech=True,line_library=True,transcription=True,emotion_audio=True,unit_tests=True,ui=True,design_audio=True,clone_audio=True,cuda=dict(kernel_ok=True),test_only=True)
        def bundle(version):
            archive,m=build.build(tmp/version,version); m['validation']=report
            path=archive.parent/'manifest.json'; path.write_text(json.dumps(m)); sig=path.with_suffix('.sig')
            subprocess.run(['openssl','pkeyutl','-sign','-inkey',str(private),'-rawin','-in',str(path),'-out',str(sig)],check=True,capture_output=True)
            return path,sig,archive,key
        one=bundle('2.10.0-linux.1'); two=bundle('2.10.1-linux.1')
        assert update.install(root,*one); first=(root/'current').resolve()
        assert update.install(root,*two); second=(root/'current').resolve()
        assert first!=second and (root/'previous').resolve()==first
        assert not update.install(root,*two)
        update.rollback(root); assert (root/'current').resolve()==first
        # Altering either the signed metadata or the payload must keep current intact.
        one[0].write_text('{}')
        try:update.install(root,*one);raise AssertionError('Bad signature accepted')
        except subprocess.CalledProcessError:pass
        bad=bundle('2.10.1-linux.2'); bad[2].write_bytes(b'tampered')
        try:update.install(root,*bad);raise AssertionError('Bad checksum accepted')
        except ValueError:pass
        unsafe=bundle('2.10.1-linux.3')
        with tarfile.open(unsafe[2],'w:gz') as tar:
            member=tarfile.TarInfo('../escape');member.size=4;tar.addfile(member,io.BytesIO(b'evil'))
        import hashlib
        m=json.loads(unsafe[0].read_text());m['sha256']=hashlib.sha256(unsafe[2].read_bytes()).hexdigest();unsafe[0].write_text(json.dumps(m))
        subprocess.run(['openssl','pkeyutl','-sign','-inkey',str(private),'-rawin','-in',str(unsafe[0]),'-out',str(unsafe[1])],check=True,capture_output=True)
        try:update.install(root,*unsafe);raise AssertionError('Unsafe tar accepted')
        except ValueError:pass
        assert (root/'current').resolve()==first
        # Deterministic output.
        a,_=build.build(tmp/'repeat-a'); b,_=build.build(tmp/'repeat-b');assert a.read_bytes()==b.read_bytes()
        return dict(two_versions=True,atomic_activation=True,previous_kept=True,rollback=True,signature_rejection=True,checksum_rejection=True,path_traversal_rejection=True,reproducible_archive=True,public_release_created=False)
if __name__=='__main__':print(json.dumps(run(),indent=2))

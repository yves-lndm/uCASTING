"""Prove that a real Git merge conflict stops the upstream rebuild script."""
import json
import shutil
import sys
import subprocess
import tempfile
from pathlib import Path
SCRIPT=Path(__file__).resolve().parents[1]/'scripts/rebase-upstream.sh'
def run():
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp);repo=tmp/'repo';repo.mkdir()
        def git(*args):return subprocess.check_output(['git',*args],cwd=repo,stderr=subprocess.STDOUT,text=True)
        git('init','-b','main');git('config','user.name','Local pipeline test');git('config','user.email','test@localhost')
        file=repo/'contract';file.write_text('base\n');git('add','.');git('commit','-m','base')
        git('switch','-c','next');file.write_text('upstream change\n');git('commit','-am','upstream');git('tag','v99.0.0')
        git('switch','main');file.write_text('linux change\n');git('commit','-am','linux')
        git('remote','add','upstream',str(repo))
        result=subprocess.run([str(SCRIPT),'v99.0.0'],cwd=repo,capture_output=True,text=True)
        assert result.returncode!=0 and git('diff','--name-only','--diff-filter=U').strip()=='contract'
        # Exercise the unconditional release check with an already integrated tag.
        root=SCRIPT.parents[2]
        check=tmp/'checkout'
        for name in ('linux/upstream.json','linux/upstream-contracts.json','linux/tests/test_upstream_contract.py'):
            (check/name).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(root/name,check/name)
        for name in json.loads((root/'linux/upstream-contracts.json').read_text()):
            (check/name).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(root/name,check/name)
        command=[sys.executable,'-m','unittest','linux.tests.test_upstream_contract','-v']
        subprocess.run(command,cwd=check,check=True,capture_output=True)
        with (check/'Sources/Core/Models.swift').open('a') as source:
            source.write('\n// unreviewed change\n')
        failure=subprocess.run(command,cwd=check,capture_output=True,text=True)
        assert failure.returncode and 'Models.swift changed upstream' in failure.stderr
        return dict(unreviewed_contract_blocked=True,real_merge_conflict_blocked=True,exit_code=result.returncode,remote_publication=False)
if __name__=='__main__':print(json.dumps(run(),indent=2))

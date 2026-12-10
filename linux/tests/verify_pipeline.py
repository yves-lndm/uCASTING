"""Prove that a real Git merge conflict stops the upstream rebuild script."""
import json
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
        return dict(real_merge_conflict_blocked=True,exit_code=result.returncode,remote_publication=False)
if __name__=='__main__':print(json.dumps(run(),indent=2))

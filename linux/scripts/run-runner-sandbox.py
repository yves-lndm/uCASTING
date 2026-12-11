#!/usr/bin/env python3
"""Repository-specific GitHub runner with no access to the user's other projects."""
import argparse
import os
import shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def command(extra):
    runtime=ROOT/'.runtime';runner=runtime/'github-runner';engine=runtime/'ci-engine';sysroot=runtime/'sysroot'
    cmd=['/usr/bin/bwrap','--die-with-parent','--new-session','--unshare-pid','--unshare-ipc','--unshare-uts',
         '--clearenv','--ro-bind','/usr','/usr','--symlink','usr/bin','/bin','--symlink','usr/lib','/lib','--symlink','usr/lib64','/lib64',
         '--ro-bind','/sys','/sys','--proc','/proc','--dev','/dev','--tmpfs','/tmp','--tmpfs','/home','--dir','/tmp/runner-home','--dir','/dev/shm','--tmpfs','/dev/shm']
    for p in ['/etc/ssl','/etc/alternatives','/etc/ld.so.cache','/etc/nsswitch.conf','/etc/passwd','/etc/group','/etc/hosts','/etc/resolv.conf','/etc/os-release']:
        if Path(p).exists():cmd+=['--ro-bind',p,p]
    for p in Path('/dev').glob('nvidia*'):
        if not p.is_dir():cmd+=['--dev-bind',str(p),str(p)]
    (engine/'huggingface/hub').mkdir(parents=True,exist_ok=True)
    (engine/'compute.lock').touch(exist_ok=True)
    (runtime/'compute.lock').touch(exist_ok=True)
    cmd+=['--bind',str(runner),str(runner),'--bind',str(engine),str(engine),
          '--bind',str(runtime/'huggingface/hub'),str(engine/'huggingface/hub'),
          '--bind',str(runtime/'compute.lock'),str(engine/'compute.lock'),
          '--ro-bind',str(sysroot),str(sysroot)]
    uv=Path(shutil.which('uv') or Path.home()/'.local/bin/uv').resolve()
    cmd+=['--dir','/ci-tools','--ro-bind',str(uv),'/ci-tools/uv']
    managed=Path.home()/'.local/share/uv/python'
    if managed.exists():cmd+=['--ro-bind',str(managed),str(managed)]
    env={'HOME':'/tmp/runner-home','USER':'yves','LOGNAME':'yves','LANG':'C.UTF-8',
         'PATH':str(sysroot/'usr/bin')+':/ci-tools:/usr/bin:/bin',
         'UCASTING_RUNTIME':str(engine),'UV_CACHE_DIR':str(engine/'uv-cache'),'UV_PYTHON_INSTALL_DIR':str(engine/'python'),
         'DOTNET_CLI_TELEMETRY_OPTOUT':'1','TOKENIZERS_PARALLELISM':'false','OMP_NUM_THREADS':'4',
         'GIT_TERMINAL_PROMPT':'0','LIBGL_ALWAYS_SOFTWARE':'1','__EGL_VENDOR_LIBRARY_FILENAMES':'/usr/share/glvnd/egl_vendor.d/50_mesa.json'}
    for k,v in env.items():cmd+=['--setenv',k,v]
    return cmd+['--chdir',str(runner),'--']+(extra or [str(runner/'run.sh')])
if __name__=='__main__':
    import sys
    cmd=command(sys.argv[1:]);os.execv(cmd[0],cmd)

"""Launch only in a designated, isolated BF profile."""
import os
from mayhem.mm4 import run as mm4


def child(folder,worker,script,**options):
    cmd = mm4.command(False,False,"../bf/"+script)
    cmd[2] = cmd[2].replace('RL0_RUN=$(mktemp -d "$ROOT/build/rl0/run.XXXXXXXX")','RL0_RUN="$BF_PROFILE"')
    assert 'RL0_RUN="$BF_PROFILE"' in cmd[2]
    cmd[2] = cmd[2].replace('/usr/sbin/mkfile -n','test -f "$RL0_RUN/User/Load/WiiSD.raw" || /usr/sbin/mkfile -n')
    env = dict(os.environ,BF_PROFILE=str(folder),MM3_OUT=str(folder),MM3_ID=str(worker),
               MM3_TILE=str(mm4.build/"host.dylib"),MM3_ROUNDS="1",MM3_SCHEDULE="gated",**options)
    return dict(args=cmd,env=env,cwd=mm4.ROOT)

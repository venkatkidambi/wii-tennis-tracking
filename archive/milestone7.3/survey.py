"""Image-only point boundaries and visual review sheets for the manual seeds."""
from common import *
from collections import deque
import sys

HI=bytes(i>=200 for i in range(256))
LO=bytes(i<=80 for i in range(256))
def overlay(d):
    return (int.from_bytes(d[::3].translate(HI)) & int.from_bytes(d[1::3].translate(LO))
            & int.from_bytes(d[2::3].translate(LO))).bit_count()>=75

def survey(run):
    code=run.name.split('-')[1].split('.')[0]
    if b'SESSION_PASS' not in (run/'dolphin.log').read_bytes():
        raise ValueError('Incomplete session')
    prefix=run/'review'
    prefix.mkdir(exist_ok=True)
    rows=[]
    for (j,i),d in decode(run):
        if i==0:
            cue=None
            recent=deque(maxlen=7)
        recent.append(bytes(d))
        if i in (4,5,6,7,14,40,60):
            png(prefix/f"{j+1}-{i}.png",640,456,d)
        if cue is None and i>=50 and (i%7==1 or i==499) and overlay(d):
            cue=next(i-6+k for k,q in enumerate(recent) if overlay(q))
            png(prefix/f"{j+1}-end.png",640,456,recent[cue-i-1])
        if i==499:
            if cue is None: png(prefix/f"{j+1}-end.png",640,456,d)
            rows.append(dict(point=code+str(j+1),run=run.name,window=j,start=5,cue=cue,
                             stop=499 if cue is None else min(499,cue+5),seed_x=344,seed_y=370))
    save(run/'survey.csv',rows)
    print(code,[r['cue'] for r in rows],flush=True)

if __name__=='__main__':
    for arg in sys.argv[1:]:
        survey(WORK/arg)

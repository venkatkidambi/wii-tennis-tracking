"""Causal replay. No draw logs, XYZ or camera inputs."""
from common import *
import tempfile
import sys,zlib

EXE=ROOT/"build/m72/tracker"

def panel_indices(n,cue):
    # Deterministic audit sample, chosen without any tracker outputs.
    last=int(cue) if cue!='' else n-1
    return {8,38,last//2,2*last//3,last-3,last,n-1}

def replay(boot,clips,repeats):
    out=OUT/boot
    out.mkdir(parents=True,exist_ok=True)
    samples=WORK/"audit"/boot
    samples.mkdir(parents=True,exist_ok=True)
    runs={c["run"] for c in clips}
    assert len(runs)==1
    run=WORK/runs.pop()
    by_window={int(c["window"]):c for c in clips}
    rows=[]; resources=[]
    for (j,i),buf in decode(run):
        c=by_window.get(j)
        if not c or not int(c['start'])<=i<=int(c['stop']): continue
        k=i-int(c['start'])
        if k==0:
            point=c['point']
            sha=hashlib.sha256()
            stamps=[]
            tmp=tempfile.TemporaryFile()
            idx=panel_indices(int(c['stop'])-i+1,int(c['cue'])-i if c['cue'] else '')
            cmd=[EXE,'combined',c['seed_x'],c['seed_y'],str(repeats)]
            p=sp.Popen(cmd,stdin=sp.PIPE,stdout=tmp,stderr=sp.PIPE)
        sha.update(buf)
        stamps.append((5+j*500+i,f"{zlib.crc32(buf):08x}"))
        p.stdin.write(buf)
        if k in idx:
            (samples/f"{point}-{k}.rgb").write_bytes(buf)
        if i==int(c["stop"]):
            p.stdin.close()
            msg=p.stderr.read().decode()
            if p.wait(): raise RuntimeError((point,msg))
            n,rss,buffer,work=map(int,msg.split(','))
            assert n==len(stamps)
            resources.append(dict(boot=boot,point=point,method="combined",frames=n,repeats=repeats,
                                  rss_bytes=rss,buffer_bytes=buffer,work_bytes=work,rgb_sha256=sha.hexdigest()))
            tmp.seek(0)
            prev=None
            for t,(r,(ordinal,crc)) in enumerate(zip(csv.DictReader(tmp.read().decode().splitlines()),stamps,strict=True)):
                assert int(r["index"])==t and (not t or r["before"]==prev)
                assert bool(r['u'])==bool(r['v'])==(r['source']!='abstain')
                rows.append(dict(boot=boot,point=point,ordinal=ordinal,crc32=crc,**r))
                prev=r["after"]
            tmp.close()
    assert len(resources)==len(clips)
    save(out/'tracks.csv',rows)
    save(out/'resources.csv',resources)
    save(out/'inputs.csv',clips)
    (out/'tracks.sha256').write_text(''.join(f"{digest(out/f)}  {f}\n" for f in ('tracks.csv','resources.csv','inputs.csv')))
    print(boot,len(rows),'images, predictions sealed',flush=True)

if __name__=="__main__":
    verify(ROOT,HERE/'tracker.sha256')
    verify(ROOT,ROOT/'milestone7.2/frozen.sha256')
    selected=read(HERE/'manifest.csv')
    for boot in sys.argv[1:] or sorted({r['point'][0] for r in selected}):
        replay(boot,[r for r in selected if r['point'][0]==boot],11)

"""Serial benchmark after capture. Save performance only after verifying parity."""
from common import *
import sys,runpy
local=runpy.run_path(str(HERE/'replay.py'))['replay']
sys.path.insert(0,str(ROOT/'milestone7.2'))
from score import latency

verify(ROOT,HERE/'tracker.sha256')
verify(ROOT,ROOT/'milestone7.2/frozen.sha256')
local.__globals__['OUT']=WORK/'serial'
manifest=read(HERE/'manifest.csv')
timings=[];stats=[];points=[]
for b in sorted({c['point'][0] for c in manifest}):
    verify(OUT/b,OUT/b/'tracks.sha256')
    local(b,[c for c in manifest if c['point'][0]==b],11)
    path=WORK/'serial'/b
    resources=read(path/'resources.csv')
    assert [r['rgb_sha256'] for r in resources]==[r['rgb_sha256'] for r in read(OUT/b/'resources.csv')]
    stats.extend(resources)
    for a,r in zip(read(OUT/b/'tracks.csv'),read(path/'tracks.csv'),strict=True):
        assert all(a[k]==r[k] for k in r.keys()-{'us','resident_bytes'})
        if r['index']!='0': timings.append(r)
    for res in resources:
        rows=[r for r in timings if r['point']==res['point']]
        points.extend(dict(point=res['point'],**t) for t in latency('combined',rows,[res]))
save(OUT/'serial-points.csv',points)
save(OUT/'serial-resources.csv',stats)
save(OUT/'serial.csv',list(latency('combined',timings,stats)))
save(OUT/'serial-updates.csv',[{k:r[k] for k in ('boot','point','index','before','action','us','resident_bytes')} for r in timings])
print(len(timings),'nonseed updates matched')

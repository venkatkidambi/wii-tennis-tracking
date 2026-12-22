"""Post-hoc only. Project the seeds for audit and review actual failure frames."""
import math,sys,zlib
from common import *
sys.path[:0]=[str(ROOT/'milestone7.1'),str(ROOT/'milestone3')]
from render import Panel,CYAN,MUTED,GOLD,WHITE,RED
from project import project

v=read(OUT/'frames.csv')
idx={(q['point'],int(q['frame_id'])):q for q in v}
runs={c['point']:WORK/c['run'] for c in read(HERE/'manifest.csv')}
seeds=[]
for boot in sorted({p[0] for p in runs}):
    cameras={c['vi']:c for c in read(runs[boot+'1']/'camera.csv')}
    for r in [t for t in v if t['boot']==boot and t['phase']=='seed']:
        c=cameras[r['xyz_vi']]
        a=[tuple(float(c[f'{s}{i}']) for i in range(n)) for s,n in [('v',12),('p',16)]]
        vp=tuple(float(c[k]) for k in 'left top width height near far'.split())
        u,w,_=project((*a,vp),tuple(float(r[k]) for k in 'xyz'))
        ok=c['same']=='1'
        seeds.append(dict(point=r['point'],manual_u=r['u'],manual_v=r['v'],ref_u=u if ok else '',ref_v=w if ok else '',
                     dx=float(r['u'])-u if ok else '',dy=float(r['v'])-w if ok else ''))
save(OUT/'seed-audit.csv',seeds)

def source(r):
    offset=int(r['ordinal'])/60-.004
    rgb=sp.check_output(['ffmpeg','-v','error','-nostdin','-ss',str(offset),'-threads','1',
        '-i',str(runs[r['point']]/'rgb.mkv'),'-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','pipe:1'])
    assert len(rgb)==N and f'{zlib.crc32(rgb):08x}'==r['crc32']
    return b''.join(b'\0'+rgb[j:j+1920] for j in range(0,N,1920))

cases=[('F1','Bottom edge',[3657,3658,3659,3660,3661,3666]),
       ('N2','Near wall',[4762,4763,4764,4766,4771,4776]),
       ('M3','Split view',[5820,5828,5844,5859,6110,6111]),
       ('G4','Prediction',[7123,7124,7125,7126,7127,7128]),
       ('K4','Far player',[7244,7245,7246,7247,7248,7249])]
p=Panel(1160,1122)
p.label(30,18,'Held-out review    /    Two terminal losses and three error cases',28,WHITE,bold=1)
p.label(30,60,'Unmarked 36 px crops at 4x    /    Source frame IDs    /    Euclidean error vs. synchronized projection',17,MUTED)
for j,(point,note,window) in enumerate(cases):
    y=104+j*202
    p.label(28,y+44,point,28,CYAN,bold=1)
    p.label(28,y+87,note,16,MUTED)
    for k,fid in enumerate(window):
        r=idx[point,fid]
        x=157+k*166
        p.image(source(r),x,y,(float(r['ref_u']),float(r['ref_v'])),36,4)
        color={'wrong':RED,'pass':CYAN,'abstain':GOLD}[r['verdict']]
        p.label(x,y+149,str(fid),16,WHITE)
        err=r['error_px']
        p.label(x+144,y+149,f'{float(err):.2f} px' if err else 'Abstain',16,color,9)
        if err:p.label(x+144,y+171,r['source'],14,MUTED,9)
p.still(OUT/'failures.png')

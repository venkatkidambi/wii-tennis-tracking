"""Blind to predictions. Assemble raw, unmarked crops for a separate human read."""
import sys,zlib,math
from common import *
sys.path.insert(0,str(ROOT/'milestone7.1'))
from render import Panel,WHITE,MUTED,CYAN,GOLD
from replay import panel_indices

def raw(buf):
    return b''.join(b'\0'+buf[j:j+1920] for j in range(0,N,1920))

labels={}
for file in sorted(OUT.glob('?/labels.csv')):
    for g in read(file):
        labels[g['point'],int(g['index'])]=g
check=[]
for mark in read(HERE/'split-manual.csv'):
    q=next(r for r in labels.values() if r['point']==mark['point'] and r['offset']==mark['offset'])
    du=float(q['ref_u'])-float(mark['u'])
    dv=float(q['ref_v'])-float(mark['v'])
    check.append(dict(**mark,ref_u=q['ref_u'],ref_v=q['ref_v'],dx=du,dy=dv,error=math.hypot(du,dv)))
save(OUT/'split-check.csv',check)
print('Split manual check',len(check),sum(x['error'] for x in check)/len(check),max(x['error'] for x in check))

clips=read(HERE/'manifest.csv')
targets=[]
for j in range(0,len(clips),12):
    subset=clips[j:j+12]
    p=Panel(814,88+len(subset)*105)
    p.label(21,12,'Visibility review   /   Source crops at 2x',23,WHITE,bold=1)
    p.label(21,45,'Point and source frame ID    |    Gold = result graphic    |    No tracker overlays',15,MUTED)
    for i,c in enumerate(subset):
        point=c['point']
        n=int(c['stop'])-int(c['start'])+1
        idx=sorted(panel_indices(n,int(c['cue'])-int(c['start']) if c['cue'] else ''))
        assert 6<=len(idx)<=7
        y=78+105*i
        p.label(20,y+24,point,22,CYAN,bold=1)
        for k,t in enumerate(idx):
            q=labels[point,t]
            x=85+103*k
            if q['phase']=='target':
                buf=(WORK/'audit'/point[0]/f'{point}-{t}.rgb').read_bytes()
                p.image(raw(buf),x,y,(float(q['ref_u']),float(q['ref_v'])),38,2)
            else:
                p.label(x,y+20,'No UV',15,MUTED)
            p.label(x+38,y+80,q['frame_id'],16,GOLD if q['stage']=='result' else WHITE,8)
            targets.append(dict(point=point,index=t,frame_id=q['frame_id'],stage=q['stage']))
    p.still(OUT/f"review-{j//12+1}.png")
save(OUT/'review.csv',targets)

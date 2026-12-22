"""Post-hoc source crops for the report. Never imported from tracker or replay."""
import csv
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"milestone7.1"))
from render import Panel,field,WHITE,MUTED,CYAN,GOLD,PINK

CASES=[
    ('B3','Second toss',[5581,5582,5583,5584,5586]),
    ('B4','Second toss',[6681,6682,6683,6684,6694]),
    ('C4','Late serve',[6674,6677,6679,6681,6682]),
    ('D1','Return',[3467,3468,3469,3470,3471]),
    ('D4','Hand nearby',[6680,6681,6682,6688,6697]),
    ('D4','End of clip',[6870,6871,6873,6874,6878]),
]
with (HERE/'results/frames.csv').open() as f:
    rows={(r['point'],int(r['frame_id'])):r for r in csv.DictReader(f) if r['method']=='combined'}
p=Panel(1180,1452)
p.label(32,20,'Combined tracker    /    Five original losses and the remaining gap',28,WHITE,bold=1)
p.label(32,64,'Reference-centered RGB crops    /    40 px at 4x    /    IDs and accepted errors in source pixels',18,MUTED)
for j,(point,caption,ids) in enumerate(CASES):
    y=112+j*221
    p.label(34,y+52,point,32,WHITE,bold=1)
    p.label(34,y+99,caption,17,MUTED)
    for i,fid in enumerate(ids):
        r=rows[point,fid]
        x=182+i*199
        p.image(field(r),x,y,(float(r['ref_u']),float(r['ref_v'])),40,4)
        name,col={'abstain':('Abstain',GOLD),'measured':('DIC',WHITE),
                  'verified':('Verified motion',PINK),'reinit':('RGB restart',CYAN)}[r['source']]
        p.label(x,y+167,str(fid),17,WHITE)
        if r['error_px']:
            p.label(x+160,y+167,f"{float(r['error_px']):.2f} px",17,MUTED,9)
        p.label(x,y+189,name,16,col,bold=1)
p.still(HERE/'results/evidence.png')

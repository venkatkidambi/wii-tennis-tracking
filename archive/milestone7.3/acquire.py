"""Fresh controller schedules. Reuse M7's read-only camera and ball logging."""
import os,sys,runpy
from concurrent.futures import ThreadPoolExecutor
sys.dont_write_bytecode=True
root=os.environ["ROOT"]
code=os.environ["PLAN"]
os.environ["PLAN"]="0"
runpy.run_path(root+"/milestone7/acquire.py")
import capture as c
schedule=c.step.__globals__
with open(root+"/milestone7.3/plans.csv") as f:
    p=next(r for r in c.csv.DictReader(f) if r["boot"]==code)
serves=tuple(map(int,p["swings"].split()))
schedule.update(plan=code,serves=serves,onset=int(p["onset"]),period=int(p["period"]),spacing=1280,length=500)
c.swing=serves[0]
c.end=1280*(len(serves)-1)+500
# Keep the original callback, per-frame RGB CRC and logical filenames. Serialize
# the ordered pixels through a bounded pipe instead of writing redundant PNGs.
stream=open(c.run+"/stream","wb",buffering=1024*1024)
c.writers.shutdown()
c.writers=ThreadPoolExecutor(1)
def write_rgb(name,w,h,rgb,buf):
    return stream.write(rgb)
c.png=write_rgb
finish=c.finish
def close():
    stream.close()
    finish()
c.finish=close
if p["guest"] in ("B","C"):
    c.menu[2:3]=[(1035,-.32,.22),(1120,0 if p["guest"]=="B" else .31,.12)]
if p["team"] in ("partner","opposing"):
    original_step=c.step
    def with_partner(now):
        original_step(now)
        if 1750<=c.frame<2050:
            c.controller.set_wiimote_pointer(0,*((.20,-.23) if p["team"]=="opposing" else (-.21,.38)))
            c.controller.set_wiimote_buttons(0,{"A":1840<=c.frame<1846})
    c.step=with_partner

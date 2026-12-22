"""External Felk script. Controller schedule independent of the reference stream."""
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path[:0] = [os.environ["ROOT"],os.environ["ROOT"]+"/milestone3"]
import capture as c

plan = int(os.environ["PLAN"])
serves, onset, period = [
    ((32,30,32,30),112,26),
    ((30,32,31,33),118,30),
    ((31,31,30,32),108,24),
    ((24,28,34,36),115,27),
][plan]
spacing, length = 1100, 485
c.swing = serves[0]
c.end = (len(serves)-1)*spacing+length
original = c.step
camera=[]


def step(now):
    t = c.frame-3300
    n, off = divmod(max(0,t),spacing)
    c.start = -5 if off<length else c.end
    original(now)
    if t<0 or c.done:
        return
    if off==0:
        print("serve",n+1,t)
    if c.mode=="record" and off<length:
        def read(a,n):
            return tuple(c.memory.read_f32(a+i*4) for i in range(n))
        v=read(0x91BE4598,12)
        p=read(0x91BE45C8,16)
        vp=read(0x91BE4674,6)
        same=v==read(0x803EFBD4,12) and p==read(0x803F01D4,16)
        camera.append((c.samples[t][0],*v,*p,*vp,int(same)))
    if off<6 and n:
        c.controller.set_wiimote_buttons(0, {"A":True,"B":False})
    if n and 0<=off-serves[n]<13:
        v=32*math.sin((off-serves[n])*1.2)
        c.controller.set_wiimote_acceleration(0,v,v,v+8)
    if onset<=off<length:
        delta=(off-onset)%period
        if delta<12:
            v=32*math.sin(delta*1.2)
            c.controller.set_wiimote_acceleration(0,v,v,v+8)


def finish():
    cols=["vi"]+[f"v{i}" for i in range(12)]+[f"p{i}" for i in range(16)]
    c.save("camera.csv"," ".join(cols+["left","top","width","height","near","far","same"]),camera)
    c.save("samples.csv","offset vi cpu_ticks start_ns x y z",((k,*v) for k,v in c.samples.items()))
    c.save("draws.csv","frame_id xfb_ticks source delivery received_ns width height crc32 same_rgb png bytes work_ns",c.draws)
    c.save("serves.csv","point start swing length",[(i+1,i*spacing,s,length) for i,s in enumerate(serves)])
    c.stop(f"SESSION_PASS {plan} {c.mode} {len(c.draws)} deliveries")


c.step=step
c.finish=finish

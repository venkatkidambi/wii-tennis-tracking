"""Offline diagnostic panels. Native-size field plus nearest-neighbor source crops."""
import math
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import zlib

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/"milestone4")]
from audit import M7, read
from video import ASS

BG=(12,19,31)
PANEL=(25,36,54)
WHITE=(244,248,255)
MUTED=(169,188,209)
CYAN=(78,236,239)
PINK=(255,102,175)
GOLD=(255,192,95)
RED=(255,131,115)
TITLE={"B3":"Missed toss  /  seven hidden frames","B4":"Missed toss  /  five hidden frames",
       "C4":"Late serve  /  direction reversal","D1":"Return  /  direction reversal",
       "D4":"Wrong identity  /  racket hand"}
# Six manually chosen source frames per row. All decisions remain frozen.
STORY={
    "B3":[(5573,"Descending"),(5574,"Held"),(5579,"Still held"),(5581,"New toss"),(5582,"Search off"),(5600,"Clear")],
    "B4":[(6675,"Descending"),(6676,"Held"),(6681,"New toss"),(6683,"Last attempt"),(6684,"Search off"),(6702,"Clear")],
    "C4":[(6673,"Descending"),(6674,"Racket"),(6677,"Behind head"),(6679,"Emerging"),(6682,"Search off"),(6685,"Clear")],
    "D1":[(3467,"Racket"),(3468,"Ball departs"),(3469,"Clear"),(3471,"On line"),(3476,"Search off"),(3480,"In flight")],
    "D4":[(6680,"Last correct"),(6681,"Switch"),(6684,"Racket"),(6697,"Separated"),(6726,"Search off"),(6744,"In flight")]}


def raw(point,name):
    data=(M7/"clips"/point/name).read_bytes()
    rgb=zlib.decompress(data[41:-16])
    if len(rgb)!=1921*456 or any(rgb[::1921]):
        raise ValueError("Unexpected source PNG")
    return rgb


def field(row):
    return raw(row["point"],row["png"])


def pos(row,prefix):
    return tuple(float(row[prefix+d]) for d in ("u","v"))


def center(r):
    if r["ref_u"]:
        return pos(r,"ref_")
    k=r["point"]
    return pos(rows[k][int(episodes[k]["first_failure"])-1],"ref_")


def stamp(n):
    return f"0:{n//600:02}:{n//10%60:02}.{n%10}0"


class Panel:
    def __init__(self,w,h,field_no=0):
        self.w,self.h=w,h
        self.data=bytearray(bytes(BG)*(w*h))
        self.cues=[]
        self.n=field_no

    def rect(self,x,y,w,h,col):
        line=bytes(col)*w
        for j in range(y,y+h):
            a=(j*self.w+x)*3
            self.data[a:a+3*w]=line

    def label(self,x,y,msg,size=18,color=WHITE,align=7,bold=0):
        self.cues.append(f"Dialogue: 0,{stamp(self.n)},{stamp(self.n+1)},Label,,0,0,0,,"
            f"{{\\an{align}\\pos({x},{y})\\fs{size}\\b{bold}\\c&H{bytes(color[::-1]).hex()}&}}{msg}\n")

    def image(self,src,x,y,center=None,side=32,scale=7):
        if center is None:
            x0=y0=0
            w,h,scale=640,456,1
        else:
            x0=max(0,min(640-side,round(center[0])-side//2))
            y0=max(0,min(456-side,round(center[1])-side//2))
            w=h=side
        for j in range(h):
            i=1921*(j+y0)+1+x0*3
            line=src[i:i+w*3]
            if scale!=1:
                line=b"".join(line[k:k+3]*scale for k in range(0,len(line),3))
            for t in range(scale):
                a=3*((y+j*scale+t)*self.w+x)
                self.data[a:a+len(line)]=line

    def draw(self,xy,rad,color,shape):
        x,y=xy
        for j in range(max(round(y)-rad-3,0),min(round(y)+rad+4,456)):
            for i in range(max(round(x)-rad-3,0),min(round(x)+rad+4,640)):
                dx,dy=abs(x-i),abs(y-j)
                if shape=="ring":
                    d=abs(math.hypot(dx,dy)-rad)
                elif shape=="plus":
                    d=max(min(dx,dy),max(dx,dy)-rad)
                else:
                    d=abs(max(dx,dy)-rad)
                    if max(dx,dy)<=2:
                        d=min(dx,dy)
                if d>=2:
                    continue
                a=3*((j+94)*self.w+i+32)
                for t in range(3):
                    w=min(1,2-d)
                    self.data[a+t]=round(self.data[a+t]*(1-w)+w*(BG[t]+max(0,min(1,1.45-d))*(color[t]-BG[t])))

    def still(self,path):
        with tempfile.TemporaryDirectory() as tmp:
            subs(self,path=Path(tmp)/"a.ass")
            sp.run(inputs(self)+["-vf","ass=a.ass","-frames:v","1","-threads","1",str(path)],
                   cwd=tmp,input=self.data,check=True)


def inputs(p):
    return ["ffmpeg","-v","error","-nostdin","-y","-f","rawvideo","-pixel_format","rgb24",
            "-video_size",f"{p.w}x{p.h}","-framerate","10","-i","pipe:0"]


def subs(p,path,cues=None):
    path.write_text(ASS.replace("928",str(p.w)).replace("528",str(p.h))+"".join(cues or p.cues))


def movie_frame(r,n,seed):
    k=r["point"]
    src=field(r)
    p=Panel(1216,668,n)
    verdict=r["verdict"]
    held=r["phase"]=="held"
    lost=r["status"]=="lost"
    measured=r["source"]=="measured"
    flag=("SEARCH OFF" if lost else "BALL HELD" if held else "WRONG MATCH" if verdict=="outlier"
          else "DIC ACCEPT" if measured else "VERIFIED" if r["source"]=="verified" else "REJECTED")
    tint=RED if verdict=="outlier" else CYAN if measured else GOLD
    p.rect(32,24,4,46,tint)
    p.label(50,20,k,31,tint,bold=1)
    p.label(112,25,TITLE[k],23,WHITE)
    p.label(50,55,"WII TENNIS    /    DIC FAILURE REVIEW",14,MUTED)
    p.label(766,29,flag,20,tint,bold=1)
    p.label(1184,24,"FRAME "+r["frame_id"],26,align=9)
    p.label(1184,55,"10 FPS   /   640 x 456",14,MUTED,9)
    p.image(src,32,94)
    if r["radius"]:
        p.draw((int(r["cx"]),int(r["cy"])),int(r["radius"]),GOLD,"box")
    if not held:
        p.draw(center(r),11,PINK,"ring")
    if measured:
        p.draw(pos(r,"fit_"),5,CYAN,"plus")
    p.label(704,95,"LAST SEEN AREA" if held else "BALL REGION",16,PINK,bold=1)
    p.image(src,704,123,center(r))
    if lost:
        marker,source,loc="FIXED SEED",seed,(344,370)
    elif r["fit_u"]:
        marker,source,loc=("DIC ACCEPTED" if measured else "REJECTED FIT"),src,pos(r,"fit_")
    else:
        marker,source,loc="SEARCH CENTER",src,pos(r,"pred_")
    p.label(960,95,marker,16,CYAN if measured else MUTED,bold=1)
    p.image(source,960,123,loc)
    p.label(704,359,"Unmarked crops    /    32 x 32 px at 7x",15,MUTED)
    p.rect(704,394,480,156,PANEL)
    def val(key,digits=2):
        return f"{float(r[key]):.{digits}f}" if r[key] else "--"
    for j,(key,v) in enumerate([("ZNCC",val("zncc",3)),("PEAK LEAD",val("margin",3)),
            ("FIT SCALE",val("fit_scale",3)),("CONFIDENCE",val("confidence",3) if not lost else "--"),
            ("PRED ERR px",val("pred_error")),("DIC ERR px",val("error_px") if measured else "--")]):
        a=721+j%3*159
        b=409+j//3*72
        p.label(a,b,key,15,MUTED)
        p.label(a,b+21,v,24,tint if j==5 else WHITE)
    p.label(32,570,"O  Emulator UV",17,PINK)
    p.label(225,570,"+  Accepted DIC",17,CYAN)
    p.label(444,570,"[]  Search bounds",17,GOLD)
    p.label(704,570,"DIC    "+r["status"].upper().replace("_"," "),17,tint)
    p.label(1184,570,("+/- "+r["radius"]+" px") if r["radius"] else "NO SEARCH",17,GOLD,9)
    p.rect(32,604,1152,1,(60,78,98))
    p.label(32,620,explain(k,int(r["frame_id"])),19)
    return p

def explain(k,f):
    e=episodes[k]
    start=int(e["first_failure"])
    lost=int(e["first_lost"])
    if f<start:
        return {"B3":"The unstruck toss descends. DIC is still measuring the ball.",
                "B4":"The unstruck toss descends. DIC is still measuring the ball.",
                "C4":"The toss is descending before a late serve.",
                "D1":"The ball approaches the near player before the return.",
                "D4":"The small ball approaches the far racket. Watch the orange hand."}[k]
    if f>=lost:
        return "Eight consecutive misses ended local search. No position is output, even when the ball is visible."
    if k in ("B3","B4"):
        if f<int(e["first_target_in_gap"]):
            return "No rendered ball. The search continues downward from the last accepted velocity."
        return "The new toss is above the search box. The previous downward velocity is still in use."
    if k=="C4":
        return "The serve reverses the vertical motion. The ball passes behind the head after the first miss."
    if k=="D1":
        return "The return travels up and right. The search continues down the court in image coordinates."
    if f==6681:
        return "The prediction is within 0.52 px. DIC accepts the racket hand instead, 7.99 px from the ball."
    if f<6718:
        return "The wrong object has entered DIC's motion and scale history. A strong fit can still have the wrong identity."
    return "The hand match breaks down. The ball is already outside the expanded search area."


def movie(k):
    e=episodes[k]
    start=int(e["first_failure"])-16
    stop=int(e["first_lost"])+28
    seed=raw(k,sorted((M7/"clips"/k).glob("*.png"))[0].name)
    # FFmpeg needs the complete ASS file before decoding the clip.
    with tempfile.TemporaryDirectory() as tmp:
        cues=[]
        tiny=Panel(1216,668)
        for n,i in enumerate(range(start,stop+1)):
            r=rows[k][i]
            # Labels and image content are generated together, so retain a temporary RGB stream.
            p=movie_frame(r,n,seed)
            cues.extend(p.cues)
            with (Path(tmp)/"frames.rgb").open("ab") as buf:
                buf.write(p.data)
        subs(tiny,Path(tmp)/"a.ass",cues)
        with (Path(tmp)/"frames.rgb").open("rb") as buf:
            sp.run(inputs(tiny)+["-vf","ass=a.ass","-an","-c:v","libx264","-preset","fast",
                    "-threads","4","-crf","14","-pix_fmt","yuv420p","-movflags","+faststart",
                    str(HERE/f"{k}.mp4")],stdin=buf,cwd=tmp,check=True)
    print(k,start,stop,stop-start+1,flush=True)


def stories():
    p=Panel(1296,1240)
    p.label(34,20,"Five losses    /    What the source frames show",32,bold=1)
    p.label(34,63,"44 x 44 px at 4x    /    Ball region or last visible area during a hold    /    Source frame IDs",18,MUTED)
    for j,(k,steps) in enumerate(STORY.items()):
        y=106+222*j
        p.label(34,y+58,k,32,CYAN,bold=1)
        p.label(34,y+102,{"B3":"Hold","B4":"Hold","C4":"Serve","D1":"Return","D4":"Switch"}[k],16,MUTED)
        for col,(fid,tag) in enumerate(steps):
            x=132+191*col
            r=rows[k][fid]
            p.image(field(r),x,y,center(r),44,4)
            p.label(x,y+185,str(fid),16,GOLD if col==1 else WHITE,bold=1)
            p.label(x+176,y+185,tag,15,GOLD if col==1 else MUTED,9)
    p.still(HERE/"first-failures.png")


def wrong_pairs():
    bad=[r for r in rows["D4"].values() if r["verdict"]=="outlier"]
    p=Panel(1280,1480)
    p.label(30,22,"D4    /    All 33 accepted errors",32,bold=1)
    p.label(30,66,"Left   Ball",18,PINK)
    p.label(235,66,"Right   DIC center",18,CYAN)
    p.label(1250,66,"24 x 24 px at 4x    /    Unmarked RGB",17,MUTED,9)
    for i,r in enumerate(bad):
        src=field(r)
        x=30+(i%5)*247
        y=112+(i//5)*192
        p.rect(x,y,230,175,PANEL)
        p.label(x+12,y+9,"F "+r["frame_id"],17,bold=1)
        p.label(x+218,y+9,f"{float(r['error_px']):.2f} px",17,RED,9)
        for offset,color,xy in [(12,PINK,center(r)),(122,CYAN,pos(r,"fit_"))]:
            p.rect(x+offset,y+37,96,3,color)
            p.image(src,x+offset,y+40,xy,24,4)
        p.label(x+12,y+146,"ZNCC "+format(float(r["zncc"]),".3f"),15,MUTED)
        p.label(x+218,y+146,"s "+format(float(r["fit_scale"]),".3f"),15,MUTED,9)
    p.still(HERE/"D4-pairs.png")


def switch():
    p=Panel(1232,930)
    p.label(32,18,"D4    /    The first wrong match",32,bold=1)
    p.label(32,62,"40 px crops at 8x",18,MUTED)
    p.label(316,62,"Ball    top and right ticks",18,PINK)
    p.label(709,62,"DIC    bottom and left ticks",18,CYAN)
    p.label(32,291,"RGB",19,WHITE,bold=1)
    p.label(32,653,"DIC",19,WHITE,bold=1)
    p.label(32,682,"channel",17,MUTED)
    for i,(fid,mid,title) in enumerate([(6680,(404,102),"Last correct"),(6681,(404,102),"Hand selected"),
                                         (6697,(386,92),"Separated")]):
        r=rows["D4"][fid]
        src=field(r)
        x=137+i*369
        p.label(x,101,str(fid),21,WHITE,bold=1)
        p.label(x+320,101,title,20,WHITE if not i else RED,9)
        # Apply the frozen channel to the same RGB pixels. No annotations enter it.
        pixels=b"".join(src[j+1:j+1921] for j in range(0,len(src),1921))
        gray=sp.run([HERE.parent/"build/m71/observe","channel"],input=pixels,stdout=sp.PIPE,check=True).stdout
        buf=bytearray(len(src))
        for y in range(456):
            for c in range(3):
                buf[y*1921+1+c:(y+1)*1921:3]=gray[y*640:(y+1)*640]
        for y,img in [(146,src),(508,buf)]:
            p.image(img,x,y,mid,40,8)
            for prefix,col in [("ref_",PINK),("fit_",CYAN)]:
                u,v=pos(r,prefix)
                a,b=round(8*(u-mid[0]+20)),round(8*(v-mid[1]+20))
                p.rect(x+a,y+(-11 if col==PINK else 322),8,9,col)
                p.rect(x+(322 if col==PINK else -11),y+b,9,8,col)
        p.label(x,855,f"ZNCC   {float(r['zncc']):.3f}",18,WHITE)
        p.label(x+320,855,f"Error   {float(r['error_px']):.2f} px",18,WHITE if not i else RED,9)
        p.label(x,887,f"Scale  {float(r['fit_scale']):.3f}",18,MUTED)
        p.label(x+320,887,f"Lead   {float(r['margin']):.3f}",18,MUTED,9)
    p.still(HERE/"D4-switch.png")


def post(k):
    fids=list(range(int(episodes[k]["first_lost"]),max(rows[k])+1,10))
    if fids[-1]!=max(rows[k]):
        fids.append(max(rows[k]))
    p=Panel(1120,128+170*((len(fids)+6)//7))
    p.label(28,20,k+"   /   After search stopped",30,bold=1)
    p.label(28,61,"Every tenth image and the last    /    Reference-centered 32 px crops at 4x    /    No tracker output",17,MUTED)
    for i,fid in enumerate(fids):
        r=rows[k][fid]
        x,y=27+155*(i%7),110+170*(i//7)
        p.image(field(r),x,y,center(r),32,4)
        p.label(x+64,y+136,str(fid),17,WHITE,8)
    p.still(HERE/f"{k}-after.png")


if __name__=="__main__":
    episodes={r["point"]:r for r in read(HERE/"episodes.csv")}
    rows={k:{} for k in episodes}
    for r in read(HERE/"trace.csv"):
        rows[r["point"]][int(r["frame_id"])]=r
    stories()
    wrong_pairs()
    switch()
    for k in rows:
        post(k)
    for k in rows:
        movie(k)

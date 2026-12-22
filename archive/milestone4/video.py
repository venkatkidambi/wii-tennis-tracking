"""Post-evaluation overlays. Reads completed outputs only, never calls DIC."""
import csv
import math
import subprocess
import tempfile
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
W,H = 928,528
CYAN, PINK = (62,240,248), (255,87,171)
NAVY, PANEL, MUTED = (13,20,32), (21,32,48), (158,177,198)
ASS = """[Script Info]
ScriptType: v4.00+
PlayResX: 928
PlayResY: 528
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Label,Menlo,18,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def timestamp(n):
    seconds, cs = divmod(n*5,100)
    return f"0:{seconds//60:02}:{seconds%60:02}.{cs:02}"


def captions(out, n, row):
    def text(x,y,label,size=16,color=(246,248,255),align=7):
        color = bytes(color[::-1]).hex()
        out.write(f"Dialogue: 0,{timestamp(n)},{timestamp(n+1)},Label,,0,0,0,,"
                  f"{{\\an{align}\\pos({x},{y})\\fs{size}\\c&H{color}&}}{label}\n")

    def value(k, digits=2):
        return f"{float(row[k]):.{digits}f}" if row[k] else "--"

    status = dict(ok="TRACKING",seed="MANUAL SEED",recovered="REACQUIRED",lost="LOST",
                  low_corr="LOW CORRELATION",residual="HIGH RESIDUAL",ambiguous="AMBIGUOUS",
                  edge="AT EDGE",no_peak="NO PEAK",flat="LOW TEXTURE")[row["status"]]
    text(664,18,"CENTER DETAIL",17)
    text(904,18,"8x",17,MUTED,9)
    if not (row["ref_u"] or row["u"]):
        text(784,164,"NO POSITION",17,MUTED,8)
    for x,y,title,label in [(664,313,"ERROR (PX)",value("error_px")),(802,313,"SCALE",value("scale",3)),
                            (664,385,"ZNCC",value("zncc",3)),(802,385,"RMS RESID.",value("rmse",3))]:
        text(x,y,title,14,MUTED)
        text(x,y+19,label,25)
    text(664,474,"CONFIDENCE",15,MUTED)
    text(904,470,value("confidence"),20,CYAN,9)
    title = "Scale-adaptive DIC" if row["method"]=="scale" else "Translation DIC"
    text(16,466,title,21)
    text(622,468,status,17,CYAN if row["u"] else (255,188,101),9)
    text(16,499,f"RALLY {row['rally'].upper()}   /   FRAME {row['frame_id']}",15,MUTED)
    text(355,499,"DIC",15,CYAN)
    text(430,499,"Emulator UV" if row["ref_u"] else "No UV",15,PINK if row["ref_u"] else MUTED)
    text(622,499,"20 FPS",15,MUTED,9)


def paint(canvas,x,y,ring,radius):
    # Pixel coordinates are centered at integers. Redraw at 8x to show subpixel separation.
    for j in range(round(y)-radius-2,round(y)+radius+3):
        for i in range(round(x)-radius-2,round(x)+radius+3):
            dx,dy = abs(i-x),abs(j-y)
            d = abs(math.hypot(dx,dy)-radius) if ring else max(min(dx,dy),max(dx,dy)-radius+1)
            if d>2.25 or not (0<=i<W and 0<=j<H):
                continue
            k=(j*W+i)*3
            c=PINK if ring else CYAN
            inner = min(1,max(0,1.45-d))
            alpha = min(1,2.25-d)
            for q in range(3):
                canvas[k+q]=round((1-alpha)*canvas[k+q]+alpha*(NAVY[q]+inner*(c[q]-NAVY[q])))


def pixels(row):
    k=row["rally"]
    directory=HERE.parent/("milestone2/sequence" if k=="d" else f"milestone3/rally-{k}")
    # All saved M2/M3 PNGs contain a single IDAT with unfiltered RGB scanlines.
    data=(directory/"frames"/row["png"]).read_bytes()
    raw=zlib.decompress(data[41:-16])
    if len(raw)!=1921*456 or any(raw[::1921]):
        raise ValueError("Unexpected capture format")
    src=memoryview(raw)
    frame=bytearray(bytes(NAVY)*(W*H))
    def rect(x,y,w,h,color):
        line=bytes(color)*w
        for j in range(y,y+h):
            start=3*(j*W+x)
            frame[start:start+3*w]=line
    rect(640,0,288,H,PANEL)
    for j in range(456):
        frame[3*j*W:3*j*W+1920]=src[1921*j+1:1921*(j+1)]
    rect(664,505,240,5,(52,72,95))
    rect(664,505,round(240*float(row["confidence"] or 0)),5,CYAN)
    marks=[]
    for prefix,ring in (("ref_",True),("",False)):
        if row[prefix+"u"]:
            marks.append((float(row[prefix+"u"]),float(row[prefix+"v"]),ring))
    if marks:
        x0=min(610,max(0,round(marks[0][0])-15))
        y0=min(426,max(0,round(marks[0][1])-15))
        for j in range(30):
            start=(j+y0)*1921+x0*3+1
            line=b"".join(raw[i:i+3]*8 for i in range(start,start+90,3))
            for sub in range(8):
                i=((52+j*8+sub)*W+664)*3
                frame[i:i+720]=line
        for u,v,ring in marks:
            paint(frame,u,v,ring,11 if ring else 5)
            if x0<=u<x0+30 and y0<=v<y0+30:
                paint(frame,664+8*(u-x0)+3.5,52+8*(v-y0)+3.5,ring,8 if ring else 12)
    paint(frame,341,506,False,5)
    if row["ref_u"]:
        paint(frame,412,506,True,6)
    return frame


def render(method,rows):
    out=HERE/f"{method}.mp4"
    with tempfile.TemporaryDirectory() as tmp:
        with open(Path(tmp)/"labels.ass","w") as f:
            f.write(ASS)
            for n,row in enumerate(rows):
                captions(f,n,row)
        cmd=["ffmpeg","-v","error","-y","-f","rawvideo","-pixel_format","rgb24",
             "-video_size",f"{W}x{H}","-framerate","20","-i","pipe:0","-an","-vf","ass=labels.ass",
             "-c:v","libx264","-threads","4","-preset","fast","-crf","15","-pix_fmt","yuv420p",
             "-movflags","+faststart",str(out)]
        with subprocess.Popen(cmd,cwd=tmp,stdin=subprocess.PIPE) as encoder:
            for row in rows:
                encoder.stdin.write(pixels(row))
            encoder.stdin.close()
            if encoder.wait():
                raise RuntimeError("Encoding failed")
    print(out.name,len(rows),"frames")


if __name__=="__main__":
    with (HERE/"results/frames.csv").open() as f:
        rows=list(csv.DictReader(f))
    for method in ("translation","scale"):
        render(method,[r for r in rows if r["method"]==method])

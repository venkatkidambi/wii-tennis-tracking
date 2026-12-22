"""Offline diagnostics. Reuse M4's native-size canvas, 8x detail and marker conventions."""
import csv
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"milestone4"))
from video import ASS, CYAN, PINK, MUTED, W, H, timestamp, pixels

AMBER = (255,188,101)


def captions(out, n, r):
    def label(x,y,s,size=16,color=(246,248,255),align=7):
        out.write(f"Dialogue: 0,{timestamp(n)},{timestamp(n+1)},Label,,0,0,0,,"
                  f"{{\\an{align}\\pos({x},{y})\\fs{size}\\c&H{bytes(color[::-1]).hex()}&}}{s}\n")

    label(664,18,"CENTER DETAIL",17)
    label(904,18,"8x",17,MUTED,9)
    if not (r["ref_u"] or r["u"]):
        label(784,164,"NO POSITION",17,MUTED,8)
    result = r["evaluation"]
    color = AMBER if result in ("outlier","rejected") else CYAN
    outcome = {"seed":"MANUAL SEED","unscored":"NO REFERENCE","pass":"PASS",
               "rejected":"ABSTAIN","outlier":"OVER 3 PX"}[result]
    def fmt(k):
        return f"{float(r[k]):.2f}" if r[k] else "--"
    label(664,310,"ERROR (PX)",14,MUTED)
    label(664,330,fmt("error_px"),23,color)
    label(904,310,"VERDICT",14,MUTED,9)
    label(904,333,outcome,15,color,9)
    for x,key in [(664,"u"),(794,"v")]:
        label(x,381,key.upper()+" (PX)",14,MUTED)
        label(x,402,fmt(key),22)
    label(664,474,"VISIBILITY",15,MUTED)
    label(904,470,f"{float(r['confidence']):.3f}",20,CYAN,9)
    label(16,466,"TAPIR  /  "+r["device"].upper(),21)
    label(622,468,{"ok":"ACCEPTED","seed":"MANUAL SEED","rejected":"ABSTAIN"}[r["status"]],
          17,CYAN if r["u"] else AMBER,9)
    label(16,499,f"RALLY {r['rally'].upper()}   /   FRAME {r['frame_id']}",15,MUTED)
    label(352,499,"TAPIR",15,CYAN)
    label(428,499,"Emulator UV" if r["ref_u"] else "No UV",15,PINK if r["ref_u"] else MUTED)
    label(622,499,"20 FPS",15,MUTED,9)


def render(d, rows):
    dest=HERE/f"{d}.mp4"
    with tempfile.TemporaryDirectory() as tmp:
        with open(Path(tmp)/"labels.ass","w") as out:
            out.write(ASS)
            for i,r in enumerate(rows):
                captions(out,i,r)
        args=["ffmpeg","-v","error","-y","-f","rawvideo","-pixel_format","rgb24",
              "-video_size",f"{W}x{H}","-framerate","20","-i","pipe:0","-an","-vf","ass=labels.ass",
              "-c:v","libx264","-threads","4","-preset","fast","-crf","16","-pix_fmt","yuv420p",
              "-movflags","+faststart",str(dest)]
        with subprocess.Popen(args,cwd=tmp,stdin=subprocess.PIPE) as p:
            for r in rows:
                p.stdin.write(pixels(r))
            p.stdin.close()
            if p.wait():
                raise RuntimeError("Encoding failed")
    print(dest.name,len(rows),"frames")


if __name__=="__main__":
    with (HERE/"results/frames.csv").open() as f:
        rows=list(csv.DictReader(f))
    for d in sorted({r["device"] for r in rows}):
        render(d,[r for r in rows if r["device"]==d])

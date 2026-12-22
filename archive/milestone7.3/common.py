"""Lossless raw stream access. No memory or camera data."""
import csv
import hashlib
from pathlib import Path
import subprocess as sp

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
WORK=ROOT/"build/m73"
OUT=HERE/"results"
N=640*456*3

def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))

def save(path,rows):
    with path.open("w",newline="") as f:
        w=csv.DictWriter(f,rows[0],lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def verify(base,manifest):
    for line in manifest.read_text().splitlines():
        h,name=line.split()
        if h!=digest(base/name):
            raise ValueError(f"{name} changed")

def decode(run):
    cmd=["ffmpeg","-nostdin","-v","error","-threads","3","-i",str(run/"rgb.mkv"),
         "-fps_mode","passthrough","-threads","1","-pix_fmt","rgb24","-f","rawvideo","pipe:1"]
    with sp.Popen(cmd,stdout=sp.PIPE) as p:
        buf=bytearray(N)
        for n in range(2005):
            if p.stdout.readinto(buf)!=N:
                raise ValueError((run,n,"short stream"))
            if n>=5:
                yield divmod(n-5,500),buf
        if p.stdout.read(1) or p.wait():
            raise ValueError(f"Decode failed or wrong length in {run}")

def crop(rgb,x,y,w,h):
    x=min(640-w,max(0,x))
    y=min(456-h,max(0,y))
    return b"".join(rgb[j*1920+3*x:j*1920+3*(x+w)] for j in range(y,y+h))

def png(path,w,h,rgb):
    assert len(rgb)==w*h*3
    sp.run(["ffmpeg","-v","error","-y","-f","rawvideo","-s",f"{w}x{h}","-pix_fmt","rgb24",
            "-i","pipe:0","-frames:v","1",str(path)],input=rgb,check=True)

"""Compare native outputs on the archived RGB streams. No camera or memory files."""
import argparse
import csv
import hashlib
import math
from pathlib import Path
import struct
import subprocess
import sys
import zlib

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--history", type=Path, default=ROOT/"archive")
parser.add_argument("--extension", type=Path, default=ROOT/"build/live")
parser.add_argument("--boot", choices="ABCDEFGHIJKLMNO")
args = parser.parse_args()
history = args.history
sys.path[:0] = [str(args.extension), str(history/"milestone7.3")]
from common import read, decode


def development(boot):
    m7 = history/"milestone7"
    plan = read(m7/f"plan-{boot}.csv")
    draws = {Path(r["png"]).name:r for r in read(m7/"telemetry"/plan[0]["run"]/"draws.csv") if r["png"]}
    for clip in plan:
        paths = sorted((m7/"clips"/clip["point"]).glob("*.png"))
        assert len(paths)==int(clip["images"]) and (paths[0].name,paths[-1].name)==(clip["first"],clip["last"])
        for i, path in enumerate(paths):
            scan = zlib.decompress(path.read_bytes()[41:-16])
            assert len(scan)==1921*456 and not any(scan[::1921])
            rgb = b"".join(scan[j+1:j+1921] for j in range(0,len(scan),1921))
            yield clip,i,draws[path.name],rgb


def held_out(boot):
    clips = {int(c["window"]):c for c in read(history/"milestone7.3"/"manifest.csv")
             if c["point"][0]==boot}
    run = ROOT/"build/m73"/clips[0]["run"]
    draws = [r for r in read(run/"draws.csv") if r["png"]]
    assert len(draws)==2005
    for (window,i),buf in decode(run):
        c = clips[window]
        if int(c["start"])<=i<=int(c["stop"]):
            yield c,i-int(c["start"]),draws[5+window*500+i],bytes(buf)


def replay(boot):
    import tennis_live as live
    if boot<"E":
        rows = (r for r in read(history/"milestone7.2/results/tracks.csv")
                if r["method"]=="combined" and r["point"][0]==boot)
        stream = development(boot)
    else:
        rows = read(history/"milestone7.3/results"/boot/"tracks.csv")
        stream = held_out(boot)
    digest = hashlib.sha256()
    frames = seeds = empty = 0
    for (clip,i,draw,rgb),r in zip(stream, rows, strict=True):
        fid,ticks,vi = (int(draw[k]) for k in ("frame_id","xfb_ticks","source"))
        vi += 3300
        assert vi+1==int(draw["delivery"])+3300
        assert clip["point"]==r["point"] and i==int(r["index"])
        assert draw["crc32"]==f"{zlib.crc32(rgb):08x}"==r.get("crc32",draw["crc32"])
        if "frame_id" in r:
            assert int(r["frame_id"])==fid
        else:
            assert int(r["ordinal"])==5+int(clip["window"])*500+int(clip["start"])+i
        query = (int(clip["seed_x"]),int(clip["seed_y"])) if not i else (-1,-1)
        phase,src,u,v,d,_,trail,queued = live.frame(rgb,fid,ticks,vi,*query)
        assert (phase,src)==(r["after"],r["source"]) and not queued, (boot,fid)
        if src=="abstain":
            empty += 1
            assert not trail and all(map(math.isnan,(u,v,d)))
            pixels = live.preview(rgb,fid)[26*640*4:]
            for k in range(3):
                assert pixels[2-k::4]==rgb[26*640*3+k::3]
        else:
            assert 1<=trail<=12 and d>0
            assert abs(u-float(r["u"]))<=.0000051 and abs(v-float(r["v"]))<=.0000051, (boot,fid)
        assert draw["crc32"]==f"{zlib.crc32(rgb):08x}"
        # Exact binary comparison with the original M8 bridge, excluding timing.
        digest.update(struct.pack("<QQQfffB",fid,ticks,vi,u,v,d,trail))
        digest.update(f"{phase}/{src}\n".encode())
        frames += 1
        seeds += i==0
    assert seeds==4
    assert live.frame(rgb,fid,ticks,vi) is None
    assert live.frame(rgb,fid-1,ticks+1,vi+1) is None
    assert live.frame(rgb,fid+1,ticks-1,vi+1) is None
    assert live.frame(rgb,fid+1,ticks+1,vi) is None
    assert live.frame(rgb[:-1],fid+1,ticks+1,vi+1) is None
    assert live.frame(rgb,fid+2,ticks+2,vi+2)[:2]==("idle","abstain")
    assert live.frame(rgb,fid+3,ticks+3,vi+3,1,1)[:2]==("bad seed","abstain")
    print(boot,seeds,frames,empty,digest.hexdigest(),sep=",")


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Run checks without -O")
    if args.boot:
        replay(args.boot)
    else:
        # A fresh process resets M8's frame counters for each independent boot.
        print("boot,clips,frames,abstain,sha256",flush=True)
        for b in "ABCDEFGHIJKLMNO":
            subprocess.run([sys.executable,"-B",__file__,*sys.argv[1:],"--boot",b],check=True)

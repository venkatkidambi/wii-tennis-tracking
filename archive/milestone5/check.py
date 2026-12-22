"""Check the actual RGB scaling convention and independently audit post-run counts."""
import csv
from math import hypot
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent.parent


def resize_check():
    for x,y in [(21,35),(344,370),(621,436)]:
        buf = bytearray(640*456*3)
        for j in range(y-4,y+5):
            start=(640*j+x-4)*3
            buf[start:start+27]=b"\xff"*27
        raw=subprocess.check_output(
            ["ffmpeg","-v","error","-f","rawvideo","-pixel_format","rgb24","-video_size",
             "640x456","-i","pipe:0","-vf","scale=256:256:flags=bilinear+accurate_rnd",
             "-threads","1","-pix_fmt","rgb24","-f","rawvideo","pipe:1"],input=buf)
        weights=raw[::3]
        u=sum((i%256+.5)*w for i,w in enumerate(weights))/sum(weights)*640/256-.5
        v=sum((i//256+.5)*w for i,w in enumerate(weights))/sum(weights)*456/256-.5
        print("Resize centroid",x,y,"error",round(hypot(x-u,y-v),5),"px")
        assert hypot(x-u,y-v)<.15


def read(path):
    with (ROOT/path).open() as f:
        return list(csv.DictReader(f))


def audit():
    old={(r["rally"],r["png"]):r for r in read("milestone4/results/frames.csv")
         if r["method"]=="scale"}
    results=read("milestone5/results/frames.csv")
    for d in sorted({r["device"] for r in results}):
        rows=[r for r in results if r["device"]==d]
        assert [(r["rally"],r["png"]) for r in rows]==list(old)
        n=accepted=passed=extra=0
        for r in rows:
            prior=old[r["rally"],r["png"]]
            for k in ("frame_id","index","ref_u","ref_v"):
                assert r[k]==prior[k]
            if r["index"]=="0":
                assert r["evaluation"]=="seed" and (r["u"],r["v"])==("344","370")
                continue
            visible=float(r["confidence"])>.5
            assert bool(r["u"])==bool(r["v"])==visible
            if not r["ref_u"]:
                assert r["evaluation"]=="unscored" and not r["error_px"]
                continue
            n+=1
            accepted+=visible
            if visible:
                assert (r["raw_u"],r["raw_v"])==(r["u"],r["v"])
                error=hypot(float(r["u"])-float(prior["ref_u"]),float(r["v"])-float(prior["ref_v"]))
                assert abs(float(r["error_px"])-error)<1e-9
                assert r["evaluation"]==("pass" if error<=3 else "outlier")
                passed+=error<=3
                extra+=error<=3 and prior["evaluation"]=="rejected"
            else:
                assert r["evaluation"]=="rejected" and not r["error_px"]
        print(d,"scored, accepted, passed, passed on adaptive DIC rejects",n,accepted,passed,extra)
        assert n==462


if __name__=="__main__":
    resize_check()
    audit()

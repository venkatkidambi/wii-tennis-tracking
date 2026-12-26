"""Reprocess original M7 RGB through the exact live stream, then score offline."""
import csv
from math import hypot, isfinite, sqrt, ceil
from pathlib import Path
from statistics import mean
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/"build/rl1"),str(ROOT/"build/mm2")]
from mayhem.miis.replay import pixels
from mayhem.mm2.scene import Scene, ROLES

ARCHIVE = ROOT/"archive/milestone7"
OUT = ROOT/"build/mm2"


def generate(path):
    with path.open("w") as out:
        w = csv.writer(out,lineterminator="\n")
        fields = ["source","x","y","scale","height","hx","hy","tx","ty","dx","dy","distance","proximity","closing","height_ratio"]
        w.writerow(["clip","index","fid","ticks","ball","u","v","diameter","us"]+
                   [role[0]+k for role in ROLES for k in fields])
        for folder in sorted((ARCHIVE/"clips").glob("??")):
            scene = Scene()
            for i,p in enumerate(sorted(folder.glob("*.png"))):
                fid,ticks = map(int,p.stem.split("-"))
                scene(pixels(p),fid,ticks,i+1)
                w.writerow([folder.name,i,fid,ticks,scene.kind,scene.u,scene.v,scene.d,scene.ns/1000,
                            *scene.poses[0],*scene.relative[0],*scene.poses[1],*scene.relative[1]])


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def stats(values):
    v = sorted(x for x in values if isfinite(x))
    if not v:
        return dict(n=0,mean=None,rms=None,p95=None,max=None)
    return dict(n=len(v),mean=round(mean(v),4),rms=round(sqrt(mean(x*x for x in v)),4),
                p95=round(v[ceil(.95*len(v))-1],4),max=round(v[-1],4))


def score(path):
    data = {(r["clip"],int(r["index"])):r for r in read(path)}
    labels = read(ROOT/"mayhem/miis/labels.csv")
    truth = {(r["point"],int(r["index"])):r for r in read(ARCHIVE/"results/labels.csv")}
    assert truth.keys()==data.keys()
    results = []
    def metric(name,values):
        row = dict(metric=name,total=len(values),**stats(values))
        print(*row.values())
        results.append(row)

    ball = []
    for k,r in data.items():
        ref = truth[k]
        assert int(r["fid"])==int(ref["frame_id"]) and int(r["ticks"])==int(ref["xfb_ticks"])
        if ref["phase"]=="target":
            ball.append(hypot(float(r["u"])-float(ref["ref_u"]),float(r["v"])-float(ref["ref_v"])))
    metric("ball_px",ball)
    print("ball within 5 px",sum(d<=5 for d in ball))
    clips = sorted({k[0] for k in data})
    for key in ["ball","fsource","bsource"]:
        metric(key+"_first_index",[next((i for (name,i),r in data.items() if name==c and r[key]=="seed"),
                                        float("nan")) for c in clips])
    # MM-1 used these landmarks for manual starts. Here they are a second
    # independent check, loaded only after the last automated replay.
    starts = read(ROOT/"mayhem/miis/seeds.csv")
    for role in ROLES:
        f = role[0]
        early = []
        for s in starts:
            r = data[s["clip"],int(s["index"])]
            x,y = ((int(s[f+"h"+a])+int(s[f+"t"+a]))/2 for a in "xy")
            early.append(hypot(float(r[f+"x"])-x,float(r[f+"y"])-y))
        metric(role+"_early_px",early)
        metric(role+"_availability",[int(r[f+"source"]!="missing") for r in data.values()])
    metric("paired_availability",[int(r["fsource"]!="missing" and r["bsource"]!="missing")
                                  for r in data.values()])
    errors = {name:[] for name in ("front","back","head","torso","height_pct","relative","proximity","joint")}
    swaps = 0
    for s in labels:
        k = s["clip"],int(s["index"])
        r = data[k]
        centers = {}
        for f in "fb":
            centers[f] = tuple((int(s[f+"h"+a])+int(s[f+"t"+a]))/2 for a in "xy")
        u,v = float(truth[k]["ref_u"]),float(truth[k]["ref_v"])
        for role,other in zip(ROLES,"bf"):
            f = role[0]
            x,y = centers[f]
            err = hypot(float(r[f+"x"])-x,float(r[f+"y"])-y)
            errors[role].append(err)
            errors["joint"].append(err)
            ox,oy = centers[other]
            swaps += hypot(float(r[f+"x"])-ox,float(r[f+"y"])-oy)<err
            for part in ("head","torso"):
                a = f+part[0]
                errors[part].append(hypot(float(r[a+"x"])-int(s[a+"x"]),float(r[a+"y"])-int(s[a+"y"])))
            h = int(s[f+"h"])
            errors["height_pct"].append(abs(float(r[f+"height"])/h-1)*100)
            errors["relative"].append(hypot(float(r[f+"dx"])-(x-u),float(r[f+"dy"])-(y-v)))
            errors["proximity"].append(abs(float(r[f+"proximity"])-hypot(u-x,v-y)/h))
    for name,v in errors.items():
        metric(name,v)
    print("wrong role",swaps,"midpoint within 5 px",sum(x<=5 for x in errors["joint"]))
    metric("scene_us",[float(r["us"]) for r in data.values()])
    with (OUT/"accuracy.csv").open("w") as f:
        w = csv.DictWriter(f,results[0],lineterminator="\n")
        w.writeheader()
        w.writerows(results)


if __name__=="__main__":
    path = OUT/"frames.csv"
    generate(path)
    score(path)

"""Score the image-only hand stream after processing the archived clips."""
import csv
from math import hypot, isfinite
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/"build"/name) for name in ("mm3","mm2","rl1")]
from mayhem.miis.replay import pixels
from mayhem.mm2.replay import stats
from mayhem.mm3.vision import View, Hand
from mayhem.mm3.report import write, HZ


def generate(path):
    with path.open("w") as out:
        w = csv.writer(out,lineterminator="\n")
        w.writerow(["clip","index","fid","role","height","hand_us","all_us",*Hand._fields])
        for folder in sorted((ROOT/"archive/milestone7/clips").glob("??")):
            view = View()
            for i,p in enumerate(sorted(folder.glob("*.png"))):
                fid,ticks = map(int,p.stem.split("-"))
                view(pixels(p),fid,ticks,i+1)
                for role,pose,g in zip(("front","back"),view.poses,view.hands):
                    w.writerow([folder.name,i,fid,role,pose.height,view.hand_ns/1000,(view.ns+view.hand_ns)/1000,*g])


def score(path,labels):
    with path.open() as f:
        rows = {(r["clip"],r["index"],r["role"]):r for r in csv.DictReader(f)}
    print(labels)
    with Path(__file__).with_name(labels).open() as f:
        marks = list(csv.DictReader(f))
    results = []
    for role in ("front","back"):
        errors,hidden = [],[]
        for s in marks:
            k = s["clip"],s["index"],role
            r = rows[k]
            d = None
            if s[role+"_x"]:
                d = hypot(float(r["x"])-int(s[role+"_x"]),float(r["y"])-int(s[role+"_y"]))
                errors.append(d)
            else:
                hidden.append(isfinite(float(r["x"])))
            results.append(dict(clip=k[0],index=k[1],role=role,fid=r["fid"],x=r["x"],y=r["y"],
                                ref_x=s[role+"_x"],ref_y=s[role+"_y"],error=d))
        a = [r for r in rows.values() if r["role"]==role]
        print(role,"visible",len(errors),stats(errors),"unmarked outputs",sum(hidden),"/",len(hidden),
              "frames",len(a),"positions",sum(isfinite(float(r["x"])) for r in a),
              "velocity",sum(isfinite(float(r["speed"])) for r in a),
              "swings",sum(r["swing"]=="True" for r in a))
    write(path.with_name(labels),results)
    if labels=="checks.csv":
        for k in ("hand_us","all_us"):
            print(k,stats([float(r[k]) for r in rows.values() if r["role"]=="front"]))
        velocities(path,rows)


def velocities(path,rows):
    # Two XFB intervals have a fixed duration, even for alternating field lengths.
    with Path(__file__).with_name("motion_marks.csv").open() as f:
        marks = list(csv.DictReader(f))
    results = []
    for a,b in zip(marks,marks[1:]):
        if (a["clip"],a["role"])!=(b["clip"],b["role"]):
            continue
        assert int(b["index"])-int(a["index"])==2
        def relative(m,k):
            return (int(m[k])-int(m["t"+k]))/int(m["height"])
        v = hypot(*(relative(b,k)-relative(a,k) for k in "xy"))*HZ/2
        r = rows[b["clip"],b["index"],b["role"]]
        speed = float(r["speed"])
        results.append(dict(clip=b["clip"],end=b["index"],role=b["role"],reference=v,
                            speed=speed,error=abs(v-speed)))
    print("two-interval speed",len(results),stats([r["error"] for r in results]))
    write(path.with_name("velocity.csv"),results)


if __name__=="__main__":
    p = ROOT/"build/mm3/hands.csv"
    generate(p)
    for labels in ("labels.csv","checks.csv"):
        score(p,labels)

"""Offline only. Compare a completed replay against M7 telemetry and shoe labels."""
import csv
from math import ceil, hypot, isfinite
from pathlib import Path
from statistics import mean, median

from ground_truth.projection import project

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ARCHIVE = ROOT/"archive/milestone7"
OUT = ROOT/"build/court"
# Approximate line centers in game units from the opening frame's archived
# inverse camera on Y=0. Neither constants nor cameras enter the estimator.
X, Z = 54.3, 118.


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def camera_rows():
    cameras = {}
    for j,boot in enumerate("ABCD"):
        for r in read(next((ARCHIVE/"telemetry").glob(f"record-{j}.*/camera.csv"))):
            m = [float(r[f"v{i}"]) for i in range(12)]
            p = [float(r[f"p{i}"]) for i in range(16)]
            rect = [float(r[k]) for k in ("left","top","width","height","near","far")]
            cameras[boot,r["vi"]] = m,p,rect
    return cameras


def inverse(camera, u, v):
    m,p,(left,top,w,h,_,_) = camera
    nx,ny = 2*(u+7/12-left)/w-1, 1-2*(v+7/12-top)/h
    a,b,c = (p[0]*m[i]+(nx+p[2])*m[8+i] for i in (0,2,3))
    d,e,f = (p[5]*m[4+i]+(ny+p[6])*m[8+i] for i in (0,2,3))
    return (b*f-c*e)/(a*e-b*d)/X, (c*d-a*f)/(a*e-b*d)/Z


def summary(name, errors):
    # One normalized unit equals half a court dimension. Report full-span %.
    valid = [(50*abs(x),50*abs(z)) for x,z in errors if isfinite(x) and isfinite(z)]
    if not valid:
        return [name,len(errors),0]+[""]*6
    xs,zs = map(sorted,zip(*valid))
    i = ceil(.95*len(valid))-1
    return [name,len(errors),len(valid),*(round(v,4) for v in
            (mean(xs),mean(zs),xs[i],zs[i],max(xs),max(zs)))]


def evaluate():
    data = read(OUT/"frames.csv")
    index = {(r["clip"],r["index"]):r for r in data}
    truth = {(r["point"],r["index"]):r for r in read(ARCHIVE/"results/labels.csv")}
    assert len(index)==len(data) and index.keys()==truth.keys()
    cameras = camera_rows()
    groups = {}
    lines,naive,actual = [],[],[]
    lr = halves = simultaneous = 0
    for key,r in index.items():
        t = truth[key]
        assert (int(r["fid"]),int(r["ticks"]))==(int(t["frame_id"]),int(t["xfb_ticks"]))
        if t["phase"]!="target":
            continue
        clip = r["clip"]
        x,z = float(t["x"])/X, float(t["z"])/Z
        bx,bz = float(r["ball_x"]),float(r["ball_z"])
        error = bx-x,bz-z
        split = "development" if clip[0] in "AB" else "check"
        for k in ("ball",split,t["stage"],clip):
            groups.setdefault(k,[]).append(error)
        if isfinite(bx):
            groups.setdefault(r["ball_source"],[]).append(error)
            lr += (bx>=0)==(x>=0)
            halves += (bz>=0)==(z>=0)
            simultaneous += r["front_source"]==r["back_source"]=="feet"
        # Separate calibration error from identifying the ground point.
        cam = cameras[clip[0], t["xyz_vi"]]
        u,v,_ = project(cam,(x*X,0,z*Z))
        assert hypot(*(a-b for a,b in zip(inverse(cam,u,v),(x,z))))<1e-6
        s,c,w,dc,dw,k = (float(r[j]) for j in ("s","c","w","dc","dw","k"))
        def ground(u,v):
            width = w+dw*(v-s)
            return (u-c-dc*(v-s))/width, .54+k*(v-s)/width
        gx,gz = ground(u,v)
        lines.append((gx-x,gz-z))
        if isfinite(bx) and w+dw*(float(r["v"])-s)>0:
            _,nz = ground(float(r["u"]),float(r["v"]))
            naive.append(50*abs(nz-z))
            actual.append(50*abs(bz-z))

    results = [summary(name,groups[name]) for name in
               ["ball","development","check","toss","flight","result","shadow","predicted"]+
               sorted({r["clip"] for r in data})]
    results.append(summary("line_calibration",lines))
    excluded = {}
    for role in ("front","back"):
        errors = []
        for label in read(HERE/"stances.csv"):
            key = label["clip"],label["index"]
            r,t = index[key],truth[key]
            if label[role]!="visible":
                excluded.setdefault(label[role],[]).append(r[role+"_source"])
                continue
            cam = cameras[key[0][0],t["xyz_vi"]]
            x,z = inverse(cam,float(label[role+"_u"]),float(label[role+"_v"]))
            errors.append((float(r[role+"_x"])-x,float(r[role+"_z"])-z))
        results.append(summary(role,errors))

    with (OUT/"metrics.csv").open("w") as out:
        writer = csv.writer(out,lineterminator="\n")
        writer.writerow("set,total,reported,mae_width_pct,mae_length_pct,p95_width_pct,p95_length_pct,max_width_pct,max_length_pct".split(","))
        writer.writerows(results)
    for row in results:
        if len(row[0])>2:
            print(*row)
    print("Correct left/right, court half, jointly available on targets",lr,halves,simultaneous)
    print("Median absolute depth error % directly projecting ball vs estimated",len(naive),round(median(naive),3),round(median(actual),3))
    print("Unscored labels, abstentions/total", {k:(v.count("missing"),len(v)) for k,v in excluded.items()})
    us = sorted(float(r["us"]) for r in data)
    print("All frames", len(data),"maps",sum(isfinite(float(r["s"])) for r in data))
    for role in ("ball","front","back"):
        print(role, sum(r[role+"_source"]!="missing" for r in data))
    print("Additional microseconds mean, p95",round(mean(us),2),us[ceil(.95*len(us))-1])


if __name__ == "__main__":
    evaluate()

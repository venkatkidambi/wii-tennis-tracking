"""Offline only. Join by boot, episode and the calibrated memory VI."""
from collections import Counter, defaultdict
import csv
import gzip
import math
from pathlib import Path
from statistics import mean
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ground_truth.projection import project, transform

HZ = 729_000_000
SCALES = (640,456,640,640,456,640,640,456)
FIELDS = "u v d du dv dd ddu ddv tracking uncertain searching valid".split()
# M3 GX ball batch, final vertex norm times model scale. A size proxy only.
RADIUS = .25 * math.hypot(3.0652279854, -3.5394210815, -1.7697099447)


def require(value, message):
    if not value:
        raise ValueError(message)


def read(folder, name):
    path = folder/(name+".csv")
    with (path.open(newline="") if path.exists() else gzip.open(str(path)+".gz","rt",newline="")) as f:
        yield from csv.DictReader(f)


def label(row):
    v,p = [tuple(float(row[f"{k}{i}"]) for i in range(n)) for k,n in (("v",12),("p",16))]
    vp = tuple(float(row[k]) for k in "left top width height near far".split())
    xyz = tuple(float(row[k]) for k in "xyz")
    if (row["ok"]!="1" or vp!=(0,0,640,456,0,1) or p[14]!=-1 or
            not all(map(math.isfinite,v+p+xyz)) or any(p[i] for i in (1,3,4,7,8,9,12,13,15))):
        return None
    u,y,inside = project((v,p,vp),xyz)
    if not inside:
        return ()
    x,_,z = transform(v,xyz)
    # Horizontal silhouette of a sphere. Raw XFB pixels are not square in display space.
    d = 640*p[0]*RADIUS*math.sqrt(x*x+z*z-RADIUS**2)/(z*z-RADIUS**2)
    return u,y,d


def central(q, t, i):
    # A future reference is used only in this offline comparison.
    a,b = (t[i]-t[i-1])/HZ, (t[i+1]-t[i])/HZ
    first,second = [],[]
    for l,c,r in zip(q[i-1],q[i],q[i+1]):
        left,right = (c-l)/a,(r-c)/b
        first.append((b*left+a*right)/(a+b))
        second.append(2*(right-left)/(a+b))
    return first+second[:2]


def check(rows):
    history = 0
    for i,r in enumerate(rows):
        values = [float(r[k]) for k in FIELDS]
        source = r["source"]
        require(int(r["fid"])==int(rows[0]["fid"])+i and int(r["source_vi"])==3309+i
                and int(r["delivery_vi"])==3310+i and (not i or int(r["ticks"])>int(rows[i-1]["ticks"])),
                "frame discontinuity")
        require(all(map(math.isfinite,values)) and sum(values[8:11])==1 and
                set(values[8:])<={0,1}, "bad vector")
        if source in ("abstain","verified"):
            history = 0
            require(not values[8] and (source!="verified" or values[9]), "bad miss state")
            require((source=="abstain")== (values[:3]==[0]*3), "stale or missing geometry")
        else:
            require(source in ("seed","measured","reinit","continued") and values[8] and
                    values[2]>0, "bad measurement")
            history = 1 if source in ("seed","reinit") else history+1
        require(values[11]==(history>=7) and (values[11] or not any(values[3:8])),
                "derivative crossed a gap or restart")


def evaluate(frames, refs, stats, errors):
    truth = [label(refs[int(r["source_vi"])-2]) for r in frames]
    ticks = [int(r["ticks"]) for r in frames]
    before = True
    local = Counter()
    for i,(r,q) in enumerate(zip(frames,truth)):
        source = r["source"]
        before &= q is not None
        local["total"]+=1
        if q is None:
            local["invalid"]+=1
            local["unscored_emissions"]+=source!="abstain"
            continue
        if not q:
            local["outside"]+=1
            local["unscored_emissions"]+=source!="abstain"
            continue
        local["scored"]+=1
        local[source]+=1
        if before:
            local["before"]+=1
        if source=="abstain":
            continue
        v = [float(r[k])*s for k,s in zip(FIELDS,SCALES)]
        err = math.dist(q[:2], v[:2])
        correct = err<=3
        local["correct"]+=correct
        local["wrong"]+=not correct
        if before:
            local["pre_correct"]+=correct
            local["pre_wrong"]+=not correct
        errors["position_px"].append(err)
        errors[source+"_px"].append(err)
        errors["width_proxy_px"].append(abs(q[2]-v[2]))
        if source=="seed":
            local["seed_index"]=i
            local["seed_ok"]+=correct
        if float(r["valid"]):
            local["valid"]+=1
            if i+1==len(frames) or not all(truth[i-6:i+2]):
                continue
            gt = central(truth,ticks,i)
            vel = math.dist(gt[:2],v[3:5])
            acc = math.dist(gt[3:],v[6:8])
            errors["velocity_px_s"].append(vel)
            errors["acceleration_px_s2"].append(acc)
            errors["width_rate_proxy_px_s"].append(abs(gt[2]-v[5]))
            # Group by reference curvature only, never gate the observation.
            group = "abrupt" if math.hypot(*gt[3:])>=2*60**2 else "other"
            errors[group+"_velocity_px_s"].append(vel)
            errors[group+"_acceleration_px_s2"].append(acc)
    stats.update({k:n for k,n in local.items() if k!="seed_index"})
    return local


def run(folder, stats, errors, times):
    refs, trials = defaultdict(dict), defaultdict(list)
    for row in read(folder,"reference"):
        e,vi = int(row["episode"]),int(row["vi"])
        require(vi not in refs[e],"duplicate reference")
        refs[e][vi]=row
    for row in read(folder,"observations"):
        e=int(row.pop("episode"))
        trials[e].append(row)
    require(set(trials)==set(range(1,9)), "incomplete episodes")
    for e,rows in trials.items():
        require(len(rows)==241, "incomplete trace")
        check(rows)
        if e<=4:
            labels = refs[e]
            require(set(labels)==set(range(3308,3548)), "reference discontinuity")
            labels[3307] = refs[0][3307]
            local = evaluate(rows,labels,stats,errors)
            print(folder.name,e,rows[0]["wait"],local.get("seed_index","missing"),local["scored"],
                  local["correct"],local["wrong"],local["abstain"],local["valid"])
        else:
            other = trials[{5:3,6:1,7:4,8:2}[e]]
            for row,ref in zip(rows,other):
                stats["replays"]+=1
                stats["hash_diff"]+=row["sha256"]!=ref["sha256"]
                stats["vector_diff"]+=any(row[k]!=ref[k] for k in FIELDS)
                stats["meta_diff"]+=any(row[k]!=ref[k] for k in row if k not in FIELDS+["sha256"])
    timing = list(read(folder,"timing"))
    require([r["mode"] for r in timing]==["rgb","vision","vision","rgb","rgb","vision"],
            "incomplete timing pairs")
    for r in timing:
        require(int(r["count"])==240, "timed horizon")
        for metric in ("wall_ms","cpu_ms"):
            times[r["mode"]+"_"+metric].append(float(r[metric])/240)
        times["peak_MiB"].append(int(r["peak_rss_bytes"])/2**20)
    costs = list(read(folder,"vision"))
    require(len(costs)==3*241, "missing cost samples")
    for i,r in enumerate(costs):
        if not i%241:
            initializing = True
        us = float(r["ns"])/1000
        times["vision_us"].append(us)
        times["init_us" if initializing else "post_init_us"].append(us)
        if r["source"]=="seed":
            initializing = False


def summary(name,values):
    rms = math.sqrt(mean(x*x for x in values))
    p95 = sorted(values)[math.ceil(.95*len(values))-1]
    print(f"{name:28} {len(values):5} {mean(values):10.4f} {rms:10.4f} {p95:10.4f} {max(values):10.4f}")


if __name__=="__main__":
    require(len(sys.argv)>1,"provide one or more validation directories")
    stats,errors,times = Counter(),defaultdict(list),defaultdict(list)
    print("boot episode wait seed_index scored correct wrong abstain kinematic_valid")
    for path in sys.argv[1:]:
        run(Path(path),stats,errors,times)
    print(dict(stats))
    print("metric                           n       mean        rms        p95        max")
    for group in (errors,times):
        for key,values in group.items():
            summary(key,values)
    for mode in ("rgb","vision"):
        print(mode, f"{1000/mean(times[mode+'_wall_ms']):.3f} VI/s")
    require(stats["seed_ok"]==4*len(sys.argv[1:]), "initialization failure")
    require(not stats["vector_diff"] and not stats["meta_diff"], "observation replay mismatch")
    print("RL1_PASS",f"RGB hash differences {stats['hash_diff']}/{stats['replays']}")

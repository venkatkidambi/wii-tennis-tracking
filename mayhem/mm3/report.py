"""Offline numerical aggregation. Neither the controller nor the tracker loads these tables."""
import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from itertools import groupby
from math import ceil, isfinite
from pathlib import Path
from statistics import mean
from mayhem.mm3.outcomes import validate

HZ = 729000000*2/24324300
ROLES = ("f","b")


def write(path,records):
    with path.open("w") as f:
        w = csv.DictWriter(f,records[0],lineterminator="\n")
        w.writeheader()
        for r in records:
            w.writerow({k:round(v,5) if type(v)==float else v for k,v in r.items()})


def pct(v,p=.95):
    if not v: return None
    return sorted(v)[ceil(p*len(v))-1]


def avg(v):
    return mean(v) if v else None


def digest(rows):
    h = hashlib.sha256()
    for r in rows:
        h.update((",".join(v for k,v in r.items() if k not in ("trial","fid","hand_ns","scene_ns"))+"\n").encode())
    return h.hexdigest()


def evaluate(rows,role,totals,speeds,excursions):
    for r in rows:
        totals["frames"] += 1
        totals["accepted"] += isfinite(float(r[role+"x"]))
        totals["reacquired"] += int(r[role+"reacquired"])
        speed = float(r[role+"speed"])
        if isfinite(speed):
            speeds.append(speed)
            excursions.append(float(r[role+"excursion"]))
            totals["fast"] += speed>=8
            totals["near_valid"] += float(r[role+"distance"])<=1.9
    for _,chunk in groupby(rows,key=lambda r:r["point"]):
        segment = list(chunk)
        # Each image uses the state three VIs before the delivery-side sample.
        code = [int(r[role+"anim"]) for r in segment]
        # Adjacent retriggers can merge into one long slot interval. Also
        # measure occupancy independently of discrete onset detection.
        for i in range(3,len(segment)):
            active = code[i-3]&1
            totals["aligned"] += 1
            totals["active"] += active
            event = int(segment[i][role+"swing"])
            totals["aligned_events"] += event
            totals["active_events"] += active*event
            if isfinite(float(segment[i][role+"speed"])):
                totals["aligned_valid"] += 1
                totals["active_valid"] += active
        for bit,flag,prefix,lo,hi in [(1,"swing","swing",-6,24),(2,"near","contact",-12,12)]:
            onsets = [i for i,v in enumerate(code) if v&bit and (i==0 or not code[i-1]&bit)]
            events = [i-3 for i,r in enumerate(segment) if int(r[role+flag])]
            totals[prefix+"_ref"] += len(onsets)
            totals[prefix+"_visual"] += len(events)
            # Pair once per role within the same point. Keep censored starts separate.
            available = set(events)
            # Same visual stream, shifted by one second within longer points.
            # This measures chance coincidences from repeated activity.
            long = len(segment)>=120
            shifted = {(e+3+60)%len(segment)-3 for e in events} if long else set()
            if long:
                totals[prefix+"_long_events"] += len(events)
            for a in onsets:
                full = a>0 and a+lo>=0 and a+hi+3<len(code)
                totals[prefix+"_full"] += full
                if full:
                    window = segment[a+lo+3:a+hi+4]
                    totals[prefix+"_window_n"] += len(window)
                    totals[prefix+"_window_valid"] += sum(isfinite(float(r[role+"speed"])) for r in window)
                    totals[prefix+"_window_active"] += any(float(r[role+"speed"])>=8 and
                                                            float(r[role+"excursion"])>=.4 for r in window)
                candidates = [e for e in available if lo<=e-a<=hi]
                if candidates:
                    available.remove(min(candidates,key=lambda e:(abs(e-a),e)))
                    totals[prefix+"_paired"] += 1
                    totals[prefix+"_full_paired"] += full
                    totals[prefix+"_long_paired"] += long
                if long:
                    other = [e for e in shifted if lo<=e-a<=hi]
                    if other:
                        shifted.remove(min(other,key=lambda e:(abs(e-a),e)))
                        totals[prefix+"_shifted"] += 1


def summary(tag,arm,role,t,s,x):
    secs = t["frames"]/HZ
    for prefix in ("swing","contact"):
        for field in ("full","paired","full_paired","long_events","long_paired","shifted",
                      "window_n","window_valid","window_active"):
            t[prefix+"_"+field] += 0
    return dict(sample=tag,arm=arm,role=role,**t,velocity_n=len(s),coverage=t["accepted"]/t["frames"],
                speed_mean=avg(s),speed_p95=pct(s),excursion_mean=avg(x),excursion_p95=pct(x),
                fast_fraction=t["fast"]/len(s) if s else None,
                swing_hz=t["swing_visual"]/secs,near_hz=t["contact_visual"]/secs,
                animation_hz=t["swing_ref"]/secs)


def records(folder):
    for worker in range(4):
        with (folder/f"trials{worker}.jsonl").open() as f:
            trials = list(map(json.loads,f))
        with gzip.open(folder/f"motions{worker}.csv.gz","rt") as f:
            groups = groupby(csv.DictReader(f),key=lambda r:int(r["trial"]))
            for trial,(index,group) in zip(trials,groups,strict=True):
                rows = list(group)
                assert trial["trial"]==index and rows
                for a,b in zip(rows,rows[1:]):
                    if a["point"]==b["point"]:
                        assert int(b["vi"])-int(a["vi"])==int(b["fid"])-int(a["fid"])==1
                assert sum(bool(r["trigger"]) for r in rows)==trial["starts"]
                yield trial,rows


def outcomes(segment):
    m = segment[0]
    match = "games" in m
    n = len(segment)
    v = sum(r["vis"] for r in segment)
    row = dict(arm=m["arm"],trials=n,success=sum(r["success"] for r in segment),
               starts=sum(r["starts"] for r in segment),vis=v,worker_vis_s=1000*v/sum(r["ms"] for r in segment))
    if match:
        points = [p for r in segment for p in r["points"]]
        games = [g for r in segment for g in r["games"]]
        row.update(points_won=sum(p["won"] for p in points),points=len(points),games_won=sum(games),games=len(games),
                   disagreement=sum(validate(r["points"],r["games"]) for r in segment))
    else:
        row.update(contacts=sum(r["contact"] is not None for r in segment),
                   faults=sum(r["reason"]=="fault" for r in segment))
    return row


def points(t,rows):
    for (number,group),point in zip(groupby(rows,key=lambda r:int(r["point"])),t["points"],strict=True):
        rally = list(group)
        assert int(rally[-1]["vi"])+2==point["vi"]
        a,b,g = point["before"]
        v = [float(r[f+"speed"]) for r in rally for f in ROLES if isfinite(float(r[f+"speed"]))]
        yield dict(boot=t["boot"],arm=t["arm"],number=number+1,game=g+1,own=a,opp=b,won=point["won"],
                   frames=len(rally),starts=sum(bool(r["trigger"]) for r in rally),
                   valid=len(v),speed_mean=avg(v),speed_p95=pct(v),
                   swings=sum(int(r[f+"swing"]) for r in rally for f in ROLES),
                   near=sum(int(r[f+"near"]) for r in rally for f in ROLES))


def common_checks(traces,pairs):
    # Compare the same player on the same VI of a common 40-VI prefix.
    # Compute each case's change only where both policies have measured rates.
    diffs = []
    for baseline,options in pairs:
        for arm in options:
            for key in sorted({key for key,method in traces}):
                a,b = traces[key,baseline],traces[key,arm]
                n = min(40,len(a),len(b))
                speed,excursion = [],[]
                for first,second in zip(a[:n],b[:n]):
                    assert first["vi"]==second["vi"]
                    for f in ROLES:
                        v = float(second[f+"speed"])-float(first[f+"speed"])
                        if isfinite(v):
                            speed.append(v)
                            excursion.append(float(second[f+"excursion"])-float(first[f+"excursion"]))
                diffs.append(dict(key=key,baseline=baseline,arm=arm,possible=n*2,paired=len(speed),
                                  delta_speed=avg(speed),delta_excursion=avg(excursion)))
    return diffs


def contrasts(paired,wins):
    for (base,arm),pairs in groupby(paired,key=lambda r:(r["baseline"],r["arm"])):
        pairs = list(pairs)
        valid = [r for r in pairs if r["paired"]]
        changes = [wins[r["key"],arm]-wins[r["key"],base] for r in pairs]
        # Equal weight per checkpoint, then inspect the four boot means.
        boots = [mean(r["delta_speed"] for r in group)
                 for _,group in groupby(valid,key=lambda r:r["key"][:2])]
        yield dict(baseline=base,arm=arm,gained=changes.count(1),lost=changes.count(-1),
                   cases=len(valid),fraction=sum(r["paired"] for r in pairs)/sum(r["possible"] for r in pairs),
                   faster=sum(r["delta_speed"]>0 for r in valid),
                   delta_speed=mean(r["delta_speed"] for r in valid),
                   min_boot=min(boots),max_boot=max(boots),
                   delta_excursion=mean(r["delta_excursion"] for r in valid))


def report(folder,original=None):
    trials = defaultdict(list)
    totals = defaultdict(Counter)
    speeds,exc = defaultdict(list),defaultdict(list)
    times,alltimes = [],[]
    comparisons = {}
    first = {}
    details = []
    rallies = []
    repeated = 0
    for t,rows in records(folder):
        arm = t["arm"]
        key = t.get("key",t["boot"])
        signature = (digest(rows),t["success"],t.get("contact"),t.get("reason"),t["starts"],t["vis"],
                     t.get("points"),t.get("games"),t.get("hitter"),t.get("hash"))
        if (key,arm) in first:
            assert first[key,arm]==signature,(key,arm,"replay mismatch")
            repeated += 1
            continue
        first[key,arm] = signature
        match = "games" in t
        if match:
            rallies.extend(points(t,rows))
        else:
            assert len(rows)==t["vis"]
            comparisons[key,arm] = rows[:40]
        trials[arm].append(t)
        times.extend(int(r["hand_ns"])/1000 for r in rows)
        alltimes.extend(int(r["scene_ns"])/1000 for r in rows)
        local,s,x = Counter(),[],[]
        for role in ROLES:
            sub,sv,xv = Counter(),[],[]
            evaluate(rows,role,sub,sv,xv)
            local.update(sub)
            s.extend(sv)
            x.extend(xv)
            for label in (role,"both"):
                totals[arm,label].update(sub)
                speeds[arm,label].extend(sv)
                exc[arm,label].extend(xv)
        details.append(dict(key=key,arm=arm,won=t["success"],vis=t["vis"],starts=t["starts"],
                            **({"games":"".join(map(str,t["games"])),"points":len(t["points"]),
                                "points_won":sum(p["won"] for p in t["points"])} if match else
                               {"reason":t["reason"],"contact":t["contact"],"hitter":t["hitter"]}),
                            frames=len(rows),hand_n=local["accepted"],velocity_n=len(s),
                            speed_mean=avg(s),speed_p95=pct(s),excursion_p95=pct(x),
                            swings=local["swing_visual"],near=local["contact_visual"],sha256=signature[0]))
    if comparisons:
        wins = {k:s[1] for k,s in first.items()}
        if "fixed24" in trials:
            assert len(comparisons)==32*4
            for t,rows in records(original or folder.parent/"checkpoints"):
                if t["arm"] in ("fixed","sine","triangle","pulse"):
                    comparisons[t["key"],t["arm"]] = rows[:40]
                    wins[t["key"],t["arm"]] = t["success"]
            assert len(comparisons)==32*8
            pairs = [("fixed24",("sine","triangle","pulse")),
                     ("fixed",("sine12","triangle12","pulse12"))]
        else:
            assert len(comparisons)==32*9
            pairs = [("fixed",("sine","triangle","pulse","neutral")),
                     ("near_fixed",("mm2","near_triangle","near_pulse"))]
        paired = common_checks(comparisons,pairs)
        write(folder/"paired.csv",paired)
        write(folder/"contrasts.csv",list(contrasts(paired,wins)))
    else:
        assert len(first)==16
        for key in ("T1","T2","T3","T4"):
            assert len({t["hash"] for trials_ in trials.values() for t in trials_ if t["boot"]==key})==1
        write(folder/"points.csv",rallies)
    scores = [outcomes(v) for v in trials.values()]
    motion = [summary(folder.name,a,r,t,speeds[a,r],exc[a,r]) for (a,r),t in totals.items()]
    write(folder/"outcomes.csv",scores)
    write(folder/"motion.csv",motion)
    write(folder/"details.csv",details)
    cost = dict(unique=len(first),repeat_matches=repeated,images=len(times),mean_us=avg(times),
                p95_us=pct(times),scene_us=avg(alltimes),scene_p95_us=pct(alltimes),
                wall_s=float((folder/"wall.txt").read_text()))
    write(folder/"cost.csv",[cost])
    print(folder,cost)
    for r in scores: print(r)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folders",nargs="+",type=Path)
    p.add_argument("--original",type=Path,help="checkpoint traces for a separate duration experiment")
    args = p.parse_args()
    for folder in args.folders:
        report(folder,args.original)

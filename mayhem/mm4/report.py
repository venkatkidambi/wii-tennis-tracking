"""Check deterministic streams before accepting throughput numbers."""
import argparse
from collections import defaultdict
import csv
import json
import struct
from pathlib import Path
from statistics import mean

root = Path(__file__).resolve().parents[2]
ref = root/"mayhem/mm3/results/matches"
OUTPUTS = ("observations","decisions","points","games","starts","vis","scored","vision","polls","success","hash")


def read(path):
    with path.open() as f:
        return [json.loads(s) for s in f]


def results(folder):
    return [r for p in sorted(folder.glob("worker*.jsonl")) for r in read(p) if r["kind"]=="result"]


def validate(folder,stock):
    runs = results(folder)
    reference = {(t["boot"],t["arm"]):t for p in ref.glob("trials*.jsonl") for t in read(p)}
    with (ref/"details.csv").open() as f:
        details = {(r["key"],r["arm"]):r for r in csv.DictReader(f)}
    plan = json.loads((folder/"plan.json").read_text())
    assert sorted(t["job"]["id"] for t in runs)==list(range(len(plan["plans"])))
    assert all(r.get("tiled",True) for p in folder.glob("worker*.jsonl") for r in read(p)),folder
    for r in runs:
        key = r["boot"],r["arm"]
        t = reference[key]
        assert r["tiled"] and r["vis"]==r["rendered"] and t["hash"]==r["hash"]
        assert r["job"]==plan["plans"][r["job"]["id"]]
        if not r["job"].get("original",plan["stock"]):
            assert r["native"][0]==r["native"][4]==r["vis"]-1
        assert bool(r["mm3"])==r["job"]["audit"]
        if not r["job"]["limit"]:
            for k in ("vis","polls","points","games","starts","success"):
                assert r[k]==t[k],(folder,key,k)
            assert r["scored"]==int(details[key]["frames"])
            if r["mm3"]:
                assert r["mm3"]==details[key]["sha256"],(folder,key,"MM-3 stream")
        if key==("T1","near_triangle"):
            other = next(s for s in stock if s["job"]["limit"]==r["job"]["limit"])
            for k in ("rgb",)+OUTPUTS:
                assert r[k]==other[k],(folder,key,r["job"],k)
    return runs


def check_repeats(folder,runs,verified,sources):
    for r in runs:
        key = r["boot"],r["arm"]
        assert r["vis"]==r["rendered"] and r["tiled"]
        other = verified.setdefault(key,r)
        # Report raw differences separately. Never pool different policy observations.
        for field in OUTPUTS+("mm3",):
            assert other[field]==r[field],(folder,key,field)
        name = folder.name
        if "original" in r["job"]:
            name += "-original" if r["job"]["original"] else "-optimized"
        sources[key][name] = r["rgb"]


def probe(runs):
    for key in sorted(set(r["boot"] for r in runs)):
        a,b = sorted((r for r in runs if r["boot"]==key),key=lambda r:r["job"]["id"])
        assert a["job"]["original"] and not b["job"]["original"]
        def rows(r):
            return struct.iter_unpack("<IB",bytes.fromhex(r["fingerprints"]))
        diff = []
        observed = count = 0
        for (x,v),(y,w) in zip(rows(a),rows(b),strict=True):
            assert v==w
            observed += v
            count += 1
            if x!=y:
                diff.append((count,v))
        assert count==a["vis"] and observed==a["vision"]
        yield dict(boot=key,vis=count,vision=observed,timeline_equal=a["timeline"]==b["timeline"],
                   rgb_differences=len(diff),during_vision=sum(v for _,v in diff),
                   first_vi=diff[0][0]+3309 if diff else None,last_vi=diff[-1][0]+3309 if diff else None)


def tuning(folder,stock):
    grouped = defaultdict(list)
    for r in validate(folder,stock):
        grouped[r["job"]["interval"],r["job"]["raw"]].append(r)
    for settings,runs in grouped.items():
        rate = [r["vis"]*1000/r["ms"] for r in runs]
        total = sum(r["vis"] for r in runs)
        values = [sum(r["native"][i] for r in runs) for i in range(6)]
        swaps,present_ns,shown,wait_ns,readback,convert_ns = values
        assert swaps==readback and abs(swaps-total)<=len(runs)
        yield dict(audio=folder.name,interval=settings[0],raw=settings[1],
                   fps=total*1000/sum(r["ms"] for r in runs),min_fps=min(rate),max_fps=max(rate),
                   presented=shown,swaps=swaps,copies=readback,present_us=present_ns/swaps/1000,
                   wait_us=wait_ns/readback/1000,pack_us=convert_ns/readback/1000)


def write(path,rows):
    with path.open("w") as f:
        w = csv.DictWriter(f,list(rows[0]),lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k:round(v,4) if isinstance(v,float) else v for k,v in r.items()})


def samples(folder):
    with (folder/"host.csv").open() as f:
        host = [{k:float(v) for k,v in r.items()} for r in csv.DictReader(f)]
    plan = json.loads((folder/"plan.json").read_text())
    if plan["stock"] and "cpu_unit" not in plan:
        # Original control recorded Mach ticks / 1e9, before conversion on this M3.
        for row in host:
            row["cpu_seconds"] *= 125/3
    return host,plan


def pressure(host):
    return dict(peak_mib=max(h["footprint_mib"] for h in host),pressure=max(h["pressure"] for h in host),
                thermal=max(h["thermal"] for h in host),swap_start=host[0]["swap_mib"],
                swap_delta=max(h["swap_mib"] for h in host)-host[0]["swap_mib"],
                pageout=host[-1]["outs_mib"]-host[0]["outs_mib"])


def resources(folder,start,end):
    host,plan = samples(folder)
    same = [h for h in host if start<=h["time"]<=end and h["live"]==plan["n"]]
    a,b = same[0],same[-1]
    cpu = 100*(b["cpu_seconds"]-a["cpu_seconds"])/(b["time"]-a["time"])
    system = 100*(b["busy"]-a["busy"])/(b["total"]-a["total"])
    return dict(proc_cpu=cpu,host_cpu=system,gpu=mean(h["gpu"] for h in same),
                boot_s=start-host[0]["time"],**pressure(host))


def summary(folder,runs):
    plan = json.loads((folder/"plan.json").read_text())
    start,end = min(t["start"] for t in runs),max(t["time"] for t in runs)
    duration = end-start
    cold = float((folder/"wall.txt").read_text())
    vis = sum(t["vis"] for t in runs)
    pts = sum(len(t["points"]) for t in runs)
    games = sum(len(t["games"]) for t in runs)
    matches = sum(t["success"] is not None for t in runs)
    work = sum(t["ms"] for t in runs)/1000
    shown = sum(t["native"][2] for t in runs)
    return dict(stage=folder.name,workers=plan["n"],vis=vis,seconds=duration,wall=cold,
                active_fps=vis/duration,cold_fps=vis/cold,points=pts,games=games,matches=matches,
                points_min=pts*60/duration,matches_hour=matches*3600/duration,cold_matches_hour=matches*3600/cold,
                **resources(folder,start,end),utilization=work/(duration*plan["n"]),
                presented_s=None if plan["stock"] else shown/work,
                vision_us=sum(t["compute"] for t in runs)/sum(t["vision"] for t in runs)/1000,
                wait_us=None if plan["stock"] else sum(t["native"][3] for t in runs)/vis/1000,validated=len(runs))

def concurrent(folder):
    """Use only the common active interval. Interpolate between 240-VI counter samples."""
    traces = []
    for path in sorted(folder.glob("worker*.jsonl")):
        seq = []
        base = 0
        for r in read(path):
            if r["kind"]=="active": seq.append((r["time"],base))
            elif r["kind"]=="tick": seq.append((r["time"],base+r["vi"]))
            elif r["kind"]=="result":
                base += r["vis"]
                seq.append((r["time"],base))
        traces.append(seq)
    first = max(t[0][0] for t in traces)
    last = min(t[-1][0] for t in traces)
    def cumulative(t):
        n = 0
        for seq in traces:
            for (a,x),(b,y) in zip(seq,seq[1:]):
                if a<=t<=b:
                    n += x+(y-x)*(t-a)/(b-a)
                    break
            else:
                raise ValueError("interval outside worker trace")
        return n
    seconds = last-first
    assert seconds>0
    values = [cumulative(first+seconds*i/4 if i<4 else last) for i in range(5)]
    q = [(y-x)*4/seconds for x,y in zip(values,values[1:])]
    usage = resources(folder,first,last)
    return dict(overlap_s=seconds,full_fps=mean(q),q1=q[0],q2=q[1],q3=q[2],q4=q[3],
                overlap_gpu=usage["gpu"],overlap_proc=usage["proc_cpu"],overlap_system=usage["host_cpu"])


def validate_checkpoints(folder):
    with (ref.parent/"checkpoints/details.csv").open() as f:
        truth = {(r["key"],r["arm"]):r for r in csv.DictReader(f)}
    runs = [r for p in sorted(folder.glob("worker*.jsonl")) for r in read(p)]
    assert len(set((r["key"],r["arm"]) for r in runs))==len(runs)
    for r in runs:
        other = truth[r["key"],r["arm"]]
        for key in ("won","starts","vis","reason","contact","hitter","sha256"):
            assert str(r[key] if r[key] is not None else "")==other[key],(r["key"],r["arm"],key)
    return runs


def checkpoint_cost(folder):
    runs = validate_checkpoints(folder)
    assert len(runs)==128
    wall = float((folder/"wall.txt").read_text())
    start,end = min(r["begin"] for r in runs),max(r["end"] for r in runs)
    duration = end-start
    setup = [r["active"]-r["begin"] for r in runs if r["arm"]=="near_fixed"]
    again = [r["active"]-r["begin"] for r in runs if r["arm"]!="near_fixed"]
    play = [r["end"]-r["active"] for r in runs]
    plan = json.loads((folder/"plan.json").read_text())
    return dict(workers=plan["n"],checkpoints=len(runs),seconds=duration,wall=wall,new_reset=mean(setup),
                repeat_reset=mean(again),active=mean(play),grouped_per_second=len(runs)/duration,
                cold_per_second=len(runs)/wall,vis=sum(r["vis"] for r in runs),**resources(folder,start,end))


def timings(folder):
    """Cost of ending play on the first point or game; include each match restore."""
    rows = []
    for path in sorted(folder.glob("worker*.jsonl")):
        for r in read(path):
            if r["kind"]=="reset":
                t0 = r["time"]
                markers = {}
            elif r["kind"]=="active":
                active = r["time"]
                markers[0] = active
            elif r["kind"] in ("tick","point"):
                markers[r["vi"]] = r["time"]
            elif r["kind"]=="result":
                markers[r["vis"]] = r["time"]
                point = r["points"][0]["vi"]-3309
                game = next(p["vi"]-3309 for p in r["points"] if p["after"][2])
                def elapsed(vi):
                    if vi in markers:
                        return markers[vi]-t0
                    lo = max(x for x in markers if x<vi)
                    hi = min(x for x in markers if x>vi)
                    return markers[lo]-t0+(vi-lo)*(markers[hi]-markers[lo])/(hi-lo)
                rows.append(dict(stage=folder.name,id=r["job"]["id"],worker=path.stem,
                                 boot=r["boot"],arm=r["arm"],vi=r["vis"],vision=r["vision"],
                                 points=len(r["points"]),games=len(r["games"]),won=r["success"],
                                 triggers=r["starts"],restore_s=active-t0,first_point_s=elapsed(point),
                                 first_game_s=elapsed(game),direct=point in markers and game in markers,
                                 match_s=r["time"]-t0))
    return sorted(rows,key=lambda r:r["id"])


def scheduling(folder,rows):
    # Counterfactual only. Replay observed service costs with identical initial offsets.
    starts = []
    finish = []
    for p in sorted(folder.glob("worker*.jsonl")):
        stream = read(p)
        starts.append(next(r["time"] for r in stream if r["kind"]=="reset"))
        finish.append(stream[-1]["time"])
    n = len(starts)
    assigned = starts.copy()
    for row in rows:
        assigned[row["id"]%n] += row["match_s"]
    return dict(stage=folder.name,workers=n,measured_s=max(finish)-min(starts),
                round_robin_model_s=max(assigned)-min(starts),mean_restore_s=mean(r["restore_s"] for r in rows),
                mean_first_point_s=mean(r["first_point_s"] for r in rows),
                mean_first_game_s=mean(r["first_game_s"] for r in rows),
                mean_match_s=mean(r["match_s"] for r in rows))


def estimates(stage,times,checkpoints,population,generations):
    # Clock per scored unit in a reused pool, with the observed tail and scheduling overhead.
    count = population*generations
    costs = [("checkpoint (4 per reset group)",checkpoints["seconds"]/checkpoints["checkpoints"],32)]
    for unit in ("point","game","match"):
        key = unit+"s" if unit!="match" else "matches"
        costs.append((unit+" in full matches",stage["seconds"]/stage[key],1))
    for kind in ("first_point_s","first_game_s"):
        costs.append((kind[:-2]+" from toss",mean(r[kind] for r in times)/stage["workers"],1))
    for unit,seconds,units in costs:
        yield dict(unit=unit,seconds=seconds,per_candidate=units,population=population,
                   generations=generations,total_hours=seconds*units*count/3600)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path",type=Path,help="root of the numerical trial directories")
    parser.add_argument("--out",type=Path,help="write reports here (default: trial root)")
    parser.add_argument("--population",type=int,default=32)
    parser.add_argument("--generations",type=int,default=50,help="number of batches, including the initial one")
    args = parser.parse_args()
    if not __debug__ or min(args.population,args.generations)<1:
        parser.error("enable assertions and provide positive population and generation counts")
    base = args.path
    out = args.out or base
    out.mkdir(exist_ok=True,parents=True)
    stock = validate(base/"stock",results(base/"stock"))
    assert len(stock)==2
    tune = [r for mode in ("muted","null") for r in tuning(base/"compare"/mode,stock)]
    assert len(tune)==12
    table,latency,task_times,stops,costs = [],[],[],[],[]
    mixed = {}
    verified = {}
    sources = defaultdict(dict)
    for path in sorted(base.rglob("plan.json")):
        folder = path.parent
        checkpoints = "key" in json.loads(path.read_text())["plans"][0]
        if (folder/"stop.txt").exists():
            host,plan = samples(folder)
            complete = validate_checkpoints(folder) if checkpoints else results(folder)
            stops.append(dict(stage=folder.name,workers=plan["n"],elapsed=host[-1]["time"]-host[0]["time"],
                              done=len(complete),**pressure(host)))
            # A complete job from a stopped stage may still corroborate a later replay.
            if plan["queue"]:
                check_repeats(folder,complete,verified,sources)
            continue
        if checkpoints:
            costs.append(checkpoint_cost(folder))
            continue
        if folder.parent==base/"compare":
            continue
        runs = validate(folder,stock)
        if "original" in runs[0]["job"]:
            check_repeats(folder,runs,verified,sources)
            write(out/"probe.csv",list(probe(runs)))
            continue
        stage = summary(folder,runs)
        stage.update(concurrent(folder))
        table.append(stage)
        if folder.parent==base and folder.name!="stock" and all(r["job"]["audit"] for r in runs):
            check_repeats(folder,runs,verified,sources)
            per_job = timings(folder)
            latency.append(scheduling(folder,per_job))
            task_times.extend(per_job)
            if (len(runs)>=8 and stage["pressure"]==1 and stage["thermal"]<2
                    and stage["pageout"]<=64 and stage["swap_delta"]<=128):
                mixed[folder.name] = stage,per_job
        print(f'{folder.name}: {len(runs)} verified, {stage["active_fps"]:.1f} VI/s over {stage["seconds"]:.1f}s')
    evidence = [dict(boot=b,arm=a,stages=" ".join(sources[b,a]),vis=r["vis"],vision=r["vision"],
                     polls=r["polls"],triggers=r["starts"],points=len(r["points"]),games=len(r["games"]),
                     won=r["success"],rgb_variants=len(set(sources[b,a].values())),rgb_by_stage=json.dumps(sources[b,a]),
                     observations=r["observations"],decisions=r["decisions"],mm3=r["mm3"])
                for (b,a),r in sorted(verified.items())]
    for r in evidence:
        if r["rgb_variants"]>1:
            print("RGB fingerprint mismatch",r["boot"],r["arm"],"- see equivalence.csv")
    for name,data in (("tuning",tune),("throughput",table),("stops",stops),("jobs",task_times),
                      ("scheduling",latency),("equivalence",evidence)):
        if data:
            write(out/(name+".csv"),data)
    if costs:
        write(out/"checkpoints.csv",costs)
        selected = max(costs,key=lambda r:r["grouped_per_second"])
        print(f'{selected["checkpoints"]} verified checkpoint trials, {selected["grouped_per_second"]:.3f}/s')
        if mixed:
            winner,times = max(mixed.values(),key=lambda item:item[0]["active_fps"])
            print("Best completed mixed run:",winner["stage"])
            write(out/"estimates.csv",list(estimates(winner,times,selected,args.population,args.generations)))


if __name__=="__main__":
    main()

"""Check all matched comparisons and summarize point scoring in emulated time."""
import argparse
from collections import Counter
from math import dist
from pathlib import Path
from statistics import median

from mayhem.bf.native_run import plan, ARMS, check_manifest
from mayhem.bf.report import rows, write
from mayhem.bf.sweep_report import read, boot

ROOT = Path(__file__).parent
EV = ROOT/"results"
HZ = 729_000_000*2/24_324_300
OK = ("opponent_reply","live_landing")


def group(key):
    if not key.startswith("T"):
        return "receive"
    return "rally" if "-" in key else "serve"


def load(folders):
    matches = {}
    for folder in folders:
        check_manifest(folder)
        for r in rows(folder/"worker0.jsonl"):
            pair = r["key"],r["arm"]
            assert pair not in matches
            matches[pair] = r
    return matches


def validate(data):
    jobs = plan()
    assert set(data)=={(k,a) for k in jobs for a in ARMS}
    old,_ = read(EV/"receive",[EV/"sweep/grid2",EV/"sweep/grid3"],[EV/"sweep/join2"])
    apex = {r["key"]:r for r in rows(EV/"apex/worker0.jsonl") if r.get("dic")}
    for key in jobs:
        base = data[key,"rapid"]
        if group(key)=="serve":
            ref = apex[key]
            flight = [t for t in ref["trace"] if t[2]==9]
            assert base["delay"]==ref["delay"] and base["entry"][3:]==flight[0][4:7]
            assert base["speed"]==dist(flight[0][4:7],flight[3][4:7])/3>6
        else:
            ref = old[key]["-++",0]
            assert base["first_vis"]==ref["vis"],key
            for field in ("starts","events","result","first","outgoing"):
                assert base[field]==ref[field],(key,field)
        for arm in ARMS:
            r = data[key,arm]
            for field in ("before","live","entry","first","delay","speed","pre_scored"):
                assert r.get(field)==base.get(field),(key,arm,field)
            c = Counter(r["stats"])
            assert c["gate"]==c["front"]+c["back"]<=r["polls"]<=r["vis"]
            assert c["pre_motion"]==0,(key,arm,c)
            if arm=="rapid":
                assert c["adc_diff"]==c["rail_on"]==c["release"]==0
            if r["won"] is None:
                assert r["vis"]==18000
                continue
            a,b = r["before"],r["after"]
            if "pre_scored" in r:
                assert b==r["pre_scored"] and r["first"] is None and c["gate"]==0
            delta = [b[i]-a[i] for i in (0,1)]
            if b[:2]==[3,3] and a[:2] in ([4,3],[3,4]):
                delta = [-delta[1],-delta[0]]
            assert delta==[r["won"],1-r["won"]]
            assert c["returns"]+c["fault"]+c["miss"]+c["opponent_error"]==c["incoming"]
            if group(key)!="serve":
                assert r["result"] in (*OK,"miss","fault")
    print("Matched opening, first visual gate, counters, 46 archived Rapid shots and 8 DIC serve references passed")


def rate(records):
    return sum(r["won"]==1 for r in records)*60*HZ/sum(r["vis"] for r in records)


def summary(name,arm,records):
    c = Counter()
    for r in records:
        c.update(r["stats"])
    wins = sum(r["won"]==1 for r in records)
    losses = sum(r["won"]==0 for r in records)
    times = [r["vis"]/HZ for r in records]
    return dict(group=name,arm=arm,n=len(records),wins=wins,losses=losses,
                censored=len(records)-wins-losses,won_per_min=rate(records),
                net_per_min=60*(wins-losses)/sum(times),seconds=sum(times),
                median_sec=median(times),max_sec=max(times),over_10s=sum(t>10 for t in times),
                opening_returns=sum(r["result"] in OK for r in records),
                opening_attempts=sum(r["result"] is not None for r in records),
                legal=c["incoming"]-c["opponent_error"],returns=c["returns"],
                faults=c["fault"],misses=c["miss"],opponent_errors=c["opponent_error"],
                gated=c["gate"],moving_targets=c["moving_target"],bursts=c["bursts"],
                missing_animation_fields=c["missing_animation0"]+c["missing_animation1"],
                anim_front=c["animation0"],anim_back=c["animation1"],at_limit=c["rail_on"],
                at_limit_pct=100*c["rail_on"]/c["gate"] if c["gate"] else None,
                at_limit_outside=c["rail_off"],nonrest_outside=c["release"],
                last_poll_different=c["adc_diff"],polls=sum(r["polls"] for r in records))


def compare(data,out):
    jobs = plan()
    already = {k for k in jobs if "pre_scored" in data[k,"rapid"]}
    print("Scored before control, kept in raw evidence only:",sorted(already))
    details = []
    for k in jobs:
        for a in ARMS:
            r = data[k,a]
            gate = r["first"] or (None,None)
            details.append(dict(key=k,boot=boot(k),group=group(k),arm=a,pre_scored=int(k in already),won=r["won"],
                seconds=r["vis"]/HZ,fields=r["vis"],phase9_vi=r["live"] if group(k)!="rally" else None,
                serve_speed=r.get("speed"),gate_offset=gate[0],role=gate[1],
                opening=r["result"],opening_fields=r["first_vis"],
                **{n:r["stats"].get(n,0) for n in ("incoming","returns","fault","miss","opponent_error",
                        "gate","moving_target","bursts","animation0","animation1","missing_animation0","missing_animation1",
                        "rail_on","rail_off","release","adc_diff")}))
    write(out,"points.csv",details)
    table,paired = [],[]
    for name in ("all","incoming","receive","rally","serve","triggered","complete"):
        keys = [k for k in jobs if k not in already and
                (name=="all" or name==group(k) or (name=="incoming" and group(k)!="serve")
                 or (name=="triggered" and data[k,"rapid"]["first"] is not None)
                 or (name=="complete" and all(data[k,a]["won"] is not None for a in ARMS)))]
        for a in ARMS:
            records = [data[k,a] for k in keys]
            row = summary(name,a,records)
            table.append(row)
            print(name,a,row["wins"],"/",len(keys),round(row["won_per_min"],2),"wins/min",
                  row["opening_returns"],"/",row["opening_attempts"],"first returns")
            if a=="rapid":
                continue
            pairs = Counter((data[k,"rapid"]["won"],data[k,a]["won"]) for k in keys)
            def diff(exclude):
                ks = [k for k in keys if boot(k)!=exclude]
                return rate([data[k,a] for k in ks])-rate([data[k,"rapid"] for k in ks])
            check = [diff(b) for b in set(map(boot,keys))]
            paired.append(dict(group=name,arm=a,both_win=pairs[1,1],gain=pairs[0,1],loss=pairs[1,0],
                both_lose=pairs[0,0],unfinished=sum(n for pair,n in pairs.items() if None in pair),
                wins_per_min_delta=diff(None),
                leave_boot_out_min=min(check),leave_boot_out_max=max(check)))
    write(out,"summary.csv",table)
    write(out,"paired.csv",paired)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folders",type=Path,nargs="+")
    p.add_argument("--repeat",type=Path)
    p.add_argument("--out",type=Path,required=True)
    args = p.parse_args()
    data = load(args.folders)
    validate(data)
    if args.repeat:
        repeats = load([args.repeat])
        assert set(repeats)=={(k,a) for k in ("Fern-1","T1R","T1R-17","Leaf-3") for a in ARMS}
        for k,r in repeats.items():
            assert data[k]==r,(k,[f for f in r if r[f]!=data[k][f]])
        print("20 exact repeats across four starts")
    compare(data,args.out)

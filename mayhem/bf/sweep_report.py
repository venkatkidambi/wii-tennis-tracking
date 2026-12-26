"""Validate matched shots, then compare small direction/onset tables offline."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from mayhem.bf.direction import GRID
from mayhem.bf.report import rows, write, ROOT

RAPID = GRID[0]
# Routing sees only whether we initiated a toss and which Mii triggered first.
# A null setting on reception means routing by visual role, as on a rally.
PLANS = ("rapid","delay","direction","one","receive","roles","receive_roles")


def read(source,folders,joined=()):
    baseline = {r["key"]:r for r in rows(ROOT/"mayhem/bf/results/scatter-shots/worker0.jsonl")
                if r["seed"] is None}
    assert len(baseline)==32
    receptions = {r["key"]:r for p in source.glob("*/receptions.jsonl") for r in rows(p)}
    assert 12<=len(receptions)<=18
    baseline.update(receptions)
    data = defaultdict(dict)
    for folder in [*folders,*joined]:
        for f in sorted(folder.glob("worker*.jsonl")):
            for row in rows(f):
                key = row["key"]
                pair = row["signs"],row["delay"]
                if folder in joined:
                    assert key in receptions and pair in data[key]
                    if pair==RAPID:
                        assert data[key][pair]["starts"]!=baseline[key]["starts"]
                        print("Using full opening history for",key)
                else:
                    assert pair not in data[key]
                assert pair in GRID
                assert row["result"] in ("live_landing","opponent_reply","miss","fault")
                assert row["won"]==int(row["result"] in ("live_landing","opponent_reply"))
                data[key][pair] = row
    assert set(data)==set(baseline)
    for k,base in baseline.items():
        runs = data[k]
        assert set(runs)==set(GRID),k
        for field in ("starts","vis","result","events","outgoing"):
            if field in base:
                assert runs[RAPID][field]==base[field],(k,field)
        gate = base["starts"][0] if base["starts"] else None
        for arm,r in runs.items():
            assert gate==r["first"],(k,arm)
            if gate is None:
                assert not r["starts"] and r["won"]==0
            elif r["starts"]:
                assert r["starts"][0][0]>=gate[0]+arm[1]
    print(f"Verified {len(data)} Rapid comparisons and {len(data)*len(GRID)} first gates")
    return data,receptions


def role(runs):
    gate = runs[RAPID]["first"]
    return ("front","back")[gate[1]] if gate else "absent"


def boot(k):
    return k[:2] if k.startswith("T") else k.split("-")[0]


def choose(keys,data,recv,arms=GRID):
    # Return count, then receptions, then shorter delay and original sign order.
    def score(arm):
        wins = [k for k in keys if data[k][arm]["won"]]
        return len(wins),sum(k in recv for k in wins)
    return max(arms,key=score)


def fit(plan,keys,data,recv):
    if plan=="rapid":
        return dict(front=RAPID,back=RAPID,receive=None)
    special = plan in ("receive","receive_roles")
    reception = choose([k for k in keys if k in recv],data,recv) if special else None
    general = [k for k in keys if not special or k not in recv]
    if plan in ("roles","receive_roles"):
        front,back = [choose([k for k in general if role(data[k])==r],data,recv)
                      for r in ("front","back")]
    else:
        arms = [a for a in GRID if (plan!="delay" or a[0]=="+++") and (plan!="direction" or a[1]==0)]
        front = back = choose(general,data,recv,arms)
    return dict(front=front,back=back,receive=reception)


def apply(settings,k,data,recv):
    which = role(data[k])
    if which=="absent":
        return RAPID
    if k in recv and settings["receive"]:
        return settings["receive"]
    return settings[which]


def counts(picks,data,recv):
    result = Counter()
    for k,arm in picks.items():
        r = data[k][arm]
        result[r["result"]] += 1
        if r["won"]:
            result["receive" if k in recv else role(data[k])] += 1
        result["won"] += r["won"]
        result["gain"] += r["won"]>data[k][RAPID]["won"]
        result["loss"] += r["won"]<data[k][RAPID]["won"]
    return {k:result[k] for k in ("won","receive","front","back","miss","fault","gain","loss")}


def label(arm):
    return arm[0]+"/"+str(arm[1]) if arm else ""


def report(data,recv,out):
    table = [dict(signs=s,delay=d,**counts(dict.fromkeys(data,(s,d)),data,recv)) for s,d in GRID]
    write(out,"grid.csv",table)
    shots = []
    for k in sorted(data):
        runs = data[k]
        hits = [label(a) for a in GRID if runs[a]["won"]]
        shots.append(dict(key=k,boot=boot(k),reception=int(k in recv),role=role(runs),
                          rapid=runs[RAPID]["result"],wins=len(hits),winning_pairs=" ".join(hits)))
    write(out,"shots.csv",shots)
    print("First visual trigger",Counter("reception" if k in recv else role(d) for k,d in data.items()))
    comparison = []
    boots = sorted(set(map(boot,data)))
    for plan in PLANS:
        spec = fit(plan,data,data,recv)
        picks = {k:apply(spec,k,data,recv) for k in data}
        cross = {}
        for b in boots:
            model = fit(plan,[k for k in data if boot(k)!=b],data,recv)
            cross.update({k:apply(model,k,data,recv) for k in data if boot(k)==b})
        cv = counts(cross,data,recv)
        row = dict(plan=plan,rx=label(spec["receive"]),f=label(spec["front"]),b=label(spec["back"]),
                   **counts(picks,data,recv),cv=cv["won"],cv_receive=cv["receive"])
        print(plan,row["rx"],row["f"],row["b"],"returns",row["won"],"receive",row["receive"],"cross",cv["won"])
        comparison.append(row)
    oracle = {k:choose([k],data,recv) for k in data}
    comparison.append(dict(plan="oracle",rx="",f="",b="",**counts(oracle,data,recv),cv=None,cv_receive=None))
    write(out,"models.csv",comparison)
    # A gain confined to the fitted data does not justify another parameter.
    best = max(comparison[:-1],key=lambda r:(r["cv"],r["cv_receive"]))
    spec = fit(best["plan"],data,data,recv)
    print("Candidate",best["plan"],spec,"independent per-shot ceiling",comparison[-1]["won"])
    (out/"selection.json").write_text(json.dumps(spec,indent=2)+"\n")
    # Paired changes with the other two signs and delay held fixed.
    effects = []
    for group,keys in (("reception",set(recv)),("rally",set(data)-set(recv))):
        for axis in range(3):
            pairs = []
            for signs,d in GRID:
                if signs[axis]=="+":
                    flip = signs[:axis]+"-"+signs[axis+1:]
                    pairs.extend((data[k][signs,d],data[k][flip,d]) for k in keys)
            effects.append(dict(group=group,flip="XYZ"[axis],pairs=len(pairs),
                gained=sum(a["won"]<b["won"] for a,b in pairs),
                lost=sum(a["won"]>b["won"] for a,b in pairs),
                changed_result=sum(a["result"]!=b["result"] for a,b in pairs),
                changed_outgoing=sum(a["outgoing"]!=b["outgoing"] for a,b in pairs)))
    write(out,"axes.csv",effects)


def matches(source,selected,out):
    table = []
    for folder in (source,selected):
        for f in sorted(folder.glob("*/results.jsonl")):
            r = rows(f)[0]
            assert r["before"]==0 and r["number"]==1 and r["service"]=="dic"
            points = r["points"]
            serves = {next(p["vi"] for p in points if p["vi"]>t["live"]) for t in r["tosses"]}
            assert len(serves)==r["stats"]["serves"]
            own = [p["won"] for p in points if p["vi"] in serves]
            other = [p["won"] for p in points if p["vi"] not in serves]
            if folder==source:
                trials = rows(f.parent/"receptions.jsonl")
                opening = [v["result"] for v in trials]
            else:
                opening = [p["reception"] for p in points if p["vi"] not in serves]
            assert len(opening)==len(other) and all(opening)
            table.append(dict(policy=r["swing"],profile=r["name"],skill=r["after"],
                frames=r["frames"],skill_per_game_min=r["after"]*59.94*60/r["frames"],
                won=r["won"],shutout=int(r["won"] and len(points)==8 and all(p["won"] for p in points)),
                games_won=sum(r["games"]),games=len(r["games"]),points_won=sum(own+other),points=len(points),
                serve_won=sum(own),serves=len(own),fast=r["stats"]["fast"],
                receive_won=sum(other),received=len(other),
                first_returns=sum(x in ("opponent_reply","live_landing") for x in opening)))
    assert len(table)==6
    write(out,"progress.csv",table)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("folders",nargs="+",type=Path)
    p.add_argument("--join",action="append",default=[],type=Path)
    p.add_argument("--selected",type=Path)
    p.add_argument("--out",required=True,type=Path)
    args = p.parse_args()
    report(*read(args.source,args.folders,args.join),args.out)
    if args.selected:
        matches(args.source,args.selected,args.out)

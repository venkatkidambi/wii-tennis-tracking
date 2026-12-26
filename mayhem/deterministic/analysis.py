"""Offline only. Check matching and score the registered deterministic experiments."""
import argparse
import csv
import json
from collections import Counter
from math import ceil,dist
from pathlib import Path
from statistics import median
from mayhem.bf.native_report import EV, HZ, OK, group, load
from mayhem.deterministic.motion import BASE, SETTINGS, HYBRIDS, BREAKERS
from mayhem.deterministic.run import HERE, cases

DEST = HERE/"results"


def archived():
    return load([EV/"native"/s for s in ("main","resumed","final")])


def data(stage,folders):
    found = {}
    expected = {(j["key"],a) for j in cases(stage) for a in j["arms"]}
    for folder in folders:
        for f in sorted(folder.glob("worker*.jsonl")):
            for r in map(json.loads,f.read_text().splitlines()):
                k = r["key"],r["arm"]
                assert k in expected and k not in found,k
                found[k] = r
    assert set(found)==expected,expected-set(found)
    return found


def table(name,rows):
    with (DEST/(name+".csv")).open("w",newline="") as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def freeze(name,items):
    p = DEST/(name+".json")
    if p.exists():
        assert json.loads(p.read_text())==items
    else:
        p.write_text(json.dumps(items,indent=2)+"\n")


def screen(rows,old):
    by = []
    for (key,arm),r in rows.items():
        ref = old[key,"diagonal"]
        assert r["first"]==ref["first"] and r["live"]==ref["live"],(key,arm)
        if arm==BASE:
            assert all(r[k]==ref[k] for k in ("outgoing","result")) and r["vis"]==ref["first_vis"]
    for a in SETTINGS:
        sub = [r for (k,b),r in rows.items() if a==b]
        by.append(dict(arm=a,valid=sum(r["result"] in OK for r in sub),
                       receive=sum(r["result"] in OK and group(r["key"])=="receive" for r in sub),
                       faults=sum(r["result"]=="fault" for r in sub),
                       changes=sum(r["outgoing"]!=rows[r["key"],BASE]["outgoing"] for r in sub)))
    by.sort(key=lambda r:(-r["valid"],-r["receive"],r["faults"]))
    table("screen",by)
    print(*by,sep="\n")
    # Advance two distinct response patterns besides the reference.
    def signature(a):
        return str([(rows[k,a]["result"],rows[k,a]["outgoing"]) for k in sorted(set(k for k,b in rows))])
    seen = {signature(BASE)}
    finalists = []
    for r in by:
        sig = signature(r["arm"])
        if sig not in seen:
            seen.add(sig)
            finalists.append(r["arm"])
            if len(finalists)==2:
                break
    print("Advance",finalists)
    freeze("screen",finalists)


def serves(rows,old):
    from mayhem.deterministic.service import SERVES
    for (k,a),r in rows.items():
        if a=="reference":
            ref = old[k,"diagonal"]
            assert r["delay"]==ref["delay"] and r["origin"]==ref["entry"][3:] and r["speed"]==ref["speed"]
            assert (r["result"]=="unreturned")==bool(ref["won"] and not ref["stats"]["incoming"])
        if "speed" in r:
            assert dist(r["origin"],r["xyz3"])/3==r["speed"]
    summary = []
    for a in SERVES:
        sub = [r for (k,b),r in sorted(rows.items()) if a==b]
        speed = [r["speed"] for r in sub if "speed" in r]
        summary.append(dict(arm=a,actual="/".join(str(r.get("delay","-")) for r in sub),
                            min_speed=round(min(speed),5) if speed else None,fast=sum(v>6 for v in speed),
                            left=sum(r["result"]=="unreturned" and r["key"][-1]=="L" for r in sub),
                            right=sum(r["result"]=="unreturned" and r["key"][-1]=="R" for r in sub),
                            replies=sum(r["result"]=="reply" for r in sub)))
    table("serve",summary)
    print(*summary,sep="\n")


def main():
    import sys
    stage = sys.argv[1]
    rows = data(stage,[Path(p) for p in sys.argv[2:]])
    old = archived()
    if stage=="screen":
        screen(rows,old)
    elif stage=="serve":
        serves(rows,old)
    else:
        points(stage,rows,old)


def latency(v):
    return round(median(v)/HZ,2),round(sorted(v)[ceil(.95*len(v))-1]/HZ,2)


def point_summary(a,sub):
    won = sum(r["won"]==1 for r in sub)
    lost = sum(r["won"]==0 for r in sub)
    v = [r["vis"] for r in sub]
    m,p = latency(v)
    s = Counter()
    groups = Counter()
    for r in sub:
        s.update(r["stats"])
        groups[group(r["key"])] += r["won"]==1
    return dict(arm=a,n=len(sub),wins=won,losses=lost,caps=len(sub)-won-lost,**dict(
                (g,groups[g]) for g in ("serve","receive","rally")),
                opening=sum(r["result"] in OK and group(r["key"])!="serve" for r in sub),
                returns=s["returns"],incoming=s["incoming"],faults=s["fault"],fields=sum(v),
                median_s=m,p95_s=p,net_min=round((won-lost)*60*HZ/sum(v),4),
                win_min=round(won*60*HZ/sum(v),4),commands=s["gate"],animations=s["animation0"]+s["animation1"])


def points(stage,rows,old):
    keys = sorted({k for k,a in rows})
    for (k,a),r in rows.items():
        ref = old[k,"diagonal"]
        for field in ("before","live","entry","first","delay","speed"):
            assert r.get(field)==ref.get(field),(k,a,field)
        s = Counter(r["stats"])
        assert not s["pre_motion"] and s["gate"]==s["front"]+s["back"]==r["native"]+r["direct"]
        if r["won"] is None:
            assert r["vis"]==18000
        else:
            assert s["incoming"]==s["returns"]+s["miss"]+s["fault"]+s["opponent_error"]
        if a==BASE:
            for field in ("won","after","vis","stats","starts","trace","events","outgoing","result"):
                assert r[field]==ref[field],(k,field)
        if a in HYBRIDS:
            for field in ("result","starts","outgoing","events"):
                if group(k)!="serve":
                    assert r[field]==old[k,"rapid"][field],(k,a,field)
    arms = sorted({a for k,a in rows})
    totals = [point_summary(a,[rows[k,a] for k in keys]) for a in arms]
    totals.append(point_summary("archived_rapid",[old[k,"rapid"] for k in keys]))
    totals.sort(key=lambda r:(-r["net_min"],-r["wins"],r["fields"]))
    table(stage,totals)
    print((DEST/(stage+".csv")).read_text())
    if stage=="dev":
        base = next(r for r in totals if r["arm"]==BASE)
        finalists = [BASE]
        for group_arms in (HYBRIDS,BREAKERS,tuple(SETTINGS)):
            finalists.append(next(r["arm"] for r in totals if r["arm"] in group_arms and r["arm"]!=BASE))
        # Preselect the live challenger before separate-boot scoring.
        contender = next((r["arm"] for r in totals if r["arm"] in finalists[1:] and
                          r["wins"]>=base["wins"] and not r["caps"]),finalists[1])
        freeze("finalists",finalists)
        freeze("challenger",contender)
        print("Comparison",finalists,"live challenger",contender)


if __name__=="__main__":
    main()

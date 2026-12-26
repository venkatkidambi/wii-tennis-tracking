"""Paired scoring by assignment, never conditioning on a variant's success."""
from collections import Counter
import csv
import json
from math import ceil
from pathlib import Path
from statistics import median
import sys
from mayhem.bf.native_report import HZ,OK
from mayhem.returns.design import arms,records,validation
from mayhem.returns.motion import BASE,CONTROL,RECEIVE,LATE
from mayhem.returns.run import RESULTS,ROOT,screen,freeze


def save(name,rows):
    with (RESULTS/(name+".csv")).open("w",newline="") as f:
        w = csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def read(jobs,folders):
    expected = {(j["key"],a) for j in jobs for a in j["arms"]}
    d = {}
    for folder in folders:
        src = json.loads((folder/"sources.json").read_text())
        assert src==freeze(src)
        for file in folder.glob("worker*.jsonl"):
            for r in map(json.loads,file.read_text().splitlines()):
                pair = r["key"],r["arm"]
                assert pair in expected and pair not in d
                d[pair] = r
                s = Counter(r["stats"])
                assert not s["pre_motion"] and s["gate"]==s["front"]+s["back"]
                if r["won"] is None:
                    assert r["vis"]==18000
                else:
                    assert s["incoming"]==s["returns"]+s["fault"]+s["miss"]+s["opponent_error"]
    assert expected==set(d),expected-set(d)
    for j in jobs:
        k = j["key"]
        base = d[k,CONTROL]
        for a in j["arms"]:
            r = d[k,a]
            for f in ("live","before","entry","first","speed","delay"):
                assert base.get(f)==r.get(f),(k,a,f)
            if a.startswith("late-") or a==BASE:
                for f in ("result","outgoing","fifth","starts","events"):
                    assert base[f]==r[f],(k,a,f)
                if base["fifth"] is None:
                    assert (base["won"],base["vis"])==(r["won"],r["vis"])
    return d


def summarize(d,kind,keys,variants):
    rows = []
    for a in variants:
        sub = [d[k,a] for k in keys]
        pairs = Counter((r["won"],d[r["key"],CONTROL]["won"]) for r in sub)
        # Time from the first command at approach five where it exists,
        # otherwise use full point time for receptions.
        v = [r["vis"]-(r["fifth"] if kind=="late" else 0) for r in sub]
        rows.append(dict(group=kind,arm=a,n=len(keys),wins=sum(r["won"]==1 for r in sub),
            gained=pairs[1,0],lost=pairs[0,1],timeouts=sum(r["won"] is None for r in sub),
            opening=sum(r["result"] in OK for r in sub) if kind=="rx" else "",
            fields=sum(v),median_s=round(median(v)/HZ,2),p95_s=round(sorted(v)[ceil(.95*len(v))-1]/HZ,2),
            faults=sum(r["stats"].get("fault",0) for r in sub)))
    return rows


def details(stage,d):
    save(stage+"-points",[dict(key=k,arm=a,live=r["live"],group=r["kind"],first=r["first"],
        result=r["result"],fifth=r["fifth"],used=r["used"],approaches=r["approaches"],
        won=r["won"],fields=r["vis"],commands=r["stats"]["gate"],
        incoming=r["stats"]["incoming"],returns=r["stats"].get("returns",0),
        faults=r["stats"].get("fault",0),score=r["after"]) for (k,a),r in sorted(d.items())])


def select(folders):
    jobs = screen()
    d = read(jobs,folders)
    with (ROOT/"mayhem/deterministic/results/points.csv").open() as f:
        for x in csv.DictReader(f):
            if x["arm"] in (CONTROL,BASE) and (x["key"],x["arm"]) in d:
                r = d[x["key"],x["arm"]]
                for k,fld in (("vis","fields"),("won","won"),("approaches","approaches")):
                    assert r[k]==int(x[fld])
    result,selection = [],{}
    for group,opts in (("rx",RECEIVE),("late",LATE)):
        keys = [j["key"] for j in jobs if j["kind"]==group]
        trials = summarize(d,group,keys,[CONTROL,BASE]+[group+"-"+o for o in opts])
        result.extend(trials)
        # One challenger per family. Minimize failed receptions and duration
        # among equally successful arms. Never score a fast loss as a win.
        rank = lambda r:(r["wins"],-r["timeouts"],r["opening"],-r["fields"])
        selection[group] = max(trials[2:],key=rank)["arm"]
    save("screen",result)
    details("screen",d)
    p = RESULTS/"selection.json"
    if p.exists():
        assert json.loads(p.read_text())==selection
    else:
        p.write_text(json.dumps(selection,indent=2)+"\n")
    print((RESULTS/"screen.csv").read_text(),selection)


def compare(source,folders):
    src = records(source)
    jobs = validation(source)
    d = read(jobs,folders)
    rx,late,both = arms()
    matched = []
    for k,r in src.items():
        b = d[k,CONTROL]
        mismatch = [field for field in ("live","entry","won","vis","approaches","fifth")
                    if b[field]!=r[field]]
        if b["stats"]["gate"]!=r["native"]:
            mismatch.append("commands")
        if not r["served"] and b["result"]!=r["opening"]:
            mismatch.append("opening")
        matched.append(dict(key=k,rx=int(r["rx"]),late=int(r["late"]),served=int(r["served"]),
                            exact=int(not mismatch),mismatch=" ".join(mismatch),
                            source_win=r["won"],source_vis=r["vis"],replay_win=b["won"],replay_vis=b["vis"]))
    save("restores",matched)
    details("check",d)
    print("Source outcome / timing / gate checks",sum(r["exact"] for r in matched),"/",len(matched))
    table = []
    paired = []
    for kind,candidates in (("rx",list(dict.fromkeys([CONTROL,BASE,rx,both,"rx-r10"]))),("late",[CONTROL,BASE,late])):
        keys = [k for k,r in src.items() if r[kind] and (kind=="rx" or d[k,CONTROL]["fifth"] is not None)]
        if not keys:
            continue
        for block in ["all","exact","Fern","Leaf","Moss"]:
            if block=="exact":
                subset = [r["key"] for r in matched if r["exact"] and r["key"] in keys]
            else:
                subset = [k for k in keys if block=="all" or k.startswith(block+"-")]
            if not subset:
                continue
            rows = summarize(d,kind,subset,candidates)
            for r in rows:
                table.append(dict(source=block,**r))
        for k in keys:
            for a in candidates[1:]:
                r,b = d[k,a],d[k,CONTROL]
                paired.append(dict(group=kind,key=k,arm=a,cycle_win=b["won"],arm_win=r["won"],
                    delta_fields=r["vis"]-b["vis"],cycle_open=b["result"],arm_open=r["result"]))
    save("check",table)
    save("pairs",paired)
    print(*[r for r in table if r["source"]=="all"],sep="\n")


if __name__=="__main__":
    action,*paths = sys.argv[1:]
    folders = [Path(p).resolve() for p in paths]
    if action=="screen":
        select(folders)
    elif action=="check":
        compare(folders[0],folders[1:])
    else:
        raise ValueError(action)

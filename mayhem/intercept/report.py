"""Offline checks and matched point outcomes. No policy code imports this."""
from collections import Counter
from itertools import combinations
from math import dist
from statistics import median

from mayhem.bf.native_report import EV, HZ, OK, group, load
from mayhem.intercept.experiment import DEV, RESULT, average, read, write

MODES = ("rapid","diagonal","short","timed","adaptive")


def summarize(name,arm,rows):
    c = Counter()
    for r in rows:
        c.update(r["stats"])
    wins = sum(r["won"]==1 for r in rows)
    losses = sum(r["won"]==0 for r in rows)
    seconds = sum(r["vis"] for r in rows)/HZ
    starts = [r for r in rows if group(r["key"])!="serve"]
    cmds = sum(len(r["decisions"]) for r in rows if "decisions" in r)
    calls = sum(r["polls"] for r in rows)
    sources = Counter(a[4][0] if a[4] else "fallback" for r in rows for a in r.get("decisions",()))
    return dict(group=name,arm=arm,n=len(rows),wins=wins,losses=losses,unfinished=len(rows)-wins-losses,
                wins_min=round(60*wins/seconds,3),net_min=round(60*(wins-losses)/seconds,3),
                median_sec=round(median(r["vis"]/HZ for r in rows),3),
                attempts=len(starts),opening=sum(r["result"] in OK for r in starts),
                incoming=c["incoming"],returns=c["returns"],fault=c["fault"],miss=c["miss"],
                opponent_error=c["opponent_error"],commands=c["gate"],bursts=c["bursts"],
                commands_incoming=round(c["gate"]/c["incoming"],3) if c["incoming"] else None,
                bursts_incoming=round(c["bursts"]/c["incoming"],3) if c["incoming"] else None,
                anim_front=c["animation0"],anim_back=c["animation1"],
                first_speed=average([dist(*r["outgoing"]) for r in starts if len(r["outgoing"])==2]),
                xz=sources["xz"],uv=sources["uv"],fallback=sources["fallback"],decisions=cmds,
                lead_delays=sum(d[3]>0 for r in rows for d in r.get("decisions",())),
                skipped=sum(r.get("skipped",0) for r in rows),
                added_us=round(sum(r["ns"] for r in rows)/calls/1000,2) if "ns" in rows[0] else None)


def evaluate(stage,rows):
    if stage=="repeat":
        originals = {(r["key"],r["arm"]):r for r in read([RESULT/"points.jsonl.gz"])}
        for r in rows:
            match = originals[r["key"],r["arm"]]
            for field in set(r)|set(match):
                if field!="ns":
                    assert r[field]==match[field],(r["key"],r["arm"],field)
        print(len(rows),"fresh-process repeats identical except runtime")
        return
    folder = EV/"native"
    data = load([folder/d for d in ("main","resumed","final")])
    keys = sorted({r["key"] for r in rows})
    for r in rows:
        k,arm = r["key"],r["arm"]
        base = data[k,"rapid"]
        for field in ("before","entry","live","speed","delay"):
            assert r.get(field)==base.get(field),(k,arm,field)
        assert r["visual"]==base["first"],(k,arm,r["visual"],base["first"])
        if group(k)=="serve":
            assert r["speed"]>6
        c = Counter(r["stats"])
        assert c["adc_diff"]==c["clip_axes"]==c["release"]==0
        assert c["gate"]<=r["eligible"] and c["gate"]==c["front"]+c["back"]
        if r["won"] is not None:
            assert c["incoming"]==c["returns"]+c["fault"]+c["miss"]+c["opponent_error"]
        else:
            assert r["vis"]==18000
        data[k,arm] = r
    table,paired,points = [],[],[]
    for name,selected in [("all",keys),("development",[k for k in keys if k.startswith(DEV)]),
                          ("check",[k for k in keys if not k.startswith(DEV)])]+[
                          (g,[k for k in keys if group(k)==g]) for g in ("receive","serve","rally")]:
        for arm in MODES:
            line = summarize(name,arm,[data[k,arm] for k in selected])
            table.append(line)
            if name in ("all","check"):
                print(name,arm,*(line[a] for a in ("wins","losses","unfinished","opening","attempts",
                                                  "commands_incoming","net_min","xz","uv","fallback")))
        for ref,arm in combinations(MODES,2):
            c = Counter((data[k,ref]["won"],data[k,arm]["won"]) for k in selected)
            paired.append(dict(group=name,reference=ref,arm=arm,gain=c[0,1],loss=c[1,0],
                               both_win=c[1,1],both_lose=c[0,0],unfinished=sum(v for k,v in c.items() if None in k)))
    for k in keys:
        for arm in MODES:
            r = data[k,arm]
            c = Counter(r["stats"])
            points.append(dict(key=k,group=group(k),split="development" if k.startswith(DEV) else "check",
                               arm=arm,won=r["won"],fields=r["vis"],opening=r["result"],
                               incoming=c["incoming"],returns=c["returns"],fault=c["fault"],miss=c["miss"],
                               commands=c["gate"],bursts=c["bursts"],animations_front=c["animation0"],
                               animations_back=c["animation1"],first_speed=average([dist(*r["outgoing"])])
                               if len(r["outgoing"])==2 else None))
    write(RESULT/"points.csv",points)
    write(RESULT/"paired.csv",paired)
    write(RESULT/"summary.csv",table)

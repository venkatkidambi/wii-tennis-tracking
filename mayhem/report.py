"""Offline audit and tables. Only this analysis interprets player motion codes and ball flight."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import json
from math import hypot
from pathlib import Path
from statistics import mean, median

from mayhem.plan import STAGES, jobs

HERE = Path(__file__).resolve().parent
PLAYERS = {0x91c21880:"front",0x91c3c600:"back"}


def intervals(changes,code=11):
    """Maximal intervals of paired player entries. None marks a censored end."""
    spans = []
    active = False
    for t,ids in changes:
        assert ids.count(code)<=1 and ids.count(code+1)<=1
        if code==11:
            assert (11 in ids)==(12 in ids)
        # ID 8 can appear a VI before 9. Count the first complete pair.
        now = code in ids and code+1 in ids
        if now and not active:
            spans.append([t,None])
        if active and not now:
            spans[-1][1] = t
        active = now
    return spans


def measure(row):
    shape,delay,*args = row["cmd"]
    spans = [intervals(history) for history in row["clips"]]
    assert all(t>delay for seq in spans for t,_ in seq)
    n = row["n"]
    length = {"neutral":0,"fixed":12}.get(shape)
    if length is None:
        length = args[0]+12 if shape=="pair" else args[-1]
    assert 0<n<=210 and row["issued"]==max(0,min(n-delay,length))
    assert row["reward"]== (1 if row["reason"] in ("live_landing","opponent_reply") else -1)
    assert row["reason"] in ("miss","fault","timeout","opponent_reply","live_landing")
    flight = row["flight"]
    role = PLAYERS[row["hit"]] if row["hit"] else ""
    v = None
    if len(flight)>=2:
        a,b = flight[:2]
        assert b[0]==a[0]+1
        v = [x-y for x,y in zip(b[1:],a[1:])]
    assert bool(role)==bool(flight)
    # Check the independent hitter transition against the second pair of IDs.
    cues = [(player,a) for player,c in zip(PLAYERS.values(),row["clips"])
            for a,_ in intervals(c,8)]
    if role:
        assert spans[1 if role=="back" else 0], "contact with no swing animation"
        assert len(cues)==1 and cues[0][0]==role
    else:
        assert not cues
    return dict(key=row["key"],vi=row["vi"],vis=n,issued=row["issued"],duration=length,
                clipped=row["clipped"],rails=row["rails"],adc_errors=row["adc_errors"],
                front=spans[0],back=spans[1],hitter=role,contact=flight[0][0] if role else "",
                cue_lead=flight[0][0]-cues[0][1] if role else "",
                vx=v[0] if v else "",vy=v[1] if v else "",vz=v[2] if v else "",
                speed=hypot(*v) if v else "",result=row["reason"],success=int(row["reward"]==1))


def summary(rows):
    times = [[a for side in ("front","back") for a,b in r[side]] for r in rows]
    starts = [min(t) for t in times if t]
    lengths = [b-a for r in rows for side in ("front","back") for a,b in r[side] if b is not None]
    fields = ("issued","clipped","rails","vis","adc_errors")
    return dict(trials=len(rows),started=sum(bool(r["issued"]) for r in rows),
                recognized=len(starts),front=sum(len(r["front"]) for r in rows),
                back=sum(len(r["back"]) for r in rows),
                second=sum(max(len(r["front"]),len(r["back"]))>=2 for r in rows),
                truncated=sum(0<r["issued"]<r["duration"] for r in rows),
                median_onset=median(starts) if starts else "",complete_spans=len(lengths),
                median_span=median(lengths) if lengths else "",
                hits=sum(bool(r["hitter"]) for r in rows),returns=sum(r["success"] for r in rows),
                front_hits=sum(r["hitter"]=="front" for r in rows),
                back_hits=sum(r["hitter"]=="back" for r in rows),
                faults=sum(r["result"]=="fault" for r in rows),
                misses=sum(r["result"]=="miss" for r in rows),
                timeouts=sum(r["result"]=="timeout" for r in rows),
                velocities=sum(r["speed"]!="" for r in rows),
                **{k:sum(r[k] for r in rows) for k in fields},
                **{k:round(mean(r[k] for r in rows if r[k]!=""),5)
                   if any(r[k]!="" for r in rows) else "" for k in ("vx","vy","vz","speed")})


def save(folder,name,rows):
    with (folder/name).open("w",newline="") as f:
        table = csv.DictWriter(f,rows[0],lineterminator="\n")
        table.writeheader()
        table.writerows(rows)


def audit(source,out=None):
    details,table = [],[]
    comparison = {}
    seen = {}
    repeated = 0
    for stage in STAGES:
        with gzip.open(source/(stage+".jsonl.gz"),"rt") as f:
            raw = [json.loads(line) for line in f]
        assert Counter((r["key"],tuple(r["cmd"])) for r in raw)==Counter(jobs(stage))
        grouped = defaultdict(list)
        for r in sorted(raw,key=lambda r:(r["key"],r["cmd"])):
            cmd = tuple(r["cmd"])
            k = r["key"],cmd
            if k in seen:
                assert seen[k]==r, f"nonrepeatable: {k}"
                repeated += 1
            seen[k] = r
            m = measure(r)
            if not grouped[cmd] or grouped[cmd][-1]["key"]!=m["key"]:
                grouped[cmd].append(m)
            details.append(dict(stage=stage,command=" ".join(map(str,cmd)),**m))
        for cmd,rows in grouped.items():
            table.append(dict(stage=stage,command=" ".join(map(str,cmd)),**summary(rows)))
        if stage=="comparison":
            comparison = grouped
        print(stage,len(raw),"trials,",sum(r["n"] for r in raw),"VIs,",
              sum(r["adc_errors"] for r in raw),"report mismatches")
    controls = comparison["neutral",0]
    assert not any(r["front"] or r["back"] or r["hitter"] for r in controls)
    with (HERE.parent/"rl3/results/trajectories.csv").open() as f:
        old = {r["key"]:r["fixed_outcomes"] for r in csv.DictReader(f) if r["split"]=="train"}
    assert {r["key"]:r["result"] for r in comparison["fixed",60]}==old
    print(repeated,"exact repeats,",len(controls),"neutral controls and original fixed outcomes verified")
    print("Contact lead in VIs",dict(Counter(r["cue_lead"] for r in details if r["hitter"])))
    print("Verified VIs",sum(r["vis"] for r in details))
    for name in ("fixed","sine","triangle","pulse"):
        for duration in ([12] if name=="fixed" else [12,96]):
            group = [r for cmd,rs in comparison.items() if cmd[0]==name and
                     (name=="fixed" or cmd[-1]==duration) for r in rs]
            stats = summary(group)
            table.append(dict(stage="pooled",command=f"{name} {duration}",**stats))
            print(name,duration,*(f"{k}={stats[k]}" for k in
                  ("trials","recognized","hits","returns","faults","misses","speed")))
    if out:
        out.mkdir(exist_ok=True,parents=True)
        save(out,"summary.csv",table)
        save(out,"trials.csv",details)
    return details,table


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source",nargs="?",type=Path,default=HERE/"results")
    cli.add_argument("--out",type=Path,help="regenerate CSVs in this directory")
    args = cli.parse_args()
    audit(args.source,args.out)

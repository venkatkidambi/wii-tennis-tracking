"""Controlled schedules and summaries. Runs outside Dolphin."""
from collections import Counter, defaultdict
from itertools import product
import csv
import gzip
import json
from math import dist
from pathlib import Path
from statistics import mean

from mayhem.intercept.motion import DIRECTIONS
from mayhem.intercept.run import DEV, HERE, PROBE, cases
from mayhem.bf.native_report import OK, group

RESULT = HERE/"results"
EXCLUDED = "T2R-20"  # Already scored in the earlier matched experiment.


def design(stage,jobs):
    if stage in ("timing","reopen"):
        choice = json.loads((RESULT/"wave.json").read_text())
        keys = [k for k in jobs if k.startswith(DEV) and group(k)!="serve" and k!=EXCLUDED]
        if stage=="reopen":
            return keys,[["-+","alternate",n,0] for n in (6,120)]
        return keys,[[d,choice["shape"],choice["length"],t] for d,t in product(DIRECTIONS,range(3))]
    if stage in ("points","repeat"):
        return (PROBE+["T1R"] if stage=="repeat" else [k for k in jobs if k!=EXCLUDED]),["short","timed","adaptive"]
    raise ValueError(stage)


def write(path,rows):
    with path.open("w") as f:
        w = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def read(folders):
    for folder in folders:
        if folder.suffix==".gz":
            with gzip.open(folder,"rt") as f:
                yield from map(json.loads,f)
        else:
            for path in sorted(folder.glob("worker*.jsonl")):
                with path.open() as f:
                    yield from map(json.loads,f)


def collect(stage,folders):
    expected = {(j["key"],json.dumps(a)) for j in cases(stage) for a in j["arms"]}
    records = list(read(folders))
    for r in records:
        expected.remove((r["key"],json.dumps(r["arm"])))
    if expected:
        raise ValueError(f"{len(expected)} missing trials")
    return records


def archive(stage,records):
    # Deterministic order, independent of the worker that executed a task.
    raw = "".join(json.dumps(r,separators=(",",":"),allow_nan=False)+"\n"
                  for r in sorted(records,key=lambda r:(r["key"],r["arm"])))
    (RESULT/(stage+".jsonl.gz")).write_bytes(gzip.compress(raw.encode(),mtime=0))


def average(xs):
    return round(mean(xs),4) if xs else None


def shots(rows):
    speed = [dist(*r["outgoing"]) for r in rows if len(r["outgoing"])==2]
    bounces = [r["bounce"] for r in rows if r["bounce"]]
    return dict(n=len(rows),returns=sum(r["result"] in OK for r in rows),
                faults=sum(r["result"]=="fault" for r in rows),
                misses=sum(r["result"]=="miss" for r in rows),
                commands=sum(len(r["starts"]) for r in rows),
                animated=sum(any(r["events"]) for r in rows),
                contact=len(speed),speed=average(speed),bounces=len(bounces),
                bounce_x=average([q[0] for q in bounces]),bounce_z=average([q[2] for q in bounces]))


def check_shots(stage,records):
    gates = {}
    groups = defaultdict(list)
    for r in records:
        assert r["result"] in (*OK,"fault","miss")
        assert gates.setdefault(r["key"],r["first"])==r["first"]
        assert all(n<=r["arm"][2] for n in Counter(s[1] for s in r["starts"]).values())
        groups[tuple(r["arm"])].append(r)
    table = [dict(direction=d,shape=s,length=n,wait=t,**shots(rows))
             for (d,s,n,t),rows in sorted(groups.items())]
    write(RESULT/(stage+".csv"),table)
    print(stage,len(records),"trials",shots(records))


def grid(records):
    check_shots("grid",records)
    # Hold the envelope and duration fixed across all four directions. Break
    # ties with the shortest maximum command, then fewer faults.
    groups = defaultdict(list)
    for r in records:
        groups[tuple(r["arm"][1:3])].append(r)
    table = [dict(shape=s,length=n,**shots(rows)) for (s,n),rows in sorted(groups.items())]
    write(RESULT/"length.csv",table)
    best = min(table,key=lambda r:(-r["returns"],r["length"],r["faults"],r["shape"]))
    print("Envelope selection",best)
    (RESULT/"wave.json").write_text(json.dumps({k:best[k] for k in ("shape","length")})+"\n")


if __name__=="__main__":
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=["grid","timing","points","repeat","reopen"])
    p.add_argument("sources",type=Path,nargs="+")
    args = p.parse_args()
    rows = collect(args.stage,args.sources)
    if args.stage=="grid":
        grid(rows)
    elif args.stage=="timing":
        from mayhem.intercept.select import select
        check_shots(args.stage,rows)
        select(rows)
    elif args.stage=="reopen":
        short = [r for r in read([RESULT/"timing.jsonl.gz"]) if r["arm"]==["-+","alternate",6,0]]
        gates = {r["key"]:r["first"] for r in short}
        assert all(gates[r["key"]]==r["first"] for r in rows)
        table = [dict(mode="once",**shots(short))]
        for n in (6,120):
            table.append(dict(mode=f"reopen{n}",**shots([r for r in rows if r["arm"][2]==n])))
        write(RESULT/"reopen.csv",table)
        print(table)
    else:
        from mayhem.intercept.report import evaluate
        evaluate(args.stage,rows)
    if all(f.is_dir() for f in args.sources):
        archive(args.stage,rows)

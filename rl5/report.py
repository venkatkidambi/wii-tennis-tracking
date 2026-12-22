"""Audit the archived numerical trials, produce paired estimates and failure diagnostics."""
import argparse
from collections import Counter
import csv
import gzip
from itertools import groupby
import json
from pathlib import Path
from statistics import median,quantiles

from rl3.controllers import SPAN
from rl5.audit import audit, collect
from rl5.intervals import METHODS, paired
from rl5.plots import timing, decisions, runs


def ranges(starts):
    return " ".join(str(a) if a==b else f"{a}-{b}" for a,b in runs(starts))


def table(folder,name,rows):
    with (folder/(name+".csv")).open("w",newline="") as f:
        w = csv.DictWriter(f,rows[0].keys(),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def dqn_case(s):
    d = s.delays["dqn"][0]
    if not s.hits:
        return "unreturnable"
    if d<0:
        return "no_swing"
    if d in s.hits:
        return s.contacts[d]
    if d<s.hits[0]:
        return "early"
    if d>s.hits[-1]:
        return "late"
    return "gap"


def result(s):
    r = dict(key=s.key,boot=s.boot,side=s.side,gate=s.gate,legal_delays=s.L,
             front=ranges(s.windows["front"]),back=ranges(s.windows["back"]),
             successful_delays=len(s.hits),oracle=int(bool(s.hits)),dqn_case=dqn_case(s),
             uniform_successes_in_span=sum(t<SPAN for t in s.hits))
    for method,dd in s.delays.items():
        r[method+"_delay"] = " ".join(map(str,dd))
        r[method+"_wins"] = sum(s.wins[method])
        r[method+"_contacts"] = " ".join(s.contacts.get(d,"none") for d in dd)
        r[method+"_reasons"] = " ".join(s.grid[d]["reason"] for d in dd)
    return r


def diagnostic(s):
    d = s.delays["dqn"][0]
    t = d if d>=0 else s.L-1
    at = s.q[t]
    previous = [s.q[i].margin for i in range(t)]
    nearest = min(s.hits,key=lambda a:abs(a-t)) if s.hits else None
    passed = [a for a in s.hits if a<t]
    future = [a for a in s.hits if a>t]
    row = dict(key=s.key,category=dqn_case(s),delay=d,reason=s.grid[d]["reason"],
               contact=s.contacts.get(d,"none"),probe_age=t,source=at.source,
               kinematic=int(at.x[11]),u_px=round(640*at.x[0],2),v_px=round(456*at.x[1],2),
               size_px=round(640*at.x[2],2),dv_s=round(at.x[4],3),
               Q_wait=round(at.wait,6),Q_swing=round(at.swing,6),margin=round(at.margin,6),
               prior_max=round(max(previous),6) if previous else "",
               nearest_success=nearest if nearest is not None else "",
               delay_minus_nearest=d-nearest if d>=0 and nearest is not None else "",
               earlier_wins=len(passed),later_wins=len(future),
               earlier_best_margin=round(max(s.q[i].margin for i in passed),6) if passed else "",
               earlier_invalid=sum(not s.q[i].x[11] for i in passed))
    return row


def trace(s):
    d = s.delays["dqn"][0]
    last = s.L-1 if d<0 else d
    near = min(s.hits,key=lambda a:abs(a-last)) if s.hits else None
    for t,q in enumerate(s.q):
        if abs(t-last)>3 and (near is None or abs(t-near)>2):
            continue
        x = q.x
        yield dict(key=s.key,age=t,actual=int(t<=last),swing=int(t==d),
            oracle_player=s.contacts[t] if t in s.hits else "",source=q.source,
            valid=int(x[11]),u_px=round(x[0]*640,2),v_px=round(x[1]*456,2),
            diameter_px=round(x[2]*640,2),du_s=round(x[3],4),dv_s=round(x[4],4),
            dd_s=round(x[5],4),ddu_s2=round(x[6],4),ddv_s2=round(x[7],4),
            Q_wait=round(q.wait,6),Q_swing=round(q.swing,6),margin=round(q.margin,6))


def groups(shots):
    fields = {"boot":lambda s:s.boot,"side":lambda s:s.side,"gate":lambda s:s.gate,
              "opportunity":lambda s:"+".join(k for k,h in s.windows.items() if h) or "none"}
    for name,attr in fields.items():
        for k,group in groupby(sorted(shots,key=attr),attr):
            ss = list(group)
            wins = {m:sum(sum(s.wins[m]) for s in ss) for m in METHODS}
            yield dict(group=name,value=k,cases=len(ss),**wins,random_trials=len(ss)*4,
                       dqn_front=sum(dqn_case(s)=="front" for s in ss),
                       dqn_back=sum(dqn_case(s)=="back" for s in ss))


def timings(shots):
    for m in METHODS[:-1]:
        trials = [(s,d) for s in shots for d in s.delays[m]]
        starts = [d for s,d in trials if d>=0]
        q1,mid,q3 = quantiles(starts,method="inclusive")
        reasons = Counter(s.grid[d]["reason"] for s,d in trials if d>=0 and d not in s.hits)
        row = dict(method=m,swings=len(starts),no_swing=len(trials)-len(starts),
                   delay_q1=q1,delay_median=mid,delay_q3=q3,miss=reasons["miss"],
                   fault=reasons["fault"],timeout=reasons["timeout"])
        for role in ("front","back"):
            dd = [d for s,d in trials if d in s.windows[role]]
            row[role+"_wins"] = len(dd)
            row[role+"_median"] = median(dd) if dd else ""
        yield row


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--raw",type=Path,help="fresh output directory with seal, library and results")
    p.add_argument("--out",type=Path,default=Path("rl5/results"))
    p.add_argument("--native",action="store_true",help="also check every pair of Q values with RL-4")
    args = p.parse_args()
    out = args.out
    archive = out/"evidence.json.gz"
    if args.raw:
        raw = collect(args.raw)
    else:
        with gzip.open(archive,"rt") as f:
            raw = json.load(f)
    policy = None
    if args.native:
        from rl5.policy import Policies
        from rl5.frozen import ROOT
        from rl5.seal import digest
        for path,expected in raw["seal"]["sources"].items():
            if digest(ROOT/path)!=expected:
                raise RuntimeError("sealed dependency changed: "+path)
        policy = Policies()
    shots = audit(raw,policy)
    rates,comparisons = paired(shots)
    out.mkdir(parents=True,exist_ok=True)
    if args.raw:
        packed = gzip.compress(json.dumps(raw,separators=(",",":")).encode(),mtime=0)
        if archive.exists() and json.loads(gzip.decompress(archive.read_bytes()))!=raw:
            raise FileExistsError("choose a fresh report directory")
        archive.write_bytes(packed)
    failures = [s for s in shots if not s.wins["dqn"][0]]
    table(out,"accuracy",rates)
    table(out,"paired",comparisons)
    table(out,"trajectories",[result(s) for s in shots])
    table(out,"groups",list(groups(shots)))
    table(out,"timing",list(timings(shots)))
    table(out,"failures",[diagnostic(s) for s in failures])
    table(out,"decision_context",[row for s in failures for row in trace(s)])
    timing(out,shots)
    decisions(out,[s for s in failures if s.hits])
    print("shots",len(shots),"legal delays",sum(s.L for s in shots),
          "episodes",sum(s.L+2 for s in shots),"returns",sum(len(s.hits) for s in shots))
    print("DQN",dict(Counter(dqn_case(s) for s in shots)))
    print("Exact uniform timing expectation",
          sum(t<SPAN for s in shots for t in s.hits),"/",SPAN*len(shots))
    for r in rates:
        print(r["method"],r["returns"],"/",r["trials"],r["overall"],"%  conditional",r["oracle_relative"],"%")
    for role in ("front","back"):
        wins = [(d,s.grid[d]) for s in shots for d in s.windows[role]]
        z = [float(t["z"]) for d,t in wins]
        lag = [int(t["contact"])-d for d,t in wins]
        print(role,len(wins),"successful delays, contact Z",round(min(z),2),round(max(z),2),"median lag",median(lag))
    print("RL5_LOG_PASS", "including exact native Q checks" if policy else "")


if __name__=="__main__":
    main()

"""Offline verification. The rendered reference never sees the online referee fields."""
from collections import Counter, defaultdict
import csv
import gzip
import math
from pathlib import Path
from statistics import mean,median
import sys
from types import SimpleNamespace

if __package__:
    from .judge import Judge
else:
    from judge import Judge


def require(ok,message):
    if not ok:
        raise ValueError(message)


def read(folder,name):
    path = folder/(name+".csv")
    with (path.open(newline="") if path.exists() else gzip.open(str(path)+".gz","rt",newline="")) as f:
        yield from csv.DictReader(f)


def reference(y,z,red):
    # Geometry plus the M7.3 rendered point-result cue. Blind to actions,
    # motion estimates, hitter, bounce counter, phase, reward and reason.
    if max(red)>=75:
        return -1
    apex = next((i for i in range(1,len(z)-1)
                 if 0<z[i]<190 and z[i-1]<z[i] and z[i+1]<z[i]),None)
    if apex is None:
        return None
    for i in range(apex+1,len(z)-1):
        if z[i]<0 and ((y[i]<4 and y[i-1]>y[i]<y[i+1]) or
                       (-190<z[i] and z[i-1]>z[i]<z[i+1])):
            return 1
    return None


def windows(indices):
    spans = []
    for i in indices:
        if spans and i==spans[-1][1]+1:
            spans[-1][1]=i
        else:
            spans.append([i,i])
    return " ".join(f"{a}-{b}" if a!=b else str(a) for a,b in spans) or "none"


def validate(trial,events):
    start,n,delay,reward = (int(trial[k]) for k in ("start_vi","length","delay","reward"))
    require(len(events)==n+5 and reward in (-1,1),"incomplete trajectory")
    fid = int(events[0]["fid"])
    judge = None
    for i,r in enumerate(events):
        require((int(r["t"]),int(r["vi"]),int(r["fid"]))==(i,start+i,fid+i),"frame gap")
        require(int(r["reward"])==(reward if i==n else 0),"reward outside terminal")
        require(bool(r["red"])==(i>n),"unexpected rendered verdict timing")
        swing = delay>=0 and delay<i<=min(delay+12,n)
        expected = "reset" if i==0 else "return" if swing else "neutral"
        require(r["action"]==expected and (not swing or int(r["sample"])==i-delay-1),
                "wrong or repeated pulse")
        if i<=n:
            q = SimpleNamespace(hitter=int(r["hitter"]),bounces=int(r["bounces"]))
            if i==0:
                judge = Judge(q,int(r["phase"]))
            else:
                value = judge.advance(q,int(r["phase"]),0<=delay<i,i>=210)
                require(value==int(r["reward"]),"referee replay mismatch")
    require(judge.reason==trial["reason"],"different terminal reason")
    return reference([float(r["y"]) for r in events],[float(r["z"]) for r in events],
                     [int(r["red"]) for r in events[-4:]])


def distribution(name,data):
    p95 = sorted(data)[math.ceil(.95*len(data))-1]
    print(f"{name} n={len(data)} mean={mean(data):.2f} median={median(data):.2f} p95={p95:.2f}")


def report(folders):
    trials = defaultdict(list)
    refs, verdicts, totals = Counter(), Counter(), Counter()
    unique, markers = Counter(), Counter()
    contacts = defaultdict(list)
    all_rows, warm = [],[]
    for folder in folders:
        logs = defaultdict(list)
        for event in read(folder,"events"):
            logs[event["episode"]].append(event)
        for r in read(folder,"trials"):
            events = logs.pop(r["episode"])
            ref = validate(r,events)
            refs[ref,int(r["reward"])]+=1
            if ref!=int(r["reward"]):
                print("inspect",folder,r["episode"],r["key"],r["delay"],r["reason"],ref)
            if r["kind"]!="repeat":
                verdicts[r["reason"]]+=1
                unique[ref,int(r["reward"])]+=1
                markers[next((i for i,e in enumerate(events[-4:],1) if int(e["red"])>=75),None)]+=1
                if r["reward"]=="1":
                    hit = next(e for e in events if e["hitter"]!=events[0]["hitter"])
                    contacts[int(hit["hitter"])].append((float(hit["z"]),int(hit["t"])-int(r["delay"])))
            r["trace"] = [tuple(v for k,v in e.items() if k!="episode") for e in events]
            if trials[r["key"]]:
                warm.append(r)
            trials[r["key"]].append(r)
            all_rows.append(r)
        require(not logs,"orphan telemetry")
    print("case  control_VIs  successes  misses  faults  inclusive delay windows (VI)")
    for key,rows in trials.items():
        controls = [r for r in rows if r["kind"]=="control"]
        require(len(controls)==1 and controls[0]["reward"]=="-1","unexpected control")
        stop = int(controls[0]["length"])
        originals = {int(r["delay"]):r for r in rows if r["kind"]!="repeat"}
        require(set(originals)==set(range(-1,stop)) and
                len(originals)==sum(r["kind"]!="repeat" for r in rows),"incomplete or repeated grid")
        require(len({r["reset_digest"] for r in rows})==1,"reset mismatch for "+key)
        repeat = [r for r in rows if r["kind"]=="repeat"]
        require(len(repeat)>=3,"missing deterministic replays")
        for r in repeat:
            ref = originals[int(r["delay"])]
            totals["replays"]+=1
            totals["same_digest"]+=ref["digest"]==r["digest"]
            totals["same_terminal"]+=all(ref[k]==r[k] for k in ("length","reward","reason"))
            totals["same_trace"]+=ref["trace"]==r["trace"]
        wins = [i for i in range(stop) if originals[i]["reward"]=="1"]
        totals["swings"]+=stop
        totals["wins"]+=len(wins)
        failed = Counter(originals[i]["reason"] for i in range(stop) if i not in wins)
        print(key,stop,len(wins),failed["miss"],failed["fault"],windows(wins))
    for hitter,values in contacts.items():
        z,lag = zip(*values)
        print(f"{hitter:#x} successful contacts {len(values)}, Z {min(z):.2f}..{max(z):.2f}, "
              f"delay from command {min(lag)}..{max(lag)} VIs")
    print("unique outcomes including controls",dict(verdicts))
    print("first result cue after terminal (VI), unique",dict(markers))
    print("reference vs online, unique",dict(unique))
    print("reference vs online, including replays",dict(refs))
    print("counts",dict(totals))
    print("resets",len(all_rows),"peak MiB",round(max(int(r["peak_bytes"]) for r in all_rows)/2**20,2))
    distribution("first reset per key ms",[float(rows[0]["reset_ms"]) for rows in trials.values()])
    for name,subset in (("all",all_rows),("cached",warm)):
        resets = [float(r["reset_ms"]) for r in subset]
        runtime = sum(resets)+sum(float(r["play_ms"]) for r in subset)
        distribution(name+" reset ms",resets)
        print(f"{name} {1000*len(subset)/runtime:.3f} episodes/s, "
              f"{1000*sum(int(r['length']) for r in subset)/runtime:.2f} VI/s including resets")
    print("active VI/s",round(1000*sum(int(r["length"]) for r in all_rows)/
          sum(float(r["play_ms"]) for r in all_rows),2))
    require(totals["replays"]==totals["same_digest"]==totals["same_terminal"]==
            totals["same_trace"],"replay mismatch")
    require(all(a==b for a,b in refs),"unconfirmed or disagreeing verdicts")
    print("RL2_PASS")


if __name__=="__main__":
    require(len(sys.argv)>1,"pass one or more sweep folders")
    report([Path(arg) for arg in sys.argv[1:]])

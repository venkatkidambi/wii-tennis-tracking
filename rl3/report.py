"""Audit controller decisions against logged RL-1 vectors and measured RL-2 trials."""
import csv
import gzip
import hashlib
import json
import os
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
import sys

from controllers import act, random_delay, FIXED, HEIGHTS, DRAWS, SEED

SPLITS = ("train", "validation", "held")
SOURCES = ("rl0/environment.py", "rl0/run.sh", "rl1/environment.py", "rl1/vision.cpp",
           "rl1/kinematics.h", "vision/frozen.sha256", "rl2/environment.py", "rl2/stream.py",
           "rl2/state.py", "rl2/judge.py", "rl3/environment.py", "rl3/controllers.py",
           "rl3/capture.py", "rl3/evaluate.py")


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(folder, name):
    groups = defaultdict(list)
    file = folder/(name+".csv")
    with (file.open() if file.exists() else gzip.open(str(file)+".gz","rt")) as f:
        for row in csv.DictReader(f):
            groups[row["key"]].append(row)
    return groups


def verify(c, episodes, vectors, scores, params, seed):
    key = c["key"]
    length = int(episodes[0]["length"])
    check(len(vectors)==length and episodes[0]["kind"]=="control",key+" control")
    check(len({r["reset_digest"] for r in episodes})==1,key+" reset mismatch")
    q = []
    for t,v in enumerate(vectors):
        check(int(v["age"])==t and int(v["frame"])==int(vectors[0]["frame"])+t
              and (not t or int(v["ticks"])>int(vectors[t-1]["ticks"])),key+" discontinuity")
        q.append(tuple(float(v["q"+str(j)]) for j in range(12)))
    measured = {}
    for r in episodes:
        d,n = int(r["delay"]),int(r["length"])
        check(int(r["start_vi"])==c["state"]["clock"][0]+2 and -1<=d<length
              and d<n<=210 and r["reward"] in ("1","-1"),key+" boundary")
        check((r["reason"] in ("opponent_reply","live_landing"))==(int(r["reward"])==1),
              key+" reward")
        if r["kind"]=="repeat":
            check(all(r[k]==measured[d][k] for k in ("digest","length","reward","reason")),
                  key+" repeat mismatch")
        else:
            check(d not in measured,key+" duplicate")
            measured[d] = r
    check(episodes[-1]["kind"]=="repeat" and len(measured)+1==len(episodes),key+" repeat")
    check(measured[-1]["reward"]=="-1",key+" neutral")
    witness = next((d for d,r in measured.items() if r["reward"]=="1"),None)
    check(witness is not None or set(measured)==set(range(-1,length)),key+" incomplete oracle")
    fixed,vision = (FIXED,HEIGHTS) if params is None else ([params["fixed"]],[params["vision"]])
    grid = ([("fixed",n) for n in fixed]+[("vision",n) for n in vision]+
            [("random",random_delay(seed+j)) for j in range(DRAWS)])
    check(len(grid)==len(scores),key+" policy coverage")
    for j,((name,p),s) in enumerate(zip(grid,scores)):
        check((int(s["index"]),s["controller"],int(s["parameter"]))==(j,name,p),key+" rule")
        d = next((t for t,v in enumerate(q) if act(name,p,t,v)),-1)
        check(d==int(s["delay"]) and measured[d]["reward"]==s["reward"]
              and measured[d]["kind"] in ("control","controller"),key+" action replay")
    return length,witness


def collect(paths, training_only=False):
    boots, hashes, shots = set(),set(),set()
    rows, trials, exclusions = [],[],Counter()
    for folder in paths:
        m = json.loads((folder/"manifest.json").read_text())
        boot,split = m["boot"],m["split"]
        check(not training_only or split=="train","only training boots may be tuned")
        check(boot not in boots and boot[0]==split[0].upper() and split in SPLITS,"boot split")
        boots.add(boot)
        params = None if split=="train" else json.loads((folder/"frozen.json").read_text())
        cases = [c for c in m["cases"] if "state" in c]
        exclusions.update(c["excluded"] for c in m["cases"] if "state" not in c)
        for meta in [*m["tosses"].values(),*(c["state"] for c in cases)]:
            check(meta["sha256"] not in hashes,"duplicate state")
            hashes.add(meta["sha256"])
        ep,vec,sc = (read(folder,s) for s in ("episodes","vectors","scores"))
        check(set(ep)==set(vec)==set(sc)=={c["key"] for c in cases},"incomplete run "+boot)
        for i,c in enumerate(cases):
            key = c["key"]
            check(key==f'{boot}{c["side"]}-{c["wait"]}' and c["toss_x"]=={"R":30,"L":-20}[c["side"]],
                  key+" side or provenance")
            shot = tuple(c["shot"])
            check(shot not in shots,key+" duplicate shot")
            shots.add(shot)
            seed = SEED+100000*SPLITS.index(split)+1000*int(boot[1:])+DRAWS*i
            n,witness = verify(c,ep[key],vec[key],sc[key],params,seed)
            rows.append((split,boot,c,n,witness,sc[key],params))
            trials.extend((split,r) for r in ep[key])
    print("boot groups",sorted(boots),"unique states",len(hashes),"shots",len(shots))
    print("source exclusions",dict(exclusions))
    return rows,trials


def tune(rows):
    train = [row for row in rows if row[0]=="train"]
    check(len(train)>=32,"need 32 training states")
    params = {}
    for name,grid in (("fixed",FIXED),("vision",HEIGHTS)):
        wins = {p:sum(1 for row in train for s in row[5] if s["controller"]==name
                      and int(s["parameter"])==p and s["reward"]=="1") for p in grid}
        params[name] = max(grid,key=wins.get)
        print(name,"training wins",wins,"selected",params[name])
    params["sources"] = {f:hashlib.sha256(Path(f).read_bytes()).hexdigest() for f in SOURCES}
    params["training_states"] = sorted(row[2]["state"]["sha256"] for row in train)
    return params


def report(rows,trials,params,output):
    results = []
    schedules = defaultdict(dict)
    for _,ep in trials:
        if ep["kind"]!="repeat":
            schedules[ep["key"]][int(ep["delay"])] = ep
    for split,boot,c,n,witness,scores,sealed in rows:
        check(sealed==params if split!="train" else sealed is None,"freeze mismatch")
        r = dict(split=split,boot=boot,side=c["side"],key=c["key"],gate=c["gate"],
                 start_vi=c["state"]["clock"][0]+2,control_vis=n,
                 tested_starts=len(schedules[c["key"]])-1,
                 oracle=int(witness is not None),witness_vi=witness)
        r["random_draws"] = " ".join(s["parameter"] for s in scores if s["controller"]=="random")
        for name in ("fixed","vision","random"):
            selected = [s for s in scores if s["controller"]==name
                        and (name=="random" or int(s["parameter"])==params[name])]
            r[name+"_delays"] = " ".join(s["delay"] for s in selected)
            r[name+"_wins"] = sum(s["reward"]=="1" for s in selected)
            r[name+"_outcomes"] = " ".join(schedules[c["key"]][int(s["delay"])]["reason"]
                                           for s in selected)
        results.append(r)
    if output:
        with output.open("w",newline="") as f:
            writer = csv.DictWriter(f,results[0].keys(),lineterminator="\n")
            writer.writeheader()
            writer.writerows(results)
    for label in (*SPLITS,"all"):
        rr = [r for r in results if label in ("all",r["split"])]
        if not rr:
            continue
        n = len(rr)
        count = sum(r["oracle"] for r in rr)
        print(label,"shots",n,"sides",dict(Counter(r["side"] for r in rr)),
              "oracle",count,f"({100*count/n:.2f}%)")
        print("unreturnable",*[r["key"] for r in rr if not r["oracle"]])
        for name,k in (("random",DRAWS),("fixed",1),("vision",1)):
            success = sum(r[name+"_wins"] for r in rr)
            rate = success/(k*n)
            relative = f"{100*success/(k*count):.2f}%" if count else "undefined"
            print(f"{name} {success}/{k*n} overall {100*rate:.2f}%, "
                  f"returnable {success}/{k*count} ({relative}), gap {100*(count/n-rate):.2f} pp")
        ep = [r for s,r in trials if label in ("all",s)]
        ms = sum(float(r["play_ms"])+float(r["reset_ms"]) for r in ep)
        resets = [float(r["reset_ms"]) for r in ep]
        print("trials",dict(Counter(r["kind"] for r in ep)),
              "outcomes",dict(Counter(r["reason"] for r in ep)))
        print(f"{len(ep)} physical episodes in {ms/1000:.2f} summed seconds, "
              f"{1000*len(ep)/ms:.3f} episodes/s, {1000*sum(int(r['length']) for r in ep)/ms:.2f} VI/s, "
              f"reset median {median(resets):.2f} ms, peak process {max(int(r['peak_bytes']) for r in ep)/2**20:.1f} MiB")
    print("RL3_PASS")


if __name__=="__main__":
    import argparse
    cli = argparse.ArgumentParser()
    cli.add_argument("--freeze",action="store_true",help="seal parameters before evaluating other splits")
    cli.add_argument("--csv",type=Path)
    cli.add_argument("runs",type=Path,nargs="*")
    args = cli.parse_args()
    if args.freeze:
        check(args.runs,"specify only the training run directories")
    paths = args.runs or sorted(Path(__file__).parent.glob("results/[TVH][0-9]*"),
                                key=lambda p:("TVH".index(p.name[0]),p.name))
    rows,trials = collect(paths,args.freeze)
    if not args.runs:
        for split,target in zip(SPLITS,(32,16,16)):
            sides = [row[2]["side"] for row in rows if row[0]==split]
            check(len(sides)>=target and set(sides)=={"R","L"},split+" coverage")
    params = tune(rows)
    if args.freeze:
        path = Path(os.environ.get("RL3_HOME","build/rl3"))/"frozen.json"
        with path.open("x") as f:
            json.dump(params,f,indent=2)
            f.write("\n")
        print("frozen",path)
    report(rows,trials,params,args.csv)

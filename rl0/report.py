"""Recheck every VI against the requested steps and compare exact replay traces."""
import csv
import math
from pathlib import Path
import statistics as stats
import sys


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def describe(name, values):
    p95 = sorted(values)[math.ceil(.95*len(values))-1]
    print(f"{name} n={len(values)} mean={stats.mean(values):.3f} "
          f"median={stats.median(values):.3f} p95={p95:.3f} ms")


def report(path):
    meta, = read(path/"run.csv")
    rows = read(path/"frames.csv")
    timings = read(path/"timings.csv")
    resets = [r for r in timings if r["action"]=="reset"]
    kinds = [r["kind"] for r in resets]
    require(kinds==["rally","rest","rally","short","rally","rally","rest","rally",
                    "short","rally","rally","rally","one","one","one","batch","batch","batch"],
            "incomplete trial schedule")
    plans = {"rally":[("neutral",20),("swing",13),("neutral",75),("return",12),("neutral",40)],
             "rest":[("neutral",97)], "short":[("neutral",17),("swing",13)],
             "one":[("neutral",1)]*240, "batch":[("neutral",240)]}
    first = {}
    mismatch = []
    comparisons = count = 0
    for episode,kind in enumerate(kinds,1):
        commands = [(r["action"],int(r["frames"])) for r in timings
                    if r["episode"]==str(episode) and r["action"]!="reset"]
        require(commands==plans[kind], f"bad steps in episode {episode}")
        if kind in ("one","batch"):
            continue
        trial = [r for r in rows if r["episode"]==str(episode)]
        expected = [("reset",None)] + [(a,k) for a,n in commands for k in range(n)]
        require(len(trial)==len(expected),f"bad trace length in episode {episode}")
        count += len(trial)
        for j,(r,(a,k)) in enumerate(zip(trial,expected)):
            vi = 3309+j
            where = f"episode {episode}, source VI {vi}"
            t = int(r["xfb_ticks"])
            require(int(r["source_vi"])==vi and int(r["delivery_vi"])==vi+1 and
                    int(r["fid"])==int(trial[0]["fid"])+j and
                    0<=int(r["source_cpu"])-t<10000 and
                    int(r["source_cpu"])<int(r["delivery_cpu"]) and
                    (not j or (int(trial[j-1]["delivery_cpu"])==int(r["source_cpu"]) and
                               t>int(trial[j-1]["xfb_ticks"]))), "clock mismatch at "+where)
            require(r["action"]==a and r["sample"]==("" if j==0 else str(k)) and
                    r["issued_vi"]==("" if j==0 else str(vi)), "issue mismatch at "+where)
            v = 32*math.sin(1.2*k) if a in ("swing","return") else None
            target = (0,0,9.80665) if v is None else (v,v,v+8)
            require(all(abs(float(r[key])-value)<=1e-5 for key,value in zip(("ax","ay","az"),target)),
                    "readback mismatch at "+where)
            require(len(bytes.fromhex(r["sha256"]))==32,"missing image digest at "+where)
            if kind in first:
                ref = first[kind][j]
                comparisons += 1
                require(all(r[key]==ref[key] for key in r if key not in ("episode","sha256")),
                        "replay metadata mismatch at "+where)
                if r["sha256"]!=ref["sha256"]:
                    mismatch.append(where)
        first.setdefault(kind,trial)
    require(count==len(rows),"unexpected extra trace")
    samples = sum(r["action"]!="reset" for r in rows)
    print(f"{count} observations, {samples} action samples, "
          f"{comparisons-len(mismatch)}/{comparisons} matching replay hashes")
    for kind in ("short","rally"):
        branch = first[kind]
        control = first["rest"]
        start = next(int(r["issued_vi"]) for r in branch if r["action"]=="swing")
        require(all(branch[0][key]==control[0][key] for key in branch[0] if key!="episode"),
                "reset changed between action schedules")
        change = next((int(a["delivery_vi"]) for a,b in zip(branch,control)
                       if a["sha256"]!=b["sha256"]),None)
        print(f"Serve issued VI {start}, first RGB difference vs neutral delivered VI {change}")
        require(change is not None and change>start+1,"invalid control or early RGB divergence")
    print(f"{meta['machine']} snapshot {int(meta['snapshot_bytes'])/2**20:.2f} MiB, "
          f"process peak RSS {int(meta['peak_rss_bytes'])/2**20:.2f} MiB")
    print(f"First reset {float(resets[0]['ms']):.3f} ms, "
          f"max alignment wait {max(int(r['wait_vis']) for r in resets)} VIs")
    describe("Reset", [float(r["ms"]) for r in resets])
    describe("State load only", [float(r["load_ms"]) for r in resets])
    for kind in ("one","batch"):
        times = [float(r["ms"]) for r in timings if r["kind"]==kind and r["action"]!="reset"]
        n = len(plans[kind])
        describe(kind,times)
        best = min(sum(times[i:i+n]) for i in range(0,len(times),n))
        print(f"{kind} {720000/sum(times):.2f} VI/s, best 240 VIs {240000/best:.2f} VI/s")
    require(not mismatch,"RGB replay differed at "+", ".join(mismatch[:10]))
    print("RL0_PASS")


if __name__=="__main__":
    report(Path(sys.argv[1]))

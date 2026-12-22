"""Verify and summarize the run's numeric log without importing an emulator."""
import argparse
from collections import Counter
import csv
import gzip
from itertools import groupby
from pathlib import Path
from statistics import median

INTERVAL = 384


def rate(rows):
    return 100*sum(r["reward"]=="1" for r in rows)/len(rows)


def audit(rows):
    updates = total = n = 0
    samples = []
    epoch = []
    training = []
    keys = {}
    seeds = set()
    for (phase,point),batch in groupby(rows,lambda r:(r["phase"],r["episode"] if r["phase"]=="val" else "")):
        group = list(batch)
        counts = Counter(r["key"] for r in group)
        assert keys.setdefault(phase,counts)==counts
        if phase=="train":
            assert len(group)==INTERVAL
            assert len(counts)==32 and set(counts.values())=={12}
            epoch = group
            training.extend(group)
        else:
            assert phase=="val" and int(point)==n==len(samples)*INTERVAL
            assert len(group)==len(counts)==16
        for r in group:
            assert r["reward"] in ("1","-1")
            assert int(r["version"])<=updates
            decisions,vis,d,planned = (int(r[k]) for k in ("decisions","vis","delay","planned"))
            assert 1<=decisions<=vis<=210
            assert (d==-1 and decisions==vis) or d==decisions-1
            if phase=="train":
                assert r["key"][:2] in ("T1","T2","T3","T4")
                assert r["seed"] not in seeds and 0<float(r["epsilon"])<=.1
                seeds.add(r["seed"])
                assert -1<=planned<90
                if planned>=0:
                    assert planned==d or (d==-1 and planned>=vis)
                total += decisions
                n += 1
                updates = max(0,total//2-499)
            else:
                assert r["key"][:2] in ("V1","V2") and planned==-1
                assert int(r["version"])==updates and float(r["epsilon"])==0
            assert int(r["episode"])==n and int(r["updates"])==updates
        if phase=="val":
            sides = ("V1R","V1L","V2R","V2L")
            assert Counter(r["key"][:3] for r in group)=={k:4 for k in sides}
            samples.append(dict(episode=n,train_pct=round(rate(epoch),3) if epoch else "",
                        rolling100_pct=round(rate(training[-100:]),3) if training else "",
                        validation_wins=sum(r["reward"]=="1" for r in group),
                        **{k:sum(r["key"].startswith(k) and r["reward"]=="1" for r in group) for k in sides},
                        validation_pct=rate(group),epsilon=epoch[-1]["epsilon"] if epoch else .10,
                        loss_ema=group[-1]["loss"],updates=updates,transitions=total,
                        seconds=group[-1]["seconds"]))
    assert len(samples)==13 and n==4608
    return samples


def chart(curve,training,path):
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="600" viewBox="0 0 960 600">',
           '<rect width="100%" height="100%" fill="#fcfcfb"/>',
           '<g font-family="system-ui,sans-serif" font-size="14" fill="#263541">']
    def label(x,y,txt,size=14,color="#263541"):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}">{txt}</text>')
    def line(x1,y1,x2,y2,color="#dce2e6"):
        out.append(f'<path d="M{x1},{y1} L{x2},{y2}" stroke="{color}"/>')
    def x(n):
        return 83+828*n/len(training)
    def series(points,color,marks=False):
        coords=" ".join(f"{x(n):.2f},{y:.2f}" for n,y in points)
        out.append(f'<polyline fill="none" stroke="{color}" stroke-width="2" points="{coords}"/>')
        if marks:
            for n,y in points:
                out.append(f'<circle cx="{x(n)}" cy="{y}" r="4" fill="{color}"/>')
    label(24,35,"RL-4    /    CPU DQN",24)
    label(84,73,"Training · last 100 episodes",14,"#11796b")
    label(364,73,"Greedy validation · 16 shots",14,"#b04124")
    for pct in (0,25,50,75,100):
        y=343-pct*2.45
        line(83,y,911,y)
        label(30,y+5,f"{pct}%")
    series([(i,343-2.45*rate(training[i-100:i])) for i in range(100,len(training)+1,4)],"#11796b")
    series([(r["episode"],343-2.45*r["validation_pct"]) for r in curve],"#b04124",True)
    label(84,385,"Huber loss · exponential average",14,"#365596")
    loss=[(int(r["episode"]),float(r["loss"])) for r in training if r["loss"]]
    peak=max(v for _,v in loss)
    for fraction in (0,.5,1):
        y=525-fraction*118
        line(83,y,911,y)
        label(21,y+5,f"{fraction*peak:.4f}")
    series([(i,525-118*v/peak) for i,v in loss],"#365596")
    for i in range(0,len(training)+1,2*INTERVAL):
        label(x(i)-12,550,str(i))
    label(409,582,"Training episodes")
    path.write_text("\n".join(out+["</g></svg>\n"]))


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("directory",type=Path,nargs="?",default=Path("build/rl4/training"))
    args = cli.parse_args()
    base = args.directory
    source = base/"episodes.csv"
    with (source.open() if source.exists() else gzip.open(base/"episodes.csv.gz","rt")) as f:
        rows = list(csv.DictReader(f))
    train = [r for r in rows if r["phase"]=="train"]
    curve = audit(rows)
    best = max(curve,key=lambda r:r["validation_wins"])
    with (base/"curve.csv").open("w",newline="") as f:
        writer = csv.DictWriter(f,curve[0].keys(),lineterminator="\n")
        writer.writeheader()
        writer.writerows(curve)
    chart(curve,train,base/"learning.svg")
    print("best",best)
    print("final",curve[-1])
    wins = sum(r["reward"]=="1" for r in train)
    print(f"training {wins}/{len(train)} success {rate(train):.2f}%, median reset {median(float(r['reset_ms']) for r in train):.1f} ms")
    seconds = float(rows[-1]["seconds"])
    print(f"end-to-end {len(train)/seconds:.3f} training episodes/s including validation and guest startup")
    print(f"{len(rows)/seconds:.3f} total episodes/s, {sum(int(r['vis']) for r in rows)/seconds:.1f} episode VI/s")
    for w in sorted({r['worker'] for r in rows}):
        wr = [r for r in rows if r["worker"]==w]
        print(f"worker {w} {len(wr)} episodes, peak {max(int(r['peak_bytes']) for r in wr)/2**20:.1f} MiB")
    print("RL4_LOG_PASS")


if __name__=="__main__":
    main()

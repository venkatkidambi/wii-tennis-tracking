"""Compare warm, equal-work actor throughput without feeding training or validation."""
import csv
import time
from rl4.common import HOME
from rl4.pool import Worker,finished,close
from rl4.learner import Learner

workers = []
rows = []
batch = 12
try:
    for i in range(4):
        workers.append(Worker(i))
        print("Booting",i+1,workers[-1].path,flush=True)
    for w in workers:
        w.ready()
    bench = Learner(995)
    initial = bytes(bench.policy)
    for w in workers:
        w.send(0,0,True,0,1,23840+w.index,0,initial)
    for w in workers:
        if w.result()[5]!=1:
            raise RuntimeError("tile unavailable")
    for count in range(1,5):
        pending = set(workers[:count])
        samples = []
        start = time.monotonic()
        def submit(w,k):
            # Rotate the same 12 seeded trials so each count measures equal work per actor.
            w.send(k,0,True,.03,.75,31100+(k+3*w.index)%batch,0,initial)
        for w in pending:
            submit(w,0)
        while pending:
            for w in finished(pending):
                r = w.result()
                if r[5]!=1:
                    raise RuntimeError("window no longer visible")
                samples.append(r)
                # Preserve the original capacity probe. The final trainer
                # doubles the update rate and synchronizes the actors.
                bench.add(w,r,period=4)
                if r[0]+1==batch:
                    pending.remove(w)
                else:
                    submit(w,r[0]+1)
        sec = time.monotonic()-start
        vis = sum(r[4] for r in samples)
        if rows and vis!=rows[0][3]*count:
            raise RuntimeError("unmatched benchmark trajectories")
        rows.append([count,len(samples),sec,vis,len(samples)/sec,vis/sec,
                     sum(w.rss for w in workers[:count])/2**20])
        print(f"workers={count} {len(samples)/sec:.3f} ep/s {vis/sec:.1f} VI/s",flush=True)
finally:
    ok = close(workers)
if not ok:
    raise RuntimeError("unclean worker exit")
with (HOME/"benchmark.csv").open("w") as f:
    writer = csv.writer(f,lineterminator="\n")
    writer.writerow("workers episodes seconds vis episodes_s vis_s sum_peak_mib".split())
    writer.writerows(rows)
print("Selected",max(rows,key=lambda r:r[4])[0],flush=True)

"""Run from the project root with python3 -B -u -m rl4.train."""
import argparse
import csv
from collections import deque
import os
import random
import resource
import subprocess
import tempfile
from pathlib import Path
from time import monotonic as now

from rl4.common import HOME, library
from rl4.checkpoint import State
from rl4.pool import Worker, finished, close

INTERVAL = 384
LIMIT = 4608
PER_KEY = INTERVAL//32
SYNC = 4


def clock(sec):
    mins,s = divmod(int(sec),60)
    return f"{mins:02d}:{s:02d}"


def exploration(i):
    fraction = min(1.,i/(.75*LIMIT))
    return .10-.098*fraction, .65-.45*fraction


def terminal(folder):
    # Terminal's ANSI move command is relative to its original monitor. Move
    # this run's status window in desktop coordinates for multi-display Macs.
    import ctypes as C
    label = "RL-4 Training "+folder.name
    status = folder/"status"
    status.write_text("RL-4 starting\n")
    script = folder/"RL4.command"
    script.write_text("""#!/bin/sh
cd "$(dirname "$0")"
printf '\\033]0;TRAIN_LABEL\\007\\033[8;7;145t'
while test -f status; do
  printf '\\033[H\\033[2J'
  tail -n 5 status
  test ! -f done || break
  sleep 2
done
""".replace("TRAIN_LABEL",label))
    script.chmod(0o700)
    subprocess.run(["/usr/bin/open","-a","Terminal",str(script)],check=True)
    cg = C.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
    y = cg.CGDisplayPixelsHigh(cg.CGMainDisplayID())-161
    script = f'''tell application "Terminal"
repeat 20 times
    repeat with w in windows
        if name of w contains "{label}" then
            set position of w to {{6,{y}}}
            return
        end if
    end repeat
    delay 0.1
end repeat
end tell'''
    try:
        subprocess.run(["/usr/bin/osascript","-e",script],timeout=6,check=True)
    except (subprocess.TimeoutExpired,subprocess.CalledProcessError):
        print("Terminal auto-placement unavailable. Progress also prints to stdout.")
    return status


class Run:
    def __init__(self,workers,state,out,log,status):
        self.ws,self.s,self.out,self.log,self.status = workers,state,out,log,status
        self.start = self.last = now()
        self.initial = state.episodes
        self.base = state.seconds
        self.keys = library()[1]

    def info(self,msg):
        print(msg,flush=True)
        with self.status.open("a") as f:
            f.write(msg+"\n")

    def show(self,phase):
        t = now()
        if t-self.last<5:
            return
        self.last = t
        s = self.s
        count = s.episodes-self.initial
        speed = count/(t-self.start)
        eta = clock((LIMIT-s.episodes)/speed) if count>=32 else "--:--"
        rolling = 100*sum(s.recent)/max(1,len(s.recent))
        loss = "-" if s.model.loss is None else f"{s.model.loss:.5f}"
        self.info(f"{phase:5} {s.episodes:4}/{LIMIT}   last100 {rolling:5.1f}%   eps {exploration(s.episodes)[0]:.3f}"
                  f"   loss {loss}   {speed:.2f} ep/s   ETA {eta}   best {max(0,s.best)}/16")

    def block(self,validation):
        s,m = self.s,self.s.model
        epoch = s.episodes//INTERVAL
        cases = list(range(32,48) if validation else range(32))
        if not validation:
            random.Random(s.seed+epoch).shuffle(cases)
        # Keep one source prefix hot for a short block, then change case.
        jobs = deque(cases)
        active = {}
        wins = 0
        begin = s.episodes
        def dispatch(w,case,j):
            i = w.index
            ordinal = epoch*INTERVAL+case*PER_KEY+j
            seed = s.seed+ordinal*16+i
            eps,u = (0.,0.) if validation else exploration(s.episodes)
            if validation or j%SYNC==0:
                self.keep[i] = m.updates
            version = self.keep[i]
            if w.version!=version:
                self.nsync[i] += 1
            w.send(ordinal,case,not validation,eps,u,seed,version,m.policy)
            active[w] = case,j,eps,seed,version

        for w in self.ws:
            dispatch(w,jobs.popleft(),0)
        while active:
            for w in finished(active):
                case,j,eps,seed,version = active.pop(w)
                r = w.result()
                _,n,delay,reward,vis,tiled,planned,reset,elapsed,rss = r
                if tiled!=1:
                    raise RuntimeError(f"worker {w.index+1} lost its tile")
                if not validation:
                    s.learn(case,w,r)
                wins += reward==1
                loss = "" if m.loss is None else f"{m.loss:.7g}"
                self.log.writerow(("val" if validation else "train",s.episodes,w.index+1,
                        self.keys[case][1],seed,n,delay,reward,vis,planned,round(eps,7),version,
                        m.updates,loss,round(reset*1000,2),round(elapsed*1000,2),rss,
                        round(self.base+now()-self.start,3)))
                self.show("valid" if validation else "train")
                if not validation and j+1<PER_KEY:
                    dispatch(w,case,j+1)
                elif jobs:
                    dispatch(w,jobs.popleft(),0)
        if s.episodes-begin!=(0 if validation else INTERVAL):
            raise RuntimeError("episode count mismatch")
        return wins

    def execute(self,file):
        s = self.s
        if s.episodes:
            self.info("Reconstructing the in-memory training replay from verified prefixes")
            s.rebuild(self.ws)
        while True:
            if s.episodes or s.best>=0:
                if s.episodes>=LIMIT:
                    break
                wins = self.block(False)
                self.info(f"Training {s.episodes}   block {wins}/{INTERVAL}   replay {s.model.size}   Adam {s.model.updates}")
            validated = self.block(True)
            improved = validated>s.best
            s.best = max(validated,s.best)
            s.seconds = self.base+now()-self.start
            file.flush()
            s.log_offset = file.tell()
            if improved:
                s.save(self.out/"best.ckpt")
            s.save(self.out/"latest.ckpt")
            self.info(f"Validation at {s.episodes}   {validated}/16   best {s.best}/16   elapsed {clock(s.seconds)}")
            if s.episodes>=LIMIT:
                break
        self.info(f"Finished {s.episodes} training episodes. Checking exact resume from RAM-only replay.")
        test = State.load(self.out/"latest.ckpt")
        count = test.rebuild(self.ws)
        if (bytes(s.model.ring)!=bytes(test.model.ring) or bytes(s.model.net)!=bytes(test.model.net)
                or s.model.rng.getstate()!=test.model.rng.getstate() or s.model.cursor!=test.model.cursor):
            raise RuntimeError("reconstructed learner differs")
        self.info(f"Resume verified from {count} training prefixes. Worker syncs {self.nsync}")
        self.info(f"Peak RSS in MiB   learner {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/2**20:.1f}   "
                  f"workers {[round(w.rss/2**20,1) for w in self.ws]}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--resume",action="store_true")
    p.add_argument("--output",type=Path,default=HOME/"training")
    p.add_argument("--seed",type=int,default=42073)
    p.add_argument("--terminal",action="store_true")
    args = p.parse_args()
    with (HOME/"benchmark.csv").open() as f:
        count = int(max(csv.DictReader(f),key=lambda r:float(r["episodes_s"]))["workers"])
    assert 1<=count<=4
    out = args.output
    out.mkdir(parents=True,exist_ok=args.resume)
    state = State.load(out/"latest.ckpt") if args.resume else State(args.seed)
    workers = []
    fields = "phase episode worker key seed decisions delay reward vis planned epsilon version updates loss reset_ms elapsed_ms peak_bytes seconds"
    with tempfile.TemporaryDirectory(prefix="rl4.",dir="/private/tmp") as tmp:
        status = terminal(Path(tmp)) if args.terminal else Path(tmp)/"status"
        with (out/"episodes.csv").open("r+" if args.resume else "x",buffering=1) as file:
            writer = csv.writer(file,lineterminator="\n")
            if args.resume:
                if os.fstat(file.fileno()).st_size<state.log_offset:
                    raise RuntimeError("missing checkpoint log")
                file.seek(state.log_offset)
                file.truncate()
            else:
                writer.writerow(fields.split())
            run = Run(workers,state,out,writer,status)
            try:
                for i in range(count):
                    w = Worker(i)
                    workers.append(w)
                    run.info(f"Starting worker {i+1}   {w.path.name}")
                run.nsync = [0]*count
                run.keep = [0]*count
                for w in workers:
                    w.ready()
                run.info(f"Ready   workers {count}   episodes {LIMIT}   validating every {INTERVAL}")
                run.execute(file)
            finally:
                (Path(tmp)/"done").touch()
                ok = close(workers)
                if status.exists():
                    (out/"progress.log").write_bytes(status.read_bytes())
            if not ok:
                raise RuntimeError("unclean Dolphin exit")
    print("RL4_COMPLETE",flush=True)


if __name__=="__main__":
    main()

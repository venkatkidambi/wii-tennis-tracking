"""Guarded Sidecar trials. Workers never synchronize inside a match."""
import argparse
import csv
import ctypes
import json
import os
from pathlib import Path
import signal
import subprocess
from time import perf_counter as clock, sleep
from mayhem.mm2.run import ROOT,launch

build = ROOT/"build/mm4"
host = ctypes.CDLL(str(build/"host.dylib"))
buf = (ctypes.c_uint64*8)()
M = 2**20
timebase = (ctypes.c_uint32*2)()
ctypes.CDLL(None).mach_timebase_info(timebase)


def status():
    if not host.sample_host(buf):
        raise RuntimeError("Missing Sidecar or host telemetry")
    gpu,thermal,pressure,swap,outs,compressed,busy,total = buf
    return [gpu,thermal,pressure,swap/M,outs/M,compressed/M,busy,total]


def command(stock,audio,script):
    cmd = launch(True)
    cmd[-1] = "mayhem/mm4/"+script+".py"
    s = cmd[2].partition('  > "$RL0_RUN/dolphin.log"')[0].rstrip()
    assert s.endswith("\\") and 'EmulationSpeed="0.0"' in s
    s = s[:-1].replace('"$app" --batch','exec "$app" --batch')
    if not stock:
        s = s.replace("build/emulator/build/Binaries/","build/mm4/")
    if not audio:
        s += " -C 'Dolphin.DSP.Backend=No Audio Output'"
    cmd[2] = s
    return cmd


def run(out,n,plans,stock,audio,queue=False,script="guest",stagger=0):
    base = status()
    if base[1]>=2 or base[2]!=1:
        raise RuntimeError(f"Host under pressure {base}")
    out.mkdir(parents=True,exist_ok=False)
    (out/"plan.json").write_text(json.dumps(dict(n=n,stock=stock,audio=audio,queue=queue,plans=plans,
                                                 cpu_unit="seconds",stagger=stagger)))
    if queue:
        for job in plans[n:]:
            (out/f'job{job["id"]:04}.json').write_text(json.dumps(job))
    guests = []
    start = clock()
    print(f"{out.name}: {n} visible workers, {len(plans)} tasks",flush=True)
    try:
        for i in range(n):
            tasks = plans[i:i+1] if queue else plans[i::n]
            original = tasks[0].get("original",stock)
            env = dict(os.environ,MM3_OUT=str(out),MM3_ID=str(i),MM3_ROUNDS="1",
                       MM3_SCHEDULE="gated",MM3_TILE=str(build/"host.dylib"),
                       MM4_TASKS=json.dumps(tasks),MM4_STOCK=str(int(original)),MM4_QUEUE=str(int(queue)),
                       MM4_RELEASE=str(int(stagger>0)))
            child = command(original,original or audio,script)
            if stagger and i:
                child[2] = f"sleep {stagger*i}\n"+child[2]
            with (out/f"guest{i}.log").open("x") as log:
                guests.append(subprocess.Popen(child,env=env,cwd=ROOT,stdout=log,stderr=log))
        with (out/"host.csv").open("x") as f:
            writer = csv.writer(f,lineterminator="\n")
            writer.writerow("time live cpu_seconds footprint_mib gpu thermal pressure swap_mib outs_mib compressor_mib busy total".split())
            process = {}
            warn = 0
            while any(p.poll() is None for p in guests):
                live = footprint = 0
                for p in guests:
                    if p.poll() is None:
                        live += 1
                        if host.process_sample(p.pid,buf):
                            process[p.pid] = buf[0]
                            footprint += buf[1]
                    elif p.returncode!=0:
                        raise RuntimeError(f"Guest {p.pid} failed")
                stats = status()
                writer.writerow([clock(),live,sum(process.values())*timebase[0]/timebase[1]/1e9,footprint/M,*stats])
                f.flush()
                warn = warn+1 if stats[1]>=2 or stats[2]>1 else 0
                if warn>=2 or stats[1]>=3 or stats[2]>=4 or stats[4]-base[4]>256 or stats[3]-base[3]>384:
                    (out/"stop.txt").write_text(f"thermal={stats[1]} pressure={stats[2]} swap_delta={stats[3]-base[3]} swapouts={stats[4]-base[4]}\n")
                    raise SystemExit("Guard stopped this stage. "+(out/"stop.txt").read_text().strip())
                if int(clock()-start)%30==0:
                    print(f"{clock()-start:.0f}s  {live} live  {footprint/M:.0f} MiB  GPU {stats[0]}%  "
                          f"thermal {stats[1]}  pressure {stats[2]}  swap delta {stats[3]-base[3]:+.1f} MiB",flush=True)
                if clock()-start>2400:
                    raise RuntimeError("stage timeout")
                sleep(1)
        for i,p in enumerate(guests):
            log = (out/f"guest{i}.log").read_text(errors="replace")
            if p.wait() or "RL0_COMPLETE" not in log:
                raise RuntimeError(log[-900:])
    finally:
        for p in guests:
            if p.poll() is None:
                p.send_signal(signal.SIGINT)
        for p in guests:
            try:
                p.wait(timeout=8)
            except subprocess.TimeoutExpired:
                p.terminate()
    duration = clock()-start
    (out/"wall.txt").write_text(f"{duration:.4f}\n")
    print(f"Finished {out.name} in {duration:.1f}s",flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=("stock","tune","compare","scale","sweep","mixed","original","probe","checkpoints"))
    parser.add_argument("out",type=Path)
    parser.add_argument("-n",type=int,default=1,choices=(1,2,3,4,6,8,10,12))
    parser.add_argument("--audio",action="store_true")
    parser.add_argument("--interval",type=int,default=4,choices=(1,2,4,8,12))
    parser.add_argument("--raw",type=int,default=2,choices=(0,1,2))
    parser.add_argument("--reference",type=Path,default=build/"stock")
    parser.add_argument("--static",action="store_true",help="fixed round-robin allocation")
    parser.add_argument("--stagger",type=int,choices=range(11),default=0,help="startup offset in seconds")
    parser.add_argument("--all",action="store_true",help="include all 16 MM-3 match conditions")
    parser.add_argument("--skip",type=int,default=0,help="omit an already verified prefix of the match list")
    args = parser.parse_args()
    jobs = []
    def add(boot="T1",arm="near_triangle",limit=0,interval=args.interval,raw=args.raw,audit=False):
        jobs.append(dict(id=len(jobs),boot=boot,arm=arm,limit=limit,interval=interval,raw=raw,audit=audit))
    if args.stage=="stock":
        add(limit=2,interval=1,raw=0,audit=True)
        add(interval=1,raw=0,audit=True)
    elif args.stage in ("tune","compare"):
        options = [(1,0),(4,0),(4,1),(4,2),(8,1),(12,1)]
        for k,r in options+options[::-1]:
            add(limit=2,interval=k,raw=r)
        if args.stage=="compare":
            for audio in (True,False):
                run(args.out.resolve()/("muted" if audio else "null"),1,jobs,False,audio)
            return
    elif args.stage=="sweep":
        from mayhem.mm4.report import results,validate,summary,write
        stock = results(args.reference)
        validate(args.reference,stock)
        table = []
        directory = args.out.resolve()
        for n in (1,2,4,6,8,10,12):
            if n<args.n: continue
            jobs.clear()
            for _ in range(n):
                add()
            folder = directory/f"n{n}"
            run(folder,n,jobs,False,args.audio,stagger=args.stagger)
            row = summary(folder,validate(folder,stock))
            table.append(row)
            write(directory/"scale.csv",table)
            print(f'{n} verified, {row["active_fps"]:.1f} VI/s, peak {row["peak_mib"]:.0f} MiB',flush=True)
            if row["pressure"]>1 or row["thermal"]>=2 or row["pageout"]>64 or row["swap_delta"]>128:
                print("Stopping scale-up after pressure, paging or thermal warning")
                return
        return
    elif args.stage=="scale":
        for _ in range(args.n):
            add()
    elif args.stage=="probe":
        for boot in ("T2","T4"):
            for original in (True,False):
                add(boot,"mm2",interval=1 if original else args.interval,raw=0 if original else args.raw,audit=True)
                jobs[-1]["original"] = original
        run(args.out.resolve(),2,jobs,False,False,stagger=args.stagger)
        return
    elif args.stage=="checkpoints":
        for boot in ("T1","T2","T3","T4"):
            manifest = json.loads((ROOT/"build/rl3/library"/boot/"manifest.json").read_text())
            for case in manifest["cases"]:
                if "state" in case:
                    jobs.append(dict(key=case["key"],interval=args.interval,raw=args.raw))
        assert len(jobs)==32
        run(args.out.resolve(),args.n,jobs,False,args.audio,script="checkpoints",stagger=args.stagger)
        return
    else:
        # Two conditions per boot and per waveform. Long jobs first to bound the tail.
        pairs = [("T4","near_pulse"),("T3","near_triangle"),("T1","near_fixed"),("T4","mm2"),
                 ("T2","mm2"),("T2","near_fixed"),("T3","near_pulse"),("T1","near_triangle")]
        if args.all:
            pairs = [(b,a) for b in ("T1","T2","T3","T4")
                     for a in ("mm2","near_triangle","near_pulse","near_fixed")]
        if not 0<=args.skip<len(pairs):
            parser.error("invalid match offset")
        for boot,arm in pairs[args.skip:]:
            if args.stage=="original":
                add(boot,arm,interval=1,raw=0,audit=True)
            else:
                add(boot,arm,audit=True)
    if len(jobs)<args.n:
        parser.error("insufficient jobs")
    original = args.stage in ("stock","original")
    run(args.out.resolve(),args.n,jobs,original,original or args.audio,
        args.stage in ("mixed","original") and not args.static,stagger=args.stagger)


if __name__=="__main__":
    main()

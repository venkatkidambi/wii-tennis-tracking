"""MM-4 Metal and Sidecar launcher. Only BF-owned, newly created profiles are writable."""
from pathlib import Path
from time import monotonic,sleep,strftime
import json,os,subprocess,signal,fcntl
from mayhem.bf.launch import child,mm4
from mayhem.bf.profiles import DB,create,name


def rows(folder):
    p = folder/"results.jsonl"
    return [json.loads(line) for line in p.read_text().splitlines()] if p.exists() else []


def message(i,folder):
    path = folder/"live.json"
    live = json.loads(path.read_text()) if path.exists() else {}
    history = rows(folder)
    stats = live.get("stats",{})
    skill = history[-1]["after"] if history else live.get("skill",0)
    peak = max([skill]+[r["after"] for r in history])
    wins = sum(r["won"] for r in history)
    return (f"W{i+1} {name(i):4}  skill {skill:4} peak {peak:4}   W-L {wins:2}-{len(history)-wins:<2}   "
            f"pts {live.get('points',0):2}   returns {stats.get('returns',0):2}/{stats.get('incoming',0):2}   "
            f"fast {stats.get('fast',0)}/{stats.get('serves',0)}   "
            f"cmd {stats.get('commands',0):4}   anim F/B {stats.get('animation0',0)}/{stats.get('animation1',0)}")


def mirror(base):
    command = base/"stats.command"
    command.write_text('#!/bin/sh\ncd "$(dirname "$0")"\nprintf "\\033]0;MM-BF Tennis\\007"\n'
                       'tail -n 12 -f stats.txt &\nreader=$!\n'
                       f'while kill -0 {os.getpid()} 2>/dev/null; do sleep 2; done\nkill "$reader"\n')
    command.chmod(0o700)
    subprocess.run(["open","-a","Terminal",command],check=True)


def run(base,limit=50,smoke=False,rapid=True,fixed=False,wild=False,scatter=False,rally=False,experiment=None):
    base = base.resolve()
    if base.parent!=(mm4.ROOT/"build/bf").resolve() or not 1<=limit<=50:
        raise ValueError("use a private run directly under build/bf, target 1–50")
    dic = rapid and not fixed
    enabled = [name for name,on in (("wild",wild),("scatter",scatter),("rally",rally)) if on]
    if experiment:
        if experiment not in ("receive","selected") or (experiment=="receive" and limit!=1):
            raise ValueError("invalid BF experiment or capture length")
        enabled.append(experiment)
    if len(enabled)>1 or (enabled and not dic):
        raise ValueError("choose one variant with DIC serves")
    variant = enabled[0] if enabled else None
    manifest = variant or ("apex" if dic else "rapid" if rapid else "frozen")
    script = variant+"_live" if variant else "live"
    freeze = mm4.ROOT/"mayhem/bf"/(manifest+".sha256")
    subprocess.run(["shasum","-a","256","-c",freeze],cwd=mm4.ROOT,check=True)
    tag = base/"frozen.sha256"
    if not base.exists():
        base.mkdir()
        tag.write_bytes(freeze.read_bytes())
    if tag.read_bytes()!=freeze.read_bytes():
        raise ValueError("different policy, use a fresh folder, 'cycle' for the old league or --fixed-serve for the original rapid run")
    lock = (base/"active.lock").open("a")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    paths = {}
    for i in ([3] if smoke else range(3)):
        folder = base/name(i)
        if not folder.exists(): create(folder,i)
        if folder.is_symlink() or not (folder/DB).is_file(): raise ValueError(folder)
        if len(rows(folder))<limit:paths[i]=folder
    if not paths:return
    stats = (base/"stats.txt").open("a",buffering=1)
    def say(line):
        print(line,flush=True)
        print(line,file=stats)
    if not smoke: mirror(base)
    start = monotonic()
    prior = mm4.status()
    if prior[1]>=2 or prior[2]!=1:raise SystemExit("Wait for normal pressure and thermal state")
    procs = {}
    warn = 0
    last = -10
    stamp = strftime("%Y%m%d-%H%M%S")
    try:
        for k,(i,path) in enumerate(paths.items()):
            spec = child(path,0 if smoke else i,script,BF_SLOT=str(i),BF_LIMIT=str(limit),
                         BF_SWING="rapid" if rapid else "cycle",BF_SERVE="dic" if dic else "fixed")
            spec["args"][2] = f"sleep {k*5}\n"+spec["args"][2]
            with (path/(stamp+".log")).open("x") as log:
                procs[i] = subprocess.Popen(**spec,stdout=log,stderr=log)
        with (base/"host.csv").open("a",buffering=1) as monitor:
            while procs:
                total = 0
                for i,p in list(procs.items()):
                    if p.poll() is None:
                        if mm4.host.process_sample(p.pid,mm4.buf):total += mm4.buf[1]
                        if int(monotonic()-start)%5==0:
                            tail = (paths[i]/(stamp+".log")).read_text(errors="replace")[-1600:]
                            if "Script stderr:" in tail or " FAIL " in tail:
                                raise RuntimeError(tail)
                    else:
                        log = (paths[i]/(stamp+".log")).read_text(errors="replace")
                        if p.returncode or len(rows(paths[i]))<limit or "RL0_COMPLETE" not in log:
                            raise RuntimeError(log[-1450:])
                        say(message(i,paths[i]))
                        del procs[i]
                s = mm4.status()
                secs = monotonic()-start
                mib = total/2**20
                print(stamp,round(secs,2),len(procs),round(mib),*s[:6],sep=",",file=monitor)
                warn = warn+1 if s[1]>=2 or s[2]>1 else 0
                if warn>=2 or s[1]>=3 or s[2]>=4 or s[4]-prior[4]>256 or s[3]-prior[3]>384:
                    say(f"Guard stop at {secs:.0f}s, thermal {s[1]}, pressure {s[2]}, swapouts {s[4]-prior[4]} MiB")
                    raise SystemExit(2)
                if secs-last>=10:
                    last=secs
                    say(f"{strftime('%H:%M:%S')}  MM-BF  target {limit} each  GPU {s[0]}%  {mib:.0f} MiB  pressure {s[2]}  thermal {s[1]}")
                    for i,path in paths.items():say(message(i,path))
                if procs:sleep(1)
    finally:
        for p in procs.values():
            if p.poll() is None:p.send_signal(signal.SIGINT)
        for p in procs.values():
            try:p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.terminate()
                p.wait(timeout=10)
        lock.close()

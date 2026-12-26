"""Guarded, resumable three-worker zero-to-Pro benchmark."""
import argparse
import csv
import fcntl
from hashlib import sha256
import json
from pathlib import Path
import signal
import subprocess
from time import monotonic,sleep,strftime
from mayhem.bf import league
from mayhem.bf.profiles import DB,create,name
from mayhem.bf.scores import save_stamp

mm4 = league.mm4
ROOT = mm4.ROOT
HERE = Path(__file__).resolve().parent


def done(folder):
    history = league.rows(folder)
    if not history or history[-1]["after"]<=1000:
        return False
    r = history[-1]
    stamp,skill = save_stamp(folder)
    assert stamp==r["after_save"] and skill==r["saved_skill"] and skill>1000
    return True


def main():
    p = argparse.ArgumentParser()
    p.add_argument("folder",type=Path)
    p.add_argument("--resume",action="store_true")
    p.add_argument("--first",action="store_true",help="stop the group after the first verified Pro save")
    args = p.parse_args()
    base = args.folder.resolve()
    if base.parent!=(ROOT/"build/bf").resolve() or args.folder.is_symlink() or base.exists()!=args.resume:
        p.error("use a fresh directory under build/bf, or --resume on this benchmark")
    manifests = ["bf/native.sha256","bf/apex.sha256","deterministic/results/controller.sha256",
                 "returns/results/frozen.sha256"]
    for manifest in manifests:
        subprocess.run(["shasum","-a","256","-c","mayhem/"+manifest],cwd=ROOT,
                       check=True,stdout=subprocess.DEVNULL)
    files = [ROOT/"mayhem"/m for m in manifests]+[HERE/"guest.py"]
    config = dict(arm="cycle5",from_skill=0,above=1000,
                  sources={str(f.relative_to(ROOT)):sha256(f.read_bytes()).hexdigest() for f in files})
    if not args.resume:
        base.mkdir()
        (base/"condition.json").write_text(json.dumps(config,indent=2)+"\n")
        for i in range(3):
            create(base/name(i),i)
    assert json.loads((base/"condition.json").read_text())==config
    lock = (base/"active.lock").open("a")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    todo = {}
    for i in range(3):
        path = base/name(i)
        assert not path.is_symlink() and (path/DB).is_file()
        if not done(path):
            todo[i] = path
        elif args.first:
            print(name(i),"is already above 1000.")
            return
    if not todo:
        print("All three saves already above 1000.")
        return
    health = mm4.status()
    if health[1]>=2 or health[2]!=1:
        raise SystemExit("Host under pressure")
    monitor = base/"host.csv"
    offset = 0.
    if monitor.exists() and monitor.stat().st_size:
        offset = float(monitor.read_text().splitlines()[-1].split(",")[1])
    stats = (base/"stats.txt").open("a",buffering=1)
    def say(line):
        print(line,flush=True)
        print(line,file=stats)
    league.mirror(base)
    proc,logs = {},{}
    warn = 0
    stamp = strftime("%Y%m%d-%H%M%S")
    with (base/"observer.csv").open("a") as stream:
        print(stamp,sha256((HERE/"panel.py").read_bytes()).hexdigest(),sep=",",file=stream)
    start = monotonic()-offset
    last = -10
    try:
        for k,(i,path) in enumerate(todo.items()):
            spec = league.child(path,i,"../pro/panel",BF_SLOT=str(i),BF_LIMIT="1000000",
                        BF_SWING="rapid",BF_SERVE="dic",DET_MODE="cycle5",RETURN_SOURCE="0",
                        DET_START=str(start))
            spec["args"][2] = f"sleep {k*5}\n"+spec["args"][2]
            logs[i] = path/(stamp+".log")
            with logs[i].open("x") as log:
                proc[i] = subprocess.Popen(**spec,stdout=log,stderr=log)
        with monitor.open("a",buffering=1) as stream:
            writer = csv.writer(stream,lineterminator="\n")
            while proc:
                total = 0
                t = monotonic()-start
                for i,child in list(proc.items()):
                    if child.poll() is None:
                        if mm4.host.process_sample(child.pid,mm4.buf):
                            total += mm4.buf[1]
                        if int(t)%5==0:
                            tail = logs[i].read_text(errors="replace")[-1600:]
                            if "Script stderr:" in tail or " FAIL " in tail:
                                raise RuntimeError(tail)
                    else:
                        tail = logs[i].read_text(errors="replace")[-2500:]
                        if child.returncode or "RL0_COMPLETE PRO" not in tail or not done(todo[i]):
                            raise RuntimeError(tail)
                        say(f"PRO {t:.1f}s "+league.message(i,todo[i]))
                        del proc[i]
                s = mm4.status()
                writer.writerow([stamp,round(t,3),len(proc),round(total/2**20),*s[:6]])
                warn = warn+1 if s[1]>=2 or s[2]>1 else 0
                if warn>=2 or s[1]>=3 or s[2]>=4 or s[4]-health[4]>256 or s[3]-health[3]>384:
                    say(f"Guard stop {t:.1f}s thermal {s[1]} pressure {s[2]}")
                    raise SystemExit(2)
                finished = args.first and len(proc)<len(todo)
                if t-last>=10 or not proc or finished:
                    last = t
                    say(f"{strftime('%H:%M:%S')}  cycle5   {t:.0f}s   Pro >1000   GPU {s[0]}%   {total/2**20:.0f} MiB   pressure {s[2]}   thermal {s[1]}")
                    for i in range(3):
                        say(league.message(i,base/name(i)))
                if finished:
                    break
                if proc:
                    sleep(1)
    finally:
        for child in proc.values():
            if child.poll() is None:
                child.send_signal(signal.SIGINT)
        for child in proc.values():
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.terminate()
                child.wait(timeout=10)
    (base/"wall.txt").write_text(f"{monotonic()-start:.4f}\n")


if __name__=="__main__":
    main()

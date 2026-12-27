"""One visible MM-4 worker and one fresh private Fern career."""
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

mm4 = league.mm4
HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    parser.add_argument("--resume",action="store_true")
    parser.add_argument("--matches",type=int,default=5,choices=range(1,51))
    args = parser.parse_args()
    out = args.out.resolve()
    if out.parent!=(mm4.ROOT/"build/bf").resolve() or out.exists()!=args.resume or args.out.is_symlink():
        parser.error("use a new directory under build/bf or --resume a macro run")
    for manifest in ("bf/native.sha256","deterministic/results/controller.sha256","bf/apex.sha256"):
        subprocess.run(["shasum","-a","256","-c","mayhem/"+manifest],cwd=mm4.ROOT,
                       check=True,stdout=subprocess.DEVNULL)
    files = [HERE/p for p in ("motion.py","guest.py","run.py")]
    config = dict(arm="macro",matches=args.matches,offset=0,
                  sources={p.name:sha256(p.read_bytes()).hexdigest() for p in files})
    for i in range(61):
        health = mm4.status()
        if health[1]<2 and health[2]==1:
            break
        if i%10==0:
            print("Waiting for normal pressure and temperature",health[:3],flush=True)
        sleep(2)
    else:
        raise SystemExit("Host still under pressure")
    path = out/league.name(0)
    if not args.resume:
        out.mkdir()
        (out/"condition.json").write_text(json.dumps(config,indent=2)+"\n")
        league.create(path,0)
    lock = (out/"active.lock").open("a")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    saved = json.loads((out/"condition.json").read_text())
    if (out/"initial-run.py").exists():
        saved["sources"]["run.py"] = config["sources"]["run.py"]
    assert saved==config and not path.is_symlink() and (path/league.DB).is_file()
    n = len(league.rows(path))
    if n>=args.matches:
        return
    total = 0.
    if (out/"host.csv").exists():
        total = float((out/"host.csv").read_text().splitlines()[-1].split(",")[0])
    (out/"stats.txt").touch()
    league.mirror(out)
    log = path/(strftime("resume-%Y%m%d-%H%M%S.log") if args.resume else "guest.log")
    with (out/"launches.csv").open("a") as stream:
        print(n+1,log.name,config["sources"]["run.py"],sep=",",file=stream)
    start = monotonic()-total
    spec = league.child(path,0,"../macro/guest",BF_SLOT="0",BF_LIMIT=str(args.matches),
                        BF_SWING="rapid",BF_SERVE="dic",DET_MODE="macro",DET_START=str(start))
    with log.open("x") as f, (out/"stats.txt").open("a",buffering=1) as stats, (out/"host.csv").open("a",buffering=1) as stream:
        child = subprocess.Popen(**spec,stdout=f,stderr=f)
        writer = csv.writer(stream,lineterminator="\n")
        warn = 0
        previous = -1
        try:
            while child.poll() is None:
                t = monotonic()-start
                mib = round(mm4.buf[1]/2**20) if mm4.host.process_sample(child.pid,mm4.buf) else 0
                s = mm4.status()
                writer.writerow([round(t,3),mib,*s[:6]])
                warn = warn+1 if s[1]>=2 or s[2]>1 else 0
                if warn>=2 or s[1]>=3 or s[2]>=4 or s[4]-health[4]>256 or s[3]-health[3]>384:
                    raise SystemExit(f"Guard stop {t:.1f}s thermal {s[1]} pressure {s[2]}")
                if int(t//10)!=previous:
                    previous = int(t//10)
                    line = f"{strftime('%H:%M:%S')}  WASD + fast serve  {t:.0f}s  {mib} MiB  "+league.message(0,path)
                    print(line,flush=True)
                    print(line,file=stats)
                    tail = log.read_text(errors="replace")[-2000:]
                    if "Script stderr:" in tail or " FAIL " in tail or t>args.matches*500:
                        raise RuntimeError(tail)
                sleep(1)
        finally:
            if child.poll() is None:
                child.send_signal(signal.SIGINT)
                try:
                    child.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    child.terminate()
                    child.wait(timeout=10)
        tail = log.read_text(errors="replace")[-2500:]
        if child.returncode or len(league.rows(path))!=args.matches or "RL0_COMPLETE BF" not in tail:
            raise RuntimeError(tail)
        print(league.message(0,path),flush=True)
        (out/"wall.txt").write_text(f"{monotonic()-start:.4f}\n")


if __name__=="__main__":
    main()

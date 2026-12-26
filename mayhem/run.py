"""Launch a deterministic, visible set of experimental workers. No policy or learning."""
import argparse
import gzip
import json
import os
from pathlib import Path
import socket
import subprocess
from time import monotonic

from rl4.pool import ROOT, Worker, finished, close
from mayhem.plan import STAGES, jobs
from mayhem.motion import burst


def launcher(script):
    source = (ROOT/"rl0/run.sh").read_text()
    flag = "Dolphin.Display.RenderToMain=True"
    assert source.count(flag)==1
    return ["sh","-c",source.replace(flag,"Dolphin.Display.RenderToMain=False"),"rl0/run.sh",script]


class Actor(Worker):
    # Reuse availability, visibility, startup and shutdown checks. The sealed worker
    # uses a policy-specific ABI, so these jobs carry only (checkpoint, waveform).
    def __init__(self,index):
        self.index = index
        self.sock,child = socket.socketpair()
        self.sock.settimeout(120)
        self.reader = self.sock.makefile("rb")
        with child:
            env = dict(os.environ,RL4_ID=str(index),RL4_FD=str(child.fileno()))
            self.proc = subprocess.Popen(launcher("mayhem/guest.py"),cwd=ROOT,env=env,
                            pass_fds=(child.fileno(),),stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT,text=True,start_new_session=True)
        self.path = Path(self.proc.stdout.readline().strip())
        print("Worker",index+1,self.path.name,flush=True)

    def stop(self):
        self.reader.close()
        self.sock.close()

    def dispatch(self,jobs):
        self.job = next(jobs,None)
        if self.job:
            self.sock.sendall(json.dumps(self.job).encode()+b"\n")
        return self.job is not None

    def result(self):
        line = self.reader.readline()
        if not line:
            raise RuntimeError(f"guest failed, see {self.path}/dolphin.log")
        r = json.loads(line)
        assert self.job==(r["key"],tuple(r["cmd"]))
        return r


def sweep(stage,workers,path,custom):
    tasks = jobs(stage,custom)
    queues = [iter([job for job in tasks if (int(job[0][1])-1)%len(workers)==w.index])
              for w in workers]
    live = [w for w in workers if w.dispatch(queues[w.index])]
    start = monotonic()
    count = 0
    with gzip.open(path,"xt",compresslevel=6) as log:
        while live:
            for w in finished(live):
                row = w.result()
                log.write(json.dumps(row,separators=(",",":"))+"\n")
                count += 1
                if count%32==0 or count==len(tasks):
                    log.flush()
                    print(stage,count,"/",len(tasks),round(count/(monotonic()-start),2),"episodes/s",flush=True)
                if not w.dispatch(queues[w.index]):
                    live.remove(w)
        assert len(tasks)==count


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=(*STAGES,"all","probe","adc","custom"))
    p.add_argument("--burst",metavar="SHAPE,DELAY,AMPLITUDE,HZ,XYZ,PHASE,VIS")
    p.add_argument("--out",type=Path,default=ROOT/"build/mayhem")
    p.add_argument("--workers",type=int,choices=range(1,5),default=4)
    args = p.parse_args()
    custom = None
    if args.stage=="custom":
        try:
            shape,d,a,f,axes,phase,n = (args.burst or "").split(",")
            custom = (shape,int(d),float(a),float(f),axes,float(phase),int(n))
            burst(shape,*custom[2:])
            if not 0<=custom[1]<210:
                raise ValueError("expected delay in [0,209]")
        except ValueError as exc:
            p.error(f"expected --burst pulse,0,32,10,+++,0,12 or similar ({exc})")
    elif args.burst:
        p.error("--burst requires custom")
    if args.stage in ("probe","adc"):
        subprocess.run(launcher("mayhem/"+args.stage+".py"),cwd=ROOT,check=True)
        return
    stages = STAGES if args.stage=="all" else (args.stage,)
    args.out.mkdir(parents=True,exist_ok=True)
    for stage in stages:
        if (args.out/(stage+".jsonl.gz")).exists():
            p.error("choose a fresh --out directory")
    workers = []
    try:
        for index in range(args.workers):
            workers.append(Actor(index))
        for worker in workers:
            worker.ready()
        for stage in stages:
            sweep(stage,workers,args.out/(stage+".jsonl.gz"),custom)
    finally:
        ok = close(workers)
    if not ok:
        raise RuntimeError("unclean worker exit")


if __name__=="__main__":
    main()

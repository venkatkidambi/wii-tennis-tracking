"""One socket pair and at most one in-flight episode per Dolphin process."""
import os
from pathlib import Path
import select
import signal
import socket
import subprocess
from rl4.common import ROOT, JOB, RESULT, TRACES, receive, read_header


class Worker:
    def __init__(self,index):
        self.index = index
        self.version = None
        self.sock,child = socket.socketpair()
        self.sock.settimeout(120)
        env = dict(os.environ,RL4_ID=str(index),RL4_FD=str(child.fileno()))
        # Batch mode hides the Qt main window. Keep every RL-0 flag except
        # the render destination so each worker has a visible game window.
        launcher = (ROOT/"rl0/run.sh").read_text()
        if launcher.count("Dolphin.Display.RenderToMain=True")!=1:
            raise RuntimeError("unexpected RL-0 launcher")
        launcher = launcher.replace("Dolphin.Display.RenderToMain=True","Dolphin.Display.RenderToMain=False")
        self.proc = subprocess.Popen(["sh","-c",launcher,"rl0/run.sh","rl4/worker.py"],cwd=ROOT,env=env,
                         pass_fds=(child.fileno(),),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                         text=True,start_new_session=True)
        child.close()
        self.path = Path(self.proc.stdout.readline().strip())
        self.trace = TRACES()
        self.rss = 0

    def ready(self):
        if self.sock.recv(1)!=b"R":
            raise RuntimeError("failed to boot "+str(self.path))

    def send(self,ticket,case,train,eps,uniform,seed,version,policy):
        sync = self.version!=version
        self.sock.sendall(JOB.pack(ticket,case,sync,int(train),eps,uniform,seed))
        if sync:
            self.sock.sendall(policy)
            self.version = version
        self.ticket = ticket

    def result(self):
        r = read_header(self.sock,RESULT)
        ticket,n,delay,reward,vis,tiled,planned,reset,elapsed,rss = r
        if ticket!=self.ticket or not 1<=n<=vis<=210 or reward not in (-1,1) or delay not in (-1,n-1):
            raise ValueError("invalid transition header")
        receive(self.sock,memoryview(self.trace).cast("B")[:48*(n+1)])
        self.rss = rss
        return r

    def stop(self):
        try:
            self.sock.sendall(JOB.pack(-1,0,0,0,0,0,0))
        except OSError:
            pass
        self.sock.close()

    def join(self):
        try:
            output = self.proc.communicate(timeout=15)[0]
        except subprocess.TimeoutExpired:
            os.killpg(self.proc.pid,signal.SIGTERM)
            output = self.proc.communicate(timeout=10)[0]
        if self.proc.returncode or "RL0_COMPLETE" not in output:
            print("Worker",self.index+1,self.path,output[-1300:],flush=True)
            return False
        return True


def finished(workers):
    live = {w.sock:w for w in workers}
    ready,_,_ = select.select(list(live),[],[],120)
    if not ready:
        raise TimeoutError("no completed episode in 120 seconds")
    return [live[s] for s in ready]


def close(workers):
    for w in workers:
        w.stop()
    return all([w.join() for w in workers])

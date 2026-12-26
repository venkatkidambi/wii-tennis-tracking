"""Visible native MM-2 gameplay or matched uncapped checkpoint replay."""
import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import subprocess
import tempfile
from time import monotonic

from mayhem.mm2.control import Config

ROOT = Path(__file__).resolve().parents[2]


def launch(bench):
    launcher = (ROOT/"rl0/run.sh").read_text()
    launcher = launcher.replace("Dolphin.Display.RenderToMain=True","Dolphin.Display.RenderToMain=False")
    assert "Dolphin.Display.RenderToMain=False" in launcher
    if not bench:
        launcher, sep, _ = launcher.partition('  > "$RL0_RUN/dolphin.log"')
        assert sep and launcher.rstrip().endswith("\\")
        launcher = launcher.rstrip()[:-1].replace('EmulationSpeed="0.0"','EmulationSpeed="1.0"')
        assert 'EmulationSpeed="1.0"' in launcher
    return ["sh","-c",launcher,"rl0/run.sh","mayhem/mm2/"+("bench" if bench else "live")+".py"]


def compare(env, folder, boots):
    if not (ROOT/"build/rl4/tile.dylib").is_file():
        raise RuntimeError("Missing original worker tiling library")
    folder.mkdir(parents=True,exist_ok=False)
    (folder/"config.json").write_text(env["MM2_CONFIG"]+"\n")
    procs = []
    start = monotonic()
    for i in range(min(4,len(boots))):
        group = boots[i::4]
        child = dict(env,MM2_TILE=str(i),MM2_OUT=str(folder),MM2_BOOTS=",".join(group))
        p = subprocess.Popen(launch(True),cwd=ROOT,env=child)
        procs.append(p)
        print("Visible worker",i+1,*group,flush=True)
    codes = [p.wait() for p in procs]
    if any(codes):
        raise RuntimeError(f"worker exits {codes}")
    wall = monotonic()-start
    print(f"Completed {len(boots)*32} trials in {wall:.2f}s including boot and shutdown")
    (folder/"wall.txt").write_text(f"{wall:.3f}\n")


def terminal(folder):
    fifo = folder/"telemetry"
    os.mkfifo(fifo)
    fd = os.open(fifo,os.O_RDWR|os.O_NONBLOCK)
    command = folder/"MM2.command"
    command.write_text("""#!/bin/sh
printf '\\033]0;MM-2 Tennis\\007\\033[8;10;108t\\033[3;6;32t'
exec cat "$(dirname "$0")/telemetry"
""")
    command.chmod(0o700)
    subprocess.run(["/usr/bin/open","-a","Terminal",str(command)],check=True)
    return fd


def play(env, mirror):
    with tempfile.TemporaryDirectory(prefix="mm2.",dir="/private/tmp") as temp:
        fd = terminal(Path(temp)) if mirror else None
        try:
            with subprocess.Popen(launch(False),cwd=ROOT,env=env,stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT,text=True,errors="replace") as p:
                started = failed = False
                for line in p.stdout:
                    if "Script stdout: MM2 " in line:
                        msg = line.split("Script stdout: MM2 ",1)[1].strip()
                        started = True
                        failed |= msg.startswith("FAIL")
                        print(msg,flush=True)
                        if fd is not None:
                            try:
                                os.write(fd,(msg+"\n").encode())
                            except BlockingIOError:
                                pass
                    elif "Script stderr:" in line or not started:
                        print(line.rstrip(),flush=True)
                if p.wait() or failed or not started:
                    raise SystemExit("MM-2 failed")
        finally:
            if fd is not None:
                os.close(fd)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--points",type=int,default=0,help="0 continues through match resets")
    p.add_argument("--terminal",action="store_true",help="mirror telemetry in Terminal.app")
    p.add_argument("--audit",action="store_true",help="also score live ball estimates independently")
    p.add_argument("--bench",type=Path,help="new directory for numerical checkpoint results")
    p.add_argument("--split",choices=("smoke","development","validation","all"),default="all")
    for field, default in asdict(Config()).items():
        p.add_argument("--"+field,default=default,type=type(default))
    args = p.parse_args()
    if args.points<0:
        p.error("points must be nonnegative")
    try:
        config = Config(**{k:getattr(args,k) for k in asdict(Config())})
    except ValueError as e:
        p.error(str(e))
    env = dict(os.environ,MM2_CONFIG=json.dumps(asdict(config)),MM2_POINTS=str(args.points),
               MM2_AUDIT=str(int(args.audit)))
    if args.bench:
        groups = dict(smoke=["T1"],development=["T1","T2","T3","T4"],validation=["V1","V2"])
        compare(env,args.bench.resolve(),groups.get(args.split,groups["development"]+groups["validation"]))
    else:
        play(env,args.terminal)


if __name__=="__main__":
    main()

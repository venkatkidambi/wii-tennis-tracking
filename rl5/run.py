"""Four visible native guests at most. One independent emulator boot per capture."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
from time import monotonic,sleep

from rl5.frozen import ROOT, verify

home = Path(os.environ.get("RL5_HOME",ROOT/"build/rl5")).resolve()


def launch(slot,mode,number):
    label = f"F{number}"
    env = dict(os.environ,RL4_ID=str(slot),RL5_MODE=mode,RL3_HOME=str(home),
               RL3_SPLIT="fresh",RL3_BOOT=str(number))
    source = (ROOT/"rl0/run.sh").read_text().replace(
        "Dolphin.Display.RenderToMain=True","Dolphin.Display.RenderToMain=False")
    p = subprocess.Popen(["sh","-c",source,"rl0/run.sh","rl5/guest.py"],cwd=ROOT,env=env,
                         stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    path = Path(p.stdout.readline().strip())
    print(mode,label,"worker",slot+1,path.name,flush=True)
    log = path/"dolphin.log"
    out = p.communicate()[0]
    if p.returncode or "RL0_COMPLETE" not in out or f"RL4_TILE {slot+1} 1" not in log.read_text(errors="replace"):
        raise RuntimeError(f"{label} failed in {path}\n{out[-1500:]}")
    folder = home/"library"/label
    cases = [c for c in json.loads((folder/"manifest.json").read_text())["cases"] if "state" in c]
    print("done",mode,label,len(cases),"incoming",flush=True)


def run():
    cli = argparse.ArgumentParser()
    cli.add_argument("mode",choices=("capture","evaluate"))
    cli.add_argument("boots",nargs="+",type=int)
    args = cli.parse_args()
    assert verify()==(60,58)
    if len(set(args.boots))!=len(args.boots) or min(args.boots)<1:
        raise ValueError("expected distinct positive boot numbers")
    if args.mode=="capture" and any((home/"library"/f"F{i}").exists() for i in args.boots):
        raise FileExistsError("choose new boot IDs")
    if args.mode=="evaluate":
        from rl5.seal import seal
        seal(home,args.boots)
    start = monotonic()
    def series(slot):
        if args.mode=="capture":
            sleep(2.1*slot)
        for number in args.boots[slot::4]:
            launch(slot,args.mode,number)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(series,range(min(4,len(args.boots)))))
    print(f"RL5_{args.mode.upper()}_PASS {monotonic()-start:.2f} s")


if __name__=="__main__":
    run()

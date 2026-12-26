"""Restore the actual scripted inputs preceding our-serve comparison points."""
import json
from pathlib import Path
import subprocess
import sys
from mayhem.returns.analysis import compare,read,save
from mayhem.returns.design import validation,CONTROL
from mayhem.returns.run import ROOT,freeze


def jobs(source):
    for j in validation(source):
        if "toss" not in j:
            continue
        # Take the actual input from the command journal. Do not derive
        # timing from contact, trajectory, score or the restored observer.
        profile,match,_ = j["key"].split("-")
        path = source/profile/"results.jsonl"
        log = json.loads(path.read_text().splitlines()[int(match)-1])
        toss, = [t for t in log["tosses"] if t["toss"]+8==j["toss"]["clock"][0]]
        assert 29<=toss["delay"]<=33 and toss["source"]+1==toss["toss"]+toss["delay"]
        yield dict(j,input_delay=toss["delay"])


def collect(source,out):
    from mayhem.mm4 import run as mm4
    subprocess.run(["shasum","-a","256","-c","mayhem/returns/results/frozen.sha256"],
                   cwd=ROOT,check=True,stdout=subprocess.DEVNULL)
    plan = list(jobs(source))
    for i,j in enumerate(plan):
        a = j["arms"]
        n = i%len(a)
        j["arms"] = a[n:]+a[:n]
    assert plan and not out.exists()
    src = freeze(["prefix.py","prefix_guest.py","motion.py","guest.py","run.py","design.py","results/selection.json"])
    mm4.run(out,min(3,len(plan)),plan,False,False,script="../returns/prefix_guest")
    (out/"sources.json").write_text(json.dumps(src,indent=2)+"\n")


def reconcile(source,first,second,out):
    # Preserve both raw sets. Replace every our-serve trial, for every arm,
    # before looking at any downstream comparisons.
    original = read(validation(source),[first])
    redo = list(jobs(source))
    replay = read(redo,[second])
    offsets = []
    for j in redo:
        k = j["key"]
        a,b = original[k,CONTROL],replay[k,CONTROL]
        offsets.append(dict(key=k,logged=j["input_delay"],truncated=a["delay"],replayed=b["delay"],
            original_matched=int(a["live"]==j["live"] and a["entry"]==j["entry"]),
            corrected_matched=int(b["live"]==j["live"] and b["entry"]==j["entry"])))
        assert offsets[-1]["corrected_matched"]
    save("toss-audit",offsets)
    out.mkdir(exist_ok=False)
    with (out/"worker0.jsonl").open("x") as stream:
        for pair,r in sorted(original.items()):
            print(json.dumps(replay.get(pair,r),separators=(",",":")),file=stream)
    (out/"sources.json").write_bytes((second/"sources.json").read_bytes())
    compare(source,[out])


if __name__=="__main__":
    mode,*args = sys.argv[1:]
    {"collect":collect,"merge":reconcile}[mode](*(Path(a).resolve() for a in args))

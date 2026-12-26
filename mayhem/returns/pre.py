"""Supplementary fresh matched long rallies from before the toss."""
from pathlib import Path
import json
import subprocess
import sys
from types import SimpleNamespace
from mayhem.returns.run import ROOT,freeze
from mayhem.returns.design import validation,CONTROL


def source(out):
    from mayhem.returns.league import play,league
    assert not out.exists()
    original = league.child
    def child(folder,worker,script,**opts):
        assert script=="../returns/live"
        return original(folder,worker,"../returns/pre_live",**opts)
    league.child = child
    play(out,SimpleNamespace(stage="source",resume=[],source=None,arm=CONTROL,matches=2))
    file = out/"condition.json"
    cfg = json.loads(file.read_text())
    cfg["sources"].update(freeze(["pre_live.py","pre.py","trace.py"]))
    file.write_text(json.dumps(cfg,indent=2)+"\n")


def replay(folder,out):
    from mayhem.mm4 import run
    jobs = validation(folder)
    assert jobs and all(j["kind"]=="late" for j in jobs)
    for i,j in enumerate(jobs):
        a = j["arms"]
        n = i%len(a)
        j["arms"] = a[n:]+a[:n]
    src = freeze(["pre.py","pre_guest.py","trace.py","motion.py","guest.py","design.py","results/selection.json"])
    run.run(out,min(3,len(jobs)),jobs,False,False,script="../returns/pre_guest")
    (out/"sources.json").write_text(json.dumps(src,indent=2)+"\n")


if __name__=="__main__":
    for name in ("bf/native.sha256","deterministic/results/controller.sha256","returns/results/frozen.sha256"):
        subprocess.run(["shasum","-a","256","-c","mayhem/"+name],cwd=ROOT,
                       stdout=subprocess.DEVNULL,check=True)
    mode,*args = sys.argv[1:]
    {"source":source,"replay":replay}[mode](*(Path(a).resolve() for a in args))

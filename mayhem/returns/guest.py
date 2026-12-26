"""Adapt the existing complete-point referee only in this worker."""
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
root = Path(os.environ["ROOT"])
sys.path.insert(0,str(root))
from mayhem.bf import native_guest as h
from mayhem.returns.motion import Return

original = h.point
library = h.sweep.library
sources = {j["key"]:j for j in h.sweep.jobs if "toss" in j}


def lookup(boot):
    if boot in sources:
        job = sources[boot]
        return root/job["folder"],dict(tosses={job["side"]:job["toss"]})
    return library(boot)


async def trial(env,job,arm):
    # Only the scripted toss history distinguishes a reception. All T1–T4
    # mid-rally starts also follow our own toss in the reconstructed prefix.
    ctrl = Return(arm,own_toss="boot" in job or "state" not in job)
    h.policy = lambda _:ctrl
    r = await original(env,job,arm)
    assert not ctrl.direct and ctrl.native==r["stats"]["gate"]
    r.update(approaches=ctrl.count,used=ctrl.used,kind=job["kind"],
             fifth=None if ctrl.fifth is None else ctrl.fifth+1-r["live"])
    return r


h.sweep.library = lookup
h.point = trial

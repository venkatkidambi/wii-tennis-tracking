"""Attach the three direct-input policies to the original native point referee."""
import json
import os
from pathlib import Path
import sys
from time import perf_counter_ns

sys.dont_write_bytecode = True
root = Path(os.environ["ROOT"])
sys.path[:0] = [str(root),str(root/"build/court")]
from mayhem.bf import native_guest as native
from mayhem.intercept.aim import AimView
from mayhem.intercept.predict import controller

selection = json.loads((root/"mayhem/intercept/results/selection.json").read_text())
sweep = native.sweep


class Observed:
    def __init__(self,arm):
        self.ctrl = controller(selection,arm)
        self.start = None
        self.cost = 0

    def step(self,scene):
        if self.start is None:
            self.start = scene.vi
        start = perf_counter_ns()
        result = self.ctrl.step(scene)
        self.cost += scene.extra_ns+perf_counter_ns()-start
        return result


async def run(env):
    with (native.out/f"worker{native.worker}.jsonl").open("x",buffering=1) as f:
        g = env._game
        for job in sweep.jobs:
            g.active = False
            g.key = None
            g.prefix.clear()
            if "boot" not in job:
                await (native.join.from_previous if "previous" in job else native.join.prepare)(g,job)
            g.opening_score = None
            def opening(frame,issued,obs):
                if g.preparing and g.opening_score is None and native.phase()==9:
                    g.opening_score = native.score()
            if "state" not in job and "boot" not in job:
                g.audit = opening
            for arm in job["arms"]:
                observed = Observed(arm)
                native.policy = lambda _: observed
                row = await native.point(env,job,arm)
                g.audit = None
                c = observed.ctrl
                # The referee's 'first' is the first non-neutral command.
                # Also retain the original visual trigger for matched checks.
                row.update(visual=[c.first[0]-observed.start,c.first[1]] if c.first else None,
                           decisions=c.decisions,eligible=c.eligible,skipped=getattr(c,"skips",0),
                           aim=c.trace[0] if c.trace else None,ns=observed.cost)
                assert row["stats"]["adc_diff"]==row["stats"]["clip_axes"]==0
                print(json.dumps(row,separators=(",",":"),allow_nan=False),file=f)
                print("Intercept",job["key"],arm,row["vis"],row["result"],row["won"],flush=True)


# Only in the isolated experiment's embedded interpreter.
sweep.game._factory = AimView
sweep.game._policy.close()
sweep.game._policy = run(sweep.court)

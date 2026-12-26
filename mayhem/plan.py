"""Schedules contain no memory, ball or outcome information. All starts are VI offsets."""
from itertools import product
import json
from pathlib import Path

CASES = ("T1R-17","T2L-18","T3R-18","T4L-17")
SHAPES = ("sine","triangle","pulse")
STAGES = ("strength","shape","spacing","comparison","rates","duration")


def grid(stage):
    if stage=="strength":
        yield ("neutral",0)
        for delay in (0,12,24,48,60):
            yield ("fixed",delay)
        for shape,a in product(SHAPES,(2,4,8,12,16,24,32,40,48,56,64,80)):
            yield (shape,0,a,10,"+++",0,12)
        yield ("fixed",0)
        for shape in SHAPES:
            yield (shape,0,32,10,"+++",0,12)
    elif stage=="shape":
        for shape in SHAPES:
            for f in (1,2,4,6,8,10,12,15,20,25,30):
                yield (shape,0,32,f,"+++",0,24)
            for direction in ("+00","0+0","00+","---","+-+","++0","0++"):
                yield (shape,0,32,10,direction,0,24)
            for phase in (.25,.5,.75):
                yield (shape,0,32,10,"+++",phase,24)
            for n in (1,2,3,4,6,8,12,48,96):
                yield (shape,0,32,10,"+++",0,n)
    elif stage=="spacing":
        yield ("fixed",0)
        for gap in (12,16,20,24,28,30,32,34,35,36,37,38,39,40,41,42,44,46,48,50,52,56,60):
            yield ("pair",0,gap)
    elif stage=="comparison":
        for delay in (0,24,48,60):
            yield ("fixed",delay)
            for shape in SHAPES:
                yield (shape,delay,32,10,"+++",0,12)
        for shape in SHAPES:
            yield (shape,0,32,10,"+++",0,96)
        yield ("neutral",0)
    elif stage=="rates":
        # Matched frequency grid at the same start across all training states.
        yield ("fixed",0)
        for shape,f in product(SHAPES,(10,12,15,20,25)):
            yield (shape,0,32,f,"+++",0,24)
    elif stage=="duration":
        yield ("pair",0,12)
        for shape in SHAPES:
            yield (shape,0,32,20,"+++",0,12)
    else:
        raise ValueError(stage)


def jobs(stage,custom=None):
    cases = CASES
    if stage in ("comparison","rates","duration"):
        # Only keys, including short and previously unreturnable trajectories.
        folder = Path(__file__).resolve().parents[1]/"rl3/results"
        cases = [c["key"] for i in range(1,5)
                 for c in json.loads((folder/f"T{i}/manifest.json").read_text())["cases"]
                 if "state" in c]
        assert len(cases)==32
    commands = (custom,) if custom is not None else tuple(grid(stage))
    return [(key,cmd) for key in cases for cmd in commands]

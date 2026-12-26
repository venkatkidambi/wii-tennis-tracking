"""Direction-only Rapid in the frozen DIC serve session."""
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(os.environ["ROOT"])))
from mayhem.bf import live
from mayhem.bf.scatter import Scatter


def new_point():
    # Match Wild's per-profile and per-point seed schedule, including resumes.
    stats = live.game.stats
    stats["seed_base"] = (int(os.environ["BF_SLOT"])+1)*1_000_000+len(live.game.history)*10_000
    stats["streams"] += 1
    return Scatter(stats["seed_base"]+stats["streams"])


assert live.swing=="rapid" and live.service=="dic"
live.policy = new_point
live.swing = "scatter"

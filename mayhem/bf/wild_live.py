"""Select randomized returns in the frozen DIC serve session before the first VI."""
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(os.environ["ROOT"])))
from mayhem.bf import live
from mayhem.bf.wild import Wild


def new_point():
    # One independent stream per point. The saved match ordinal allows resume.
    match = len(live.game.history)
    stats = live.game.stats
    base = (int(os.environ["BF_SLOT"])+1)*1_000_000+match*10_000
    stats["seed_base"] = base
    stats["streams"] += 1
    return Wild(base+stats["streams"])


# The original module registers its callback on import. It resolves its policy
# factory at service setup. Keep Rapid's positive/negative X command counters.
assert live.swing=="rapid" and live.service=="dic"
live.policy = new_point
live.swing = "wild"

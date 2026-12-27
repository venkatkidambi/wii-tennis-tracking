"""Free-running WASD chord. Input is elapsed emulated time only."""
from mayhem.bf.native_motion import CHORD

SLOT = 7_290_000  # 10 ms at 729 MHz
PERIOD = SLOT*len(CHORD)


def command(ticks):
    return CHORD[(ticks//SLOT)%len(CHORD)]

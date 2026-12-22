"""Felk extension of the unchanged Milestone 2 acquisition script."""
import os
import sys
from time import perf_counter_ns
from dolphin import event, memory

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["ROOT"])
import capture

VIEW, PROJ, VIEWPORT = 0x91BE4598, 0x91BE45C8, 0x91BE4674
rows = []


def read(addr, count):
    return tuple(memory.read_f32(addr+4*i) for i in range(count))


def camera():
    if capture.done or not capture.samples:
        return
    try:
        started = perf_counter_ns()
        vi = event.vi_info()[0]
        view = read(VIEW, 12)
        proj = read(PROJ, 16)
        viewport = read(VIEWPORT, 6)
        # Independent copies in MEM1. Fail closed if a camera slot changes.
        if view != read(0x803EFBD4, 12) or proj != read(0x803F01D4, 16):
            raise ValueError(f"Camera copies disagree at {vi}")
        if viewport != (0, 0, 640, 456, 0, 1) or proj[14:] != (-1, 0):
            raise ValueError(f"Unexpected viewport or projection at {vi}")
        rows.append((vi, *view, *proj, *viewport, perf_counter_ns()-started))
        if capture.frame == 3300+capture.end+3:
            cols = ["vi"] + [f"v{i}" for i in range(12)] + [f"p{i}" for i in range(16)]
            capture.save("camera.csv", " ".join(cols + ["left top width height near far read_ns"]), rows)
    except Exception as exc:
        capture.stop(f"CAMERA_FAIL {exc!r}")


event.on_frameadvance(camera)

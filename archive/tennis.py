"""RSPE01 Rev 1, single Guest A. Run only via run-tennis.sh in Felk Dolphin."""
import math
import os
import re
import struct
from time import perf_counter

from dolphin import controller, event, memory, savestate

run = os.environ["TENNIS_RUN"]
frame = 0
done = False
control = 3300
first_serve = control + 180
spacing = 960
swings = (32, 30, 30, 32)
traces = {}
selected = None

# End callback, pointer X, pointer Y. Title, Tennis, guest, safety, match setup.
menu = [(780, 0, 0), (960, -.39, .51), (1120, -.32, .22), (1300, -.4, .42),
        (1480, 0, -.7), (1750, 0, 0), (2100, 0, -.55), (2250, 0, -.4),
        (2400, 0, -.85), (2550, 0, .45), (2730, 0, .26), (3000, 0, 0)]


def position(a):
    return memory.read_f32(a), memory.read_f32(a + 4), memory.read_f32(a + 8)


def scan():
    """One toss snapshot. Verify this fork's MemoryManager::DoState layout."""
    start = perf_counter()
    state = savestate.save_to_bytes()
    header = struct.pack("<II?I?I", 0x2000000, 0x40000, False, 0, True, 0x4000000)
    ram = state.index(header + b"RSPE01\0\1") + len(header)
    exram = ram + 0x2000000 + 0x40000 + 8
    if state[exram - 8:exram] != b"B\0\0\0" * 2:
        raise ValueError("Unexpected RAM layout")
    for base, offset, size in [(0x80000000, ram, 24 << 20), (0x90000000, exram, 64 << 20)]:
        view = memoryview(state)[offset:offset + size]
        # First toss, +24. Big-endian Z in [122,124) starts with 42 f4..f7.
        for hit in re.finditer(rb"\x42[\xf4-\xf7]", view):
            k = hit.start() - 8
            if k < 0 or k % 4 or k + 12 > size:
                continue
            x, y, z = struct.unpack_from(">fff", view, k)
            if 15 < x < 45 and 18 < y < 32 and position(base + k) == (x, y, z):
                traces[base + k] = []
                if len(traces) > 256:
                    raise ValueError("Too many initial matches")
    print(f"Scan 88 MiB, {len(traces)} candidates in {perf_counter()-start:.3f}s")


def toss_only(points):
    x, y, z = zip(*points)
    return (max(x) - min(x) < 1 and max(z) - min(z) < 1 and
            27 < max(y) < 32 and 10 <= y.index(max(y)) <= 18 and
            y[-1] < 4 and len(set(points[-15:])) == 1)


def flight(points, swing):
    # Relative indices start at +6, after the held ball has been released.
    x, y, z = zip(*points)
    if not all(abs(a) < 220 and 0 <= b < 60 and abs(c) < 220 for a, b, c in points):
        return None
    dz = [b - a for a, b in zip(z, z[1:])]
    onset = next((i for i, d in enumerate(dz, 7) if d < -1), 0)
    crossings = [i for i, (a, b) in enumerate(zip(z, z[1:]), 7) if (a < 0) != (b < 0)]
    bounce = next((i for i in range(1, len(y) - 1) if y[i-1] > y[i] < y[i+1] and y[i] < 4), 0)
    if not (6 <= onset - swing <= 10 and 27 < max(y[:40]) < 32 and 120 < z[0] < 126):
        return None
    if not (crossings and 50 <= crossings[0] <= 63 and 60 <= bounce + 6 <= 72):
        return None
    if z[bounce] >= 0 or min(z) > -85 or x[0] * x[bounce] >= 0:
        return None
    if max(map(abs, dz)) > 8.5 or sum(abs(b - a) > 1.1 for a, b in zip(dz, dz[1:])) > 6:
        return None
    return x[0], onset, crossings, bounce + 6, max(map(abs, dz))


def paired(a):
    # Observed object back-reference and matching type words on the two copies.
    if not 0x9000124c <= a <= 0x93ffff84:
        return False
    obj = memory.read_u32(a + 0x78)
    return (obj == a - 0x1f8 and memory.read_u32(obj) == 0x803c40c8
            and memory.read_u32(obj - 0x1054) == memory.read_u32(obj))


def trial(n):
    global selected
    good = {a: result for a, v in traces.items() if (result := flight(v, swings[n]))}
    print(f"Serve {n+1}, swing +{swings[n]}, motion matches {[hex(a) for a in good]}")
    valid = [a for a in good if paired(a)]
    if len(valid) != 1:
        raise ValueError("No unique validated triplet")
    a = valid[0]
    lateral, onset, crossings, low, speed = good[a]
    print(f"Base {a:#010x}, pointer {memory.read_u32(a + 0x78):#010x}, "
          f"side {lateral:+.2f}, departure +{onset}, Z crossings {crossings}, "
          f"first bounce +{low}, peak |dZ| {speed:.3f}")
    if (lateral > 0) != (n % 2 == 0) or (selected is not None and a != selected):
        raise ValueError("Unexpected serve side or address change")
    selected = a
    # Two separate serves must pass before any subsequent observations are logged.
    if n == 1:
        print("Validated control and opposite-side serves")
    if n >= 2:
        with open(f"{run}/rally-{n+1}.csv", "x") as out:
            out.write("callback,serve_offset,x,y,z\n")
            for t, (x, y, z) in enumerate(traces[a], 6):
                out.write(f"{first_serve+n*spacing+t},{t},{x:.9g},{y:.9g},{z:.9g}\n")
    # Independently test all toss survivors on both sides before narrowing to one.
    if n == 0:
        for v in traces.values():
            v.clear()
        return
    traces.clear()
    traces[a] = []


def step():
    if frame == 1 and (memory.read_u32(0x80000000), memory.read_u32(0x80000004)) != (0x52535045, 0x30310001):
        raise ValueError("Expected RSPE01 revision 1")
    if frame < 3000:
        _, x, y = next(entry for entry in menu if frame < entry[0])
        controller.set_wiimote_pointer(0, x, y)
        press = frame % 30 < 6
        controller.set_wiimote_buttons(0, {"A": press, "B": press and (frame < 500 or 1470 < frame < 1650)})
        return
    controller.set_wiimote_pointer(0, 0, 0)
    if frame < first_serve:
        t = frame - control
        controller.set_wiimote_buttons(0, {"A": 0 <= t < 6, "B": False})
        if t == 24:
            scan()
        if 24 <= t <= 135:
            for a, v in traces.items():
                v.append(position(a))
        if t == 135:
            for a in list(traces):
                if toss_only(traces[a]):
                    traces[a].clear()
                else:
                    del traces[a]
            print(f"Toss-only matches {len(traces)}")
            if not traces:
                raise ValueError("No controlled toss detected")
        return
    n, t = divmod(frame - first_serve, spacing)
    controller.set_wiimote_buttons(0, {"A": t < 6, "B": False})
    dt = t - swings[n]
    if 0 <= dt < 13:
        v = 32 * math.sin(dt * 1.2)
        controller.set_wiimote_acceleration(0, v, v, v + 8)
    if 6 <= t <= 145:
        for a, v in traces.items():
            v.append(position(a))
    if t == 145:
        trial(n)
        if n == len(swings)-1:
            print("TENNIS_PASS")
            stop()


def stop():
    global done
    done = True
    os.kill(os.getpid(), 2)  # DolphinQt's SIGINT handler requests a normal shutdown.


def tick():
    global frame
    if done:
        return
    frame += 1
    try:
        step()
    except Exception as error:
        print(f"TENNIS_FAIL callback {frame}: {error!r}")
        stop()


event.on_frameadvance(tick)

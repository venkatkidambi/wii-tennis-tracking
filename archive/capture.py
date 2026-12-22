"""Felk's embedded Python, RSPE01 revision 1. Launch with run-capture.sh."""
import csv
import math
import os
import resource
import struct
import zlib
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter_ns as clock

from dolphin import controller, event, memory

run = os.environ["CAPTURE_RUN"]
mode = os.environ["MODE"]
swing = int(os.environ["SWING"])
start, end = -20, 160
ball = 0x9213AC30
frame = 0
done = False
samples = {}
draws = []
previous = None
writers = ThreadPoolExecutor(2) if mode in ("record", "probe") else None
pending = []
buffers = []
drain_ns = 0

# Same fresh-guest input route as Milestone 1.
menu = [(780, 0, 0), (960, -.39, .51), (1120, -.32, .22), (1300, -.4, .42),
        (1480, 0, -.7), (1750, 0, 0), (2100, 0, -.55), (2250, 0, -.4),
        (2400, 0, -.85), (2550, 0, .45), (2730, 0, .26), (3000, 0, 0)]


def png(name, w, h, rgb, scanlines):
    # PNG filter 0. Reuse the buffer when this job completes.
    stride = 3*w
    src = memoryview(rgb)
    for i in range(h):
        j = (stride+1)*i + 1
        scanlines[j:j+stride] = src[i*stride:(i+1)*stride]

    def chunk(tag, data):
        out.write(struct.pack(">I4s", len(data), tag))
        out.write(data)
        out.write(struct.pack(">I", zlib.crc32(data, zlib.crc32(tag))))

    with open(run + "/" + name, "xb") as out:
        out.write(b"\x89PNG\r\n\x1a\n")
        chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
        chunk(b"IDAT", zlib.compress(scanlines, 1))
        chunk(b"IEND", b"")
        return out.tell()


def complete():
    row, job, buffer = pending.pop(0)
    row[10] = job.result()
    buffers.append(buffer)


def stop(reason):
    global done
    done = True
    if writers:
        writers.shutdown()
    print(reason)
    os.kill(os.getpid(), 2)


def drawn(w, h, rgb, number, ticks):
    global previous
    now = clock()
    if done:
        return
    try:
        delivery = frame - 3300
        # VICallback passes scheduled ticks. CPU execution can run slightly late.
        source = next((k for k in range(delivery, delivery-8, -1)
                       if k in samples and 0 <= samples[k][1] - ticks < 10000), None)
        if source is None or number <= 0 or len(rgb) != w*h*3:
            raise ValueError((delivery, number, ticks, samples[delivery][:2], w, h))
        if (w, h) != (640, 456):
            raise ValueError("Resolution changed mid-trial")
        repeat = rgb == previous
        previous = rgb
        crc = f"{zlib.crc32(rgb):08x}"
        row = [number, ticks, source, delivery, now, w, h, crc, int(repeat), "", 0]
        if (mode == "record" and start <= delivery < end or
                mode == "probe" and (-2 <= source <= 12 or 35 <= source <= 47 or 62 <= source <= 70)):
            name = row[9] = f"frames/{number:06d}-{ticks}.png"
            if draws and draws[-1][9] == name:
                if not repeat:
                    raise ValueError("Conflicting RGB for a single XFB timestamp")
            else:
                # Immutable bytes are passed by reference. Bound queued work and block on saturation.
                if len(pending) == 3:
                    complete()
                buf = buffers.pop() if buffers else memoryview(bytearray((3*w+1)*h))
                pending.append((row, writers.submit(png, name, w, h, rgb, buf), buf))
        row.append(clock()-now)
        draws.append(row)
    except Exception as error:
        stop(f"CAPTURE_FAIL at draw {frame}: {error!r}")


def save(name, columns, rows):
    with open(run + "/" + name, "x", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(columns.split())
        writer.writerows(rows)


def finish():
    zs = [samples[k][-1] for k in range(6, 100)]
    if not (120 < zs[0] < 126 and min(zs) < -85 and 27 < max(samples[k][-2] for k in range(6, 42)) < 32):
        raise ValueError("Unexpected serve")
    if mode != "baseline" and not draws:
        raise ValueError("No rendered frames")
    save("samples.csv", "offset vi cpu_ticks start_ns x y z", ((k, *v) for k, v in samples.items()))
    save("draws.csv", "frame_id xfb_ticks source delivery received_ns width height crc32 same_rgb png bytes work_ns", draws)
    save("run.csv", "mode swing start end peak_rss_bytes drain_ns", [
        (mode, swing, start, end, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, drain_ns)])
    stop(f"CAPTURE_PASS {mode} {len(draws)} deliveries, {os.uname().machine}")


def step(now):
    global drain_ns
    if frame == 1 and (memory.read_u32(0x80000000), memory.read_u32(0x80000004)) != (0x52535045, 0x30310001):
        raise ValueError("Expected RSPE01 revision 1")
    if frame < 3000:
        _, x, y = next(entry for entry in menu if frame < entry[0])
        controller.set_wiimote_pointer(0, x, y)
        press = frame % 30 < 6
        controller.set_wiimote_buttons(0, {"A": press, "B": press and (frame < 500 or 1470 < frame < 1650)})
        return
    t = frame - 3300
    controller.set_wiimote_pointer(0, 0, 0)
    controller.set_wiimote_buttons(0, {"A": 0 <= t < 6, "B": False})
    if 0 <= t-swing < 13:
        v = 32 * math.sin((t-swing)*1.2)
        controller.set_wiimote_acceleration(0, v, v, v+8)
    if t < -80:
        return
    if t == -80 and mode != "baseline":
        event.on_framedrawn_with_info(drawn)
    if (memory.read_u32(ball+0x78) != ball-0x1f8 or memory.read_u32(ball-0x1f8) != 0x803c40c8
            or memory.read_u32(ball-0x124c) != 0x803c40c8):
        raise ValueError("Ball object identity changed")
    vi, ticks = event.vi_info()
    if samples and (samples[t-1][0]+1 != vi or ticks-samples[t-1][1] < 20000):
        raise ValueError("Ambiguous VI sequence")
    samples[t] = (vi, ticks, now, memory.read_f32(ball),
                  memory.read_f32(ball+4), memory.read_f32(ball+8))
    if t == end and pending:
        while pending:
            complete()
        drain_ns = clock()-now
    if t == end+4:
        finish()


def tick():
    global frame
    if done:
        return
    frame += 1
    try:
        step(clock())
    except Exception as error:
        stop(f"CAPTURE_FAIL at VI callback {frame}: {error!r}")


event.on_frameadvance(tick)

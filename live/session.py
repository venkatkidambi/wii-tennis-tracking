"""Felk • RGB and VI clock only. No frame recording, GUI polling or tracker queue."""
import csv
import os
import resource
import sys
import time
from dolphin import event

root = os.environ["ROOT"]
run = os.environ["M8_RUN"]
mode = os.environ["M8_MODE"]
record = mode in ("bench", "baseline", "validate")
sys.dont_write_bytecode = True
sys.path[:0] = [root+"/build/live", root]
import tennis_live as live
from acquisition import frames

if mode != "play":
    from benchmarks.guest import inputs

if mode == "validate":
    from ground_truth import reference   # optional one-way telemetry sink, never imported for play/bench
    import zlib

first, end = 5, 485
frame = 0
done = False
rows, gpu = [], []
stills = set()
bad = 0
clock = time.perf_counter


def stop(msg):
    global done
    done = True
    print(msg)
    os.kill(os.getpid(), 2)


def drawn(w, h, rgb, fid, ticks):
    global bad
    if done:
        return
    now = clock()
    try:
        # Require the exact one-VI handoff calibrated in M2, never "latest available".
        t = frame-3300
        timed = record and first <= t < end
        stamp = frames.source(w, h, rgb, ticks)
        if stamp is None:
            bad += int(timed)
            return
        vi, delivery_vi, origin = stamp
        x, y = -1, -1
        if t == first and mode != "play":
            # Original M7 B1 hand-selected query. Manual mode waits on this same frame.
            x, y = (-2,-1) if mode=="manual" else (344,370)
            if mode=="validate":
                live.test_click(x, y)
                x, y = -2, -1
        index = t-first if timed else -1
        result = live.frame(rgb, fid, ticks, vi, x, y, index)
        returned = clock()
        if timed:
            if result is None:
                bad += 1
                return
            crc = f"{zlib.crc32(rgb):08x}" if mode=="validate" else ""
            rows.append((index, fid, ticks, vi, delivery_vi, origin, now, returned, *result, crc))
            if mode=="validate" and index>=16 and result[1] not in stills:
                stills.add(result[1])
                with open(f"{run}/{result[1]}-{fid}.bgra","xb") as out:
                    out.write(live.preview(rgb, fid))
    except Exception as exc:
        stop(f"LIVE_FAIL draw {frame} {exc!r}")


def save(file, header, data):
    with open(run+"/"+file, "x", newline="") as f:
        writer = csv.writer(f,lineterminator="\n")
        writer.writerow(header.split())
        writer.writerows(data)


def finish():
    if not record:
        stop(f"LIVE_PASS {mode} ended")
        return
    stats = live.timings()
    save("frames.csv", "index fid ticks vi delivery_vi origin callback returned phase source u v diameter "
         "tracker_us points queued crc32 present gpu_s completed handler", (r+stats[r[0]] for r in rows))
    save("run.csv", "mode speed vis seconds cpu_seconds peak_rss bad", [
        (mode,os.environ["M8_SPEED"],end-first,elapsed,cpu,peak,bad)])
    save("gpu.csv","offset device_pct", gpu)
    if mode == "validate":
        reference.save(run)
    if mode != "baseline" and (not rows or rows[0][9]!="seed" or not any(s[2]>0 for s in stats)):
        raise RuntimeError("No successful seed or Metal GPU completions")
    stop(f"LIVE_PASS {mode} {len(rows)} callbacks, {sum(s[2]>0 for s in stats)} completed, "
         f"{sum(s[0]>0 for s in stats)} confirmed presentations, {bad} invalid")


def tick():
    global frame, start, start_cpu, elapsed, cpu, peak
    if done:
        return
    frame += 1
    now = clock()
    try:
        t = frame-3300
        if mode!="play":
            inputs(frame, t)
            if t < -80:
                return
        if mode!="baseline" and (frame==1 if mode=="play" else t==-80):
            frames.listen(drawn)
        vi = frames.advance(now)
        if mode=="play":
            return
        if mode=="validate" and -5<=t<end:
            reference.sample(vi)
        if t==first:
            start, start_cpu = now, time.process_time()
        if record and first<=t<end and (t-first)%6==0:
            gpu.append((t,live.gpu()))
        if t==end:
            elapsed, cpu = now-start, time.process_time()-start_cpu
            peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        if t==end+50:
            finish()
    except Exception as exc:
        stop(f"LIVE_FAIL tick {frame} {exc!r}")


if mode!="baseline":
    live.start()
print("M8",mode,os.uname().machine)
event.on_frameadvance(tick)

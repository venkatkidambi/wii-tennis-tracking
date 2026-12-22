"""Short control run for duplicate XFBs and compatibility with Felk's RGB API."""
import csv
import os
from dolphin import event

fields = []
rows = []
pair = {}
previous = None
done = False


def advance():
    global done
    if done:
        return
    if len(fields) == 480:
        done = True
        with open(os.environ["CAPTURE_RUN"] + "/startup.csv", "x", newline="") as out:
            writer = csv.writer(out)
            writer.writerow("callback source_callback frame_id xfb_ticks same_rgb legacy_match".split())
            writer.writerows(rows)
        valid = rows and not pair and all(r[-1] and r[1] for r in rows)
        print("CAPTURE_PASS startup" if valid else "CAPTURE_FAIL startup")
        os.kill(os.getpid(), 2)
        return
    fields.append(event.vi_info()[1])


def observe(w, h, rgb, *info):
    global previous
    if done:
        return
    pair[bool(info)] = ((w, h, rgb), info)
    if len(pair) < 2:
        return
    legacy, _ = pair.pop(False)
    current, (number, ticks) = pair.pop(True)
    source = [i for i, t in enumerate(fields, 1) if 0 <= t-ticks < 10000]
    rows.append((len(fields), source[0] if len(source) == 1 else 0,
                 number, ticks, int(current == previous), int(current == legacy)))
    previous = current


event.on_frameadvance(advance)
event.on_framedrawn(observe)
event.on_framedrawn_with_info(observe)

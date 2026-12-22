"""Check Felk capture files offline. Only the Python standard library is used."""
import csv
import statistics
import struct
import sys
import zlib
from collections import Counter
from pathlib import Path


def read(root, name):
    with (root / name).open(newline="") as file:
        return list(csv.DictReader(file))


def decode(path, row):
    # Only accept our writer's exact lossless RGB format.
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(path)
    i = 8
    for wanted in (b"IHDR", b"IDAT", b"IEND"):
        n, tag = struct.unpack_from(">I4s", data, i)
        j = i+8+n
        if tag != wanted or zlib.crc32(data[i+4:j]) != struct.unpack_from(">I", data, j)[0]:
            raise ValueError(path)
        if tag == b"IHDR":
            w, h = int(row["width"]), int(row["height"])
            if data[i+8:j] != struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0):
                raise ValueError(path)
        elif tag == b"IDAT":
            raw = zlib.decompress(data[i+8:j])
        i = j+4
    stride = 3*w+1
    if i != len(data) or len(raw) != h*stride or any(raw[::stride]):
        raise ValueError(path)
    rgb = b"".join(raw[k+1:k+stride] for k in range(0, len(raw), stride))
    if f"{zlib.crc32(rgb):08x}" != row["crc32"]:
        raise ValueError(f"RGB mismatch in {path}")
    return rgb


def synchronize(root, samples, images, hit, mode):
    # Fixed pixels, selected on the first raw probe. No image-derived positions.
    release = next(t for t in range(10) if float(samples[t]["y"]) > 5)
    markers = {}
    for d in images:
        source = int(d["source"])
        rgb = decode(root / d["png"], d)
        if (int(d["width"]), int(d["height"])) != (640, 456):
            raise ValueError("Expected raw 640x456 XFB")
        if 0 <= source <= 7 or 36 <= source <= 45:
            # Red at the toss, the old and new contact locations, and green at the shadow.
            markers[source] = (rgb[3*(370*640+345)], rgb[3*(228*640+346)],
                               rgb[3*(223*640+337)], rgb[3*(407*640+344)+1])
    visible = next(t for t in range(8) if markers[t][0] > 200)
    left = next(t for t in range(36, 46) if markers[t][1] < 160)
    arrived = next(t for t in range(36, 46) if markers[t][2] > 190)
    shadow = next(t for t in range(36, 46) if markers[t][3] > 160)
    lag = visible-release
    print(f"  toss {release} -> {visible}, departure {hit} -> {left}, new spot {arrived}, shadow {shadow}")
    if lag != 2 or (left, arrived, shadow) != (hit+lag,)*3:
        raise ValueError("Inconsistent pixel timing, refusing to label")
    if mode != "record":
        return
    # Require an uninterrupted flight window. Keep all the raw tables if this fails.
    rows = []
    for d in images:
        src, rx = int(d["source"]), int(d["delivery"])
        t = src-lag
        a, b, m = samples[src], samples[rx], samples[t]
        if rows and (int(a["vi"]) != int(rows[-1][2])+1 or
                     int(d["frame_id"]) != int(rows[-1][0])+1 or
                     (t >= release and int(d["same_rgb"]))):
            raise ValueError("Gap or repeat in flight, cannot extrapolate the calibrated lag")
        rows.append((d["frame_id"], d["xfb_ticks"], a["vi"], b["vi"], m["vi"], t,
                     m["x"], m["y"], m["z"], d["same_rgb"], d["crc32"], d["png"]))
    names = "frame_id xfb_ticks source_vi delivery_vi xyz_vi serve_offset x y z same_rgb crc32 png"
    path = root / "telemetry.csv"
    if path.exists():
        with path.open(newline="") as f:
            if list(csv.reader(f)) != [names.split()] + [list(map(str, r)) for r in rows]:
                raise ValueError("Existing telemetry differs")
    else:
        with path.open("x", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(names.split())
            writer.writerows(rows)
    print(f"  {len(rows)} synchronized rows verified in {path}")


def check(root):
    if (root / "startup.csv").exists():
        rows = read(root, "startup.csv")
        if not rows or any(r["legacy_match"] != "1" or not int(r["source_callback"]) for r in rows):
            raise ValueError("Legacy callback mismatch or ambiguous source")
        offsets = Counter(int(r["callback"])-int(r["source_callback"]) for r in rows)
        print(f"{root.name} 480 fields, {len(rows)} matching legacy and timestamped RGB pairs, "
              f"{len(set(r['frame_id'] for r in rows))} distinct IDs, "
              f"{len(set(r['xfb_ticks'] for r in rows))} distinct ticks, "
              f"{sum(int(r['same_rgb']) for r in rows)} equal to previous, delays {dict(offsets)}")
        return
    config, = read(root, "run.csv")
    start, end = int(config["start"]), int(config["end"])
    samples = {int(row["offset"]): row for row in read(root, "samples.csv")}
    draws = read(root, "draws.csv")
    mode = config["mode"]
    elapsed = (int(samples[end]["start_ns"]) - int(samples[start]["start_ns"])
               + int(config.get("drain_ns", 0))) / 1e9
    hits = [t for t in range(10, 60) if float(samples[t]["z"])-float(samples[t-1]["z"]) < -1]
    hit = hits[0]
    if not 6 <= hit-int(config["swing"]) <= 10:
        raise ValueError("Unexpected departure timing")
    print(f"{root.name} swing +{config['swing']} departure +{hit}, {end-start} VI in "
          f"{elapsed:.4f} s, {(end-start)/elapsed:.2f} VI/s, peak {int(config['peak_rss_bytes'])/2**20:.2f} MiB")
    if mode == "baseline":
        if draws:
            raise ValueError("Unexpected readbacks")
        return
    timed = [d for d in draws if start <= int(d["delivery"]) < end]
    latency, dispatch, work = [], [], []
    differences = Counter()
    ids = []
    for d in timed:
        src, receive = int(d["source"]), int(d["delivery"])
        ticks = int(d["xfb_ticks"])
        if [t for t, s in samples.items() if 0 <= int(s["cpu_ticks"])-ticks < 10000] != [src]:
            raise ValueError("No unique VI for timestamp")
        differences[receive-src] += 1
        ids.append(int(d["frame_id"]))
        latency.append((int(d["received_ns"])-int(samples[src]["start_ns"]))/1e6)
        dispatch.append((int(d["received_ns"])-int(samples[receive]["start_ns"]))/1e6)
        work.append(int(d["work_ns"])/1e6)
    print(f"  {len(ids)/elapsed:.2f} RGB/s, {len(ids)} callbacks, {len(set(ids))} unique IDs, "
          f"{sum(int(d['same_rgb']) for d in timed)} equal to previous, delays {dict(differences)}")
    for name, times in (("source to RGB", latency), ("dispatch", dispatch), ("work", work)):
        print(f"  {name} ms p50 {statistics.median(times):.3f} p95 "
              f"{statistics.quantiles(times, n=100, method='inclusive')[94]:.3f}")
    images = [d for d in draws if d["png"]]
    if mode == "record" and (images != timed or len(images) != end-start):
        raise ValueError("Incomplete recording")
    if mode in ("record", "probe"):
        synchronize(root, samples, images, hit, mode)
        print(f"  {len(images)} PNG matches, {sum(int(d['bytes']) for d in images)/2**20:.3f} MiB")


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        check(Path(arg))

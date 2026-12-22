"""Image-only replay. The two native processes receive the same raw pixels, once per image."""
import csv
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from time import perf_counter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "results"
BIN = ROOT / "build/m4/dic"
METHODS = ("translation", "scale")
# Hand-selected on each unmarked first visible image. The four tosses begin identically.
INPUTS = {k: (ROOT/f"milestone3/rally-{k}/frames", 3259, 344, 370) for k in "abc"}
INPUTS["d"] = (ROOT/"milestone2/sequence/frames", 3259, 344, 370)


def run(name, folder, first, x, y, repeats, out):
    images = sorted(folder.glob("*.png"))
    skip = next(i for i, p in enumerate(images) if int(p.name.split("-")[0]) == first)
    images = images[skip:]
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-threads", "1", "-pattern_type", "glob",
           "-i", str(folder/"*.png"), "-vf", f"trim=start_frame={skip}",
           "-threads", "1", "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"]
    results = []
    # Spool the small CSVs, never raw images. Each child has its own RSS and steady clock.
    with tempfile.TemporaryFile() as t, tempfile.TemporaryFile() as s:
        jobs = []
        try:
            for method, f in zip(METHODS, (t, s)):
                jobs.append(subprocess.Popen([str(BIN), method, str(x), str(y), str(repeats)],
                                              stdin=subprocess.PIPE, stdout=f, stderr=subprocess.PIPE))
            rgb = bytearray(640*456*3)
            start = perf_counter()
            with subprocess.Popen(cmd, stdout=subprocess.PIPE, env=dict(os.environ, LC_ALL="C")) as decode:
                for path in images:
                    if decode.stdout.readinto(rgb) != len(rgb):
                        raise ValueError(f"Incomplete RGB stream at {path}")
                    for proc in jobs:
                        proc.stdin.write(rgb)
                if decode.stdout.read(1) or decode.wait():
                    raise ValueError("Unexpected decoded length or FFmpeg failure")
            for proc in jobs:
                proc.stdin.close()
            for proc in jobs:
                if proc.wait():
                    raise RuntimeError(proc.stderr.read().decode())
            wall = perf_counter()-start
            for method, f, proc in zip(METHODS, (t, s), jobs):
                count, peak, image_bytes, tracker_bytes = map(int, proc.stderr.read().split(b","))
                f.seek(0)
                rows = list(csv.DictReader(f.read().decode().splitlines()))
                if len(images) != count or count != len(rows):
                    raise ValueError("Frame count mismatch")
                for i, (row, path) in enumerate(zip(rows, images)):
                    if int(row["index"]) != i:
                        raise ValueError("Broken sequence")
                    row.update(rally=name, frame_id=int(path.name.split("-")[0]), png=path.name)
                with (out/f"{name}-{method}.csv").open("w", newline="") as dest:
                    writer = csv.DictWriter(dest, ["rally","frame_id","png",*list(rows[0])[:-3]], lineterminator="\n")
                    writer.writeheader()
                    writer.writerows(rows)
                results.append((name, method, count, repeats, peak, image_bytes, tracker_bytes, wall))
            print(f"{name}  {len(images)} images  {wall:.3f} s for decode and both trackers")
        finally:
            for proc in jobs:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
    return results


if __name__ == "__main__":
    repeats = int(sys.argv[1]) if len(sys.argv)>1 else 1
    if not 1 <= repeats <= 31 or repeats % 2 == 0:
        raise ValueError("Use an odd repeat count from 1 to 31")
    OUT.mkdir(exist_ok=True)
    with (OUT/"resources.csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow("rally method images repeats peak_rss_bytes frame_bytes tracker_bytes shared_wall_s".split())
        for name, inputs in INPUTS.items():
            writer.writerows(run(name, *inputs, repeats, OUT))

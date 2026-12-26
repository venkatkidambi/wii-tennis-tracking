"""Stream archived RGB to the standalone tracker. Only frame IDs and pixels follow the seed."""
import argparse
import csv
import hashlib
from pathlib import Path
import struct
import subprocess
import tempfile
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BUILD = ROOT / "build/mm1"
GAPS = ((34, 46), (125, 137), (200, 212))
SINGLE = (16, 28)
MODES = ("clean", "masked", "hide_front", "hide_back")
GRAY = bytes([128]) * (640 * 456 * 3)
HEADER = ("clip,index,id,role,us,source,x,y,scale,hx,hy,hs,hzncc,hrgb,"
          "tx,ty,ts,tzncc,trgb\n")


def pixels(path):
    # The archived writer uses RGB8, one IDAT and filter 0.
    scan = zlib.decompress(path.read_bytes()[41:-16])
    if len(scan) != 1921 * 456 or any(scan[::1921]):
        raise ValueError(f"Unexpected PNG format in {path}")
    return b"".join(scan[j+1:j+1921] for j in range(0, len(scan), 1921))


def hide(rgb, box):
    # A fixed square around the manual seed during the opening stance.
    x, y, h = map(int, box)
    left, right = max(0, x-2*h), min(640, x+2*h)
    buf = bytearray(rgb)
    for row in range(max(0, y-2*h), min(456, y+2*h)):
        offset = 3*(640*row+left)
        buf[offset:offset+3*(right-left)] = GRAY[:3*(right-left)]
    return buf


def run(seed, mode, out, binary):
    clip, start, *boxes = seed
    start = int(start)
    paths = sorted((ROOT / "archive/milestone7/clips" / clip).glob("*.png"))
    if mode.startswith("hide_"):
        paths = paths[:SINGLE[1]+10]
    gaps = [(a, b) for a, b in GAPS if b + 10 <= len(paths)] if mode == "masked" else []
    ids = [int(p.name.split("-")[0]) for p in paths]
    if len(paths) <= start or ids != list(range(ids[0], ids[0]+len(paths))):
        raise ValueError(f"Missing or discontinuous clip {clip}")
    digest = hashlib.sha256()
    with tempfile.TemporaryFile(mode="w+t") as sink:
        with subprocess.Popen([binary, *boxes], stdin=subprocess.PIPE, stdout=sink,
                              stderr=subprocess.PIPE) as proc:
            try:
                for index in range(start, len(paths)):
                    rgb = (GRAY if any(a <= index < b for a, b in gaps)
                           else pixels(paths[index]))
                    if mode.startswith("hide_") and SINGLE[0] <= index < SINGLE[1]:
                        rgb = hide(rgb, boxes[:3] if mode == "hide_front" else boxes[6:9])
                    proc.stdin.write(struct.pack("<Q", ids[index]))
                    proc.stdin.write(rgb)
            except BrokenPipeError:
                pass
            finally:
                proc.stdin.close()
            log = proc.stderr.read().decode()
            if proc.wait():
                raise RuntimeError(f"{clip}: replay exit {proc.returncode} {log}")
        sink.seek(0)
        rows = 0
        for rows, line in enumerate(sink, 1):
            index = start + (rows-1)//2
            fid, role, _, values = line.split(",", 3)
            assert int(fid) == ids[index] and role == ("front" if rows % 2 else "back")
            digest.update(f"{fid},{role},{values}".encode())
            out.write(f"{clip},{index},{line}")
        assert rows == 2 * (len(paths)-start)
    return [mode, clip, len(paths)-start, int(log), digest.hexdigest()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clips", nargs="+")
    parser.add_argument("--out", type=Path, default=BUILD)
    parser.add_argument("--binary", type=Path, default=BUILD / "replay")
    parser.add_argument("--modes", nargs="+", choices=MODES, default=MODES)
    args = parser.parse_args()
    with (HERE / "seeds.csv").open() as f:
        seeds = list(csv.reader(f))[1:]
    if args.clips:
        seeds = [s for s in seeds if s[0] in args.clips]
        if len(seeds) != len(args.clips):
            parser.error("Unknown or duplicate clip")
    args.out.mkdir(parents=True, exist_ok=True)
    for mode in args.modes:
        with (args.out / f"{mode}.csv").open("w") as out, \
             (args.out / f"{mode}-runs.csv").open("w") as stats:
            out.write(HEADER)
            runs = csv.writer(stats, lineterminator="\n")
            runs.writerow(["mode", "clip", "frames", "rss_bytes", "output_sha256"])
            for seed in seeds:
                run_info = run(seed, mode, out, args.binary)
                runs.writerow(run_info)
                print(*run_info[:4], flush=True)


if __name__ == "__main__":
    main()


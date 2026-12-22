"""Check guest matrices against all perspective batches from the optional GX probe."""
from collections import Counter, defaultdict
from math import dist
from pathlib import Path
from statistics import median
from struct import Struct
import sys
from project import matrices, table, transform

# VI, draw index, position base, vertex count, matrix index, two scissor offsets,
# six raw perspective coefficients, six viewport registers, 3x4 model-view, last vertex.
batch = Struct("<7I27f")


def check(root):
    cameras = matrices(root)
    xyz = {int(r["vi"]): tuple(float(r[k]) for k in "xyz") for r in table(root / "samples.csv")}
    observed = defaultdict(list)
    exact_views = set()
    nearest = Counter()
    total = 0
    for a in batch.iter_unpack((root / "gx.bin").read_bytes()):
        vi = a[0]
        if vi > 3463:  # The final readback drain outlasts camera logging.
            continue
        m, p, _ = cameras[vi]
        if a[7:13] != tuple(p[i] for i in (0, 2, 5, 6, 10, 11)):
            raise ValueError(f"Projection mismatch at {vi}")
        if (a[13], a[14], a[16]-a[5], a[17]-a[6]) != (320, -228, 320, 228):
            raise ValueError(f"Viewport mismatch at {vi}")
        if a[19:31] == m:
            exact_views.add(vi)
        center = a[22:31:4]
        signature = (hex(a[2]), a[3], a[4])
        observed[vi].append((dist(transform(m, xyz[vi]), center), signature, center))
        total += 1
    selected = {}
    for vi, candidates in observed.items():
        error, key, center = min(candidates)
        if error < 1e-4:
            nearest[key] += 1
            selected[vi] = center
    print(root.name, total, "batches,", len(exact_views), "fields with exact view,", nearest)
    if exact_views != set(range(3295, 3464)):
        raise ValueError("Incomplete draw trace or missing exact camera match")
    if len(nearest) != 1 or set(selected) != set(range(3302, 3464)):
        raise ValueError("No single ball mesh across all released fields")
    for ball_delta, view_delta in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)):
        residuals = [dist(transform(cameras[t+view_delta][0], xyz[t+ball_delta]), selected[t])
                     for t in range(3343, 3445)]
        print(f"  XYZ {ball_delta:+} camera {view_delta:+} median {median(residuals):.8f} "
              f"max {max(residuals):.8f} game units")
    print("  max over all released fields", max(dist(transform(cameras[t][0], xyz[t]), c)
                                                 for t, c in selected.items()))


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        check(Path(arg))

"""Project the M2-verified telemetry and the same run's guest matrices. No image input."""
import csv
import math
import sys
from pathlib import Path


def table(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def matrices(root):
    result = {}
    for r in table(root / "camera.csv"):
        vi = int(r["vi"])
        m = tuple(float(r[f"v{i}"]) for i in range(12))
        p = tuple(float(r[f"p{i}"]) for i in range(16))
        vp = tuple(float(r[k]) for k in "left top width height near far".split())
        if vi in result or not all(map(math.isfinite, m+p)) or vp != (0, 0, 640, 456, 0, 1):
            raise ValueError(f"Invalid VI, matrices or raw viewport at {vi}")
        if any(p[i] for i in (1,3,4,7,8,9,12,13,15)) or p[14] != -1:
            raise ValueError("Unexpected GX perspective form")
        result[vi] = m, p, vp
    return result


def transform(m, xyz):
    x, y, z = xyz
    return tuple(m[i]*x + m[i+1]*y + m[i+2]*z + m[i+3] for i in (0, 4, 8))


def project(camera, xyz):
    m, p, (left, top, width, height, _, _) = camera
    x, y, z = transform(m, xyz)
    if z >= 0:
        return None, None, False
    nx, ny = (p[0]*x + p[2]*z)/-z, (p[5]*y + p[6]*z)/-z
    nz = (p[10]*z + p[11])/-z
    # GX 7/12 sample location, top-left pixel center (0,0). 1x uncropped XFB.
    u = left + width*(1+nx)/2 - 7/12
    v = top + height*(1-ny)/2 - 7/12
    return u, v, abs(nx) <= 1 and abs(ny) <= 1 and -1 <= nz <= 0


def export(root):
    cameras = matrices(root)
    rows = table(root / "telemetry.csv")
    release = next(int(r["serve_offset"]) for r in rows if float(r["y"]) > 5)
    for r in rows:
        vi = int(r["xyz_vi"])
        if vi+2 != int(r["source_vi"]) or vi+3 != int(r["delivery_vi"]):
            raise ValueError("Unexpected VI calibration")
        u, v, inside = project(cameras[vi], tuple(float(r[k]) for k in "xyz"))
        r.update(camera_vi=vi, u=u, v=v, in_frustum=int(inside),
                 released=int(int(r["serve_offset"]) >= release))
    with (root / "projected.csv").open("w", newline="") as out:
        writer = csv.DictWriter(out, rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{root.name} projected {len(rows)} fields, {sum(r['released'] for r in rows)} after release")


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        export(Path(arg))

"""Evaluate frozen image-only labels. This script never changes the projection."""
import csv
import math
import statistics as stats
from pathlib import Path
from project import matrices, project, table

here = Path(__file__).resolve().parent


def summary(name, rows):
    distances = [r["error_px"] for r in rows]
    du = stats.mean(r["du"] for r in rows)
    dv = stats.mean(r["dv"] for r in rows)
    print(f"{name:8} {len(rows):2}  mean {stats.mean(distances):.3f}  "
          f"median {stats.median(distances):.3f}  RMS {math.sqrt(stats.mean(x*x for x in distances)):.3f}  "
          f"p95 {stats.quantiles(distances, n=100, method='inclusive')[94]:.3f}  "
          f"max {max(distances):.3f}  signed ({du:+.3f}, {dv:+.3f})")


def evaluate(label, root):
    by_id = {r["frame_id"]: r for r in table(root / "projected.csv")}
    errors = []
    for a in table(here / f"annotations-{label}.csv"):
        r = by_id[a["frame_id"]]
        if any(a[k] != r[k] for k in ("xfb_ticks", "crc32", "serve_offset")):
            raise ValueError(f"Wrong recording for {label} frame {a['frame_id']}")
        du = float(r["u"]) - float(a["u_manual"])
        dv = float(r["v"]) - float(a["v_manual"])
        errors.append(dict(rally=label, **a, u=r["u"], v=r["v"], du=du, dv=dv,
                           error_px=math.hypot(du, dv)))
    summary(label, errors)
    return errors


def controls(errors):
    # Same labels and geometry. Change only the sampled field or freeze the view at release.
    cases = {"camera -1": [], "camera +1": [], "XYZ -1": [], "XYZ +1": [], "frozen": []}
    for label in "abc":
        root = here / f"rally-{label}"
        cameras = matrices(root)
        xyz = {int(r["vi"]): tuple(float(r[k]) for k in "xyz") for r in table(root / "samples.csv")}
        for row in errors:
            if row["rally"] != label:
                continue
            vi = 3300 + int(row["serve_offset"])
            for key, (cam, ball) in zip(cases, ((vi-1, vi), (vi+1, vi), (vi, vi-1),
                                                (vi, vi+1), (3302, vi))):
                uv = project(cameras[cam], xyz[ball])[:2]
                cases[key].append(math.dist(uv, (float(row["u_manual"]), float(row["v_manual"]))))
    for name, distances in cases.items():
        print(f"Control {name} mean {stats.mean(distances):.3f} px")


if __name__ == "__main__":
    errors = []
    for label in "abc":
        errors.extend(evaluate(label, here / f"rally-{label}"))
    summary("all", errors)
    summary("clear", [r for r in errors if r["visibility"] == "clear"])
    summary("post-hit", [r for r in errors if int(r["serve_offset"]) >= 44])
    controls(errors)
    with (here / "errors.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, errors[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(errors)

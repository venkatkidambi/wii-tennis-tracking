"""Offline join after image-only tracking. No reference data is handed to the tracker."""
import csv
import math
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "milestone4/results"
TOLERANCE = 3.0


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def save(name, rows):
    with (OUT/name).open("w", newline="") as f:
        w = csv.DictWriter(f, rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def join(name, method):
    rows = read(OUT/f"{name}-{method}.csv")
    truth = {}
    if name != "d":
        for r in read(ROOT/f"milestone3/rally-{name}/projected.csv"):
            if r["released"] == r["in_frustum"] == "1":
                truth[Path(r["png"]).name] = r
        if [r["png"] for r in rows] != list(truth):
            raise ValueError("Unexpected set or order of evaluation images")
    for i,row in enumerate(rows):
        if (row["status"]=="seed") != (i==0) or int(row["index"])!=i:
            raise ValueError("Expected a single seed at the start")
        ref = truth.get(row["png"])
        valid = row["status"] in {"ok", "recovered"}
        if ref and (ref["frame_id"]!=row["frame_id"] or
                    int(ref["xfb_ticks"])!=int(Path(row["png"]).stem.split("-")[1])):
            raise ValueError("Frame identity mismatch")
        error = ""
        if ref and valid:
            error = math.hypot(*(float(row[k])-float(ref[k]) for k in ("u","v")))
        result = ("seed" if not i else "unscored" if not ref else "rejected" if not valid
                  else "outlier" if error>TOLERANCE else "pass")
        row.update(method=method, ref_u=ref["u"] if ref else "", ref_v=ref["v"] if ref else "",
                   error_px=error, evaluation=result)
    return rows


def p95(v):
    return st.quantiles(v, n=100, method="inclusive")[94] if len(v)>1 else v[0]


def summary(method, label, rows, resources):
    timed = [r for r in rows if r["status"]!="seed"]
    e = [r["error_px"] for r in timed if r["error_px"]!=""]
    outliers = sum(r["evaluation"]=="outlier" for r in timed)
    n = len(timed)
    missing = sum(not r["u"] for r in timed)
    active = [float(r["us"]) for r in timed if r["status"]!="lost"]
    measured = all(r["evaluation"]!="unscored" for r in timed)
    rss = max(int(resources[r["rally"],method]["peak_rss_bytes"]) for r in timed)
    return dict(method=method,rally=label,frames=n,accepted=n-missing,abstained=missing,
                over_3px=outliers if measured else "", failure_pct=100*(missing+outliers)/n if measured else "",
                mean_px=st.mean(e) if e else "", rms_px=math.sqrt(st.mean(x*x for x in e)) if e else "",
                p95_px=p95(e) if e else "", max_px=max(e) if e else "",
                active_frames=len(active), active_mean_us=st.mean(active),active_p95_us=p95(active),
                all_mean_us=st.mean(float(r["us"]) for r in timed), peak_rss_mib=rss/2**20)


if __name__=="__main__":
    resources = {(r["rally"],r["method"]):r for r in read(OUT/"resources.csv")}
    combined, stats = [], []
    for method in ("translation","scale"):
        scored = []
        for name in "abcd":
            rows = join(name,method)
            stats.append(summary(method,name,rows,resources))
            combined.extend(rows)
            if name!="d":
                scored.extend(rows)
        stats.append(summary(method,"abc",scored,resources))
    save("frames.csv",combined)
    save("benchmark.csv",stats)
    for s in stats:
        print(" ".join(f"{v:.4f}" if isinstance(v,float) else str(v) for v in s.values()))
    shared = {}
    for r in combined:
        if r["error_px"]!="":
            shared.setdefault((r["rally"],r["png"]),{})[r["method"]]=r["error_px"]
    for method in ("translation","scale"):
        errors=[v[method] for v in shared.values() if len(v)==2]
        print(f"{method} common {len(errors)} mean {st.mean(errors):.4f} px")

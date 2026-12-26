"""Offline scoring on manual landmarks. Nothing here is imported by the tracker or replay."""
import argparse
import csv
from collections import Counter
import math
from statistics import mean
from pathlib import Path

from replay import BUILD, GAPS, HERE, MODES, SINGLE

ROLES = ("front", "back")


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def write(path, rows):
    with path.open("w") as f:
        out = csv.DictWriter(f, rows[0], lineterminator="\n")
        out.writeheader()
        for row in rows:
            out.writerow({k: round(v, 5) if isinstance(v, float) else v for k, v in row.items()})


def metrics(numbers):
    v = sorted(n for n in numbers if math.isfinite(n))
    if not v:
        return dict(n=0, mean=None, rms=None, p95=None, maximum=None)
    return dict(n=len(v), mean=mean(v), rms=math.sqrt(mean(x*x for x in v)),
                p95=v[math.ceil(.95*len(v))-1], maximum=v[-1])


def dist(row, xy, prefix=""):
    return math.hypot(float(row[prefix+"x"])-xy[0], float(row[prefix+"y"])-xy[1])


def center(row, who):
    return tuple((int(row[who+"h"+ax])+int(row[who+"t"+ax]))/2 for ax in "xy")


def score(tracks):
    heights = {(s["clip"], r): int(s[r[0]+"h"]) for s in read(HERE / "seeds.csv") for r in ROLES}
    last = {}
    for label in read(HERE / "labels.csv"):
        clip, i = label["clip"], int(label["index"])
        for role in ROLES:
            f = role[0]
            r = tracks[clip, i, role]
            expected = center(label, f)
            other = center(label, "b" if f == "f" else "f")
            error = dist(r, expected)
            alt = dist(r, other)
            # Compare assigned identity to the last identifiable sample, starting at seed.
            switch = wrong = False
            if min(error, alt) <= 10:
                wrong = alt < error
                switch = last.get((clip, role), False) != wrong
                last[clip, role] = wrong
            scale = float(r["scale"])*heights[clip, role]/int(label[f+"h"])
            yield dict(clip=clip, index=i, id=r["id"], role=role, source=r["source"],
                       mask=int(label[f+"mask"]), midpoint_px=error,
                       head_px=dist(r, (int(label[f+"hx"]), int(label[f+"hy"])), "h"),
                       torso_px=dist(r, (int(label[f+"tx"]), int(label[f+"ty"])), "t"),
                       size_pct=100*abs(scale-1), wrong_role=int(wrong), switch=int(switch),
                       unassigned=int(math.isfinite(error) and min(error, alt)>10))


def stress(data, lengths):
    clean = data["clean"]
    for clip, n in lengths.items():
        for a, b in (*GAPS, SINGLE):
            if b + 10 > n:
                continue
            for role in ROLES:
                single = (a, b) == SINGLE
                mode = "hide_"+role if single else "masked"
                masked = data[mode]
                leaked = sum(masked[clip, i, role]["source"] != "missing" for i in range(a, b))
                end = b+10 if single else min([c for c, d in GAPS if c >= b and d+10 <= n] + [n])
                other = "front" if role == "back" else "back"
                visible = sum(masked[clip, i, other]["source"] != "missing" for i in range(a, b))
                first = agree = delta = None
                for i in range(b, end):
                    row, ref = masked[clip, i, role], clean[clip, i, role]
                    if row["source"] == "missing":
                        continue
                    d = dist(row, (float(ref["x"]), float(ref["y"])))
                    if first is None:
                        first, delta = i-b+1, d
                    if d <= 5:
                        agree = i-b+1
                        break
                yield dict(clip=clip, role=role, mode=mode, begin=a, resume=b, blank_outputs=leaked,
                           teammate_outputs=visible,
                           first_visible_frame=first, delta_to_clean_px=delta, agree_frame=agree)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", default=BUILD)
    args = parser.parse_args()
    root = args.directory
    out = root / "tables"
    out.mkdir(exist_ok=True)
    runs = read(root / "clean-runs.csv")
    start = {s["clip"]: int(s["index"]) for s in read(HERE / "seeds.csv")}
    lengths = {s["clip"]: int(s["frames"])+start[s["clip"]] for s in runs}
    if lengths.keys() != start.keys():
        parser.error("Run all clips first")
    data = {}
    for mode in MODES:
        data[mode] = {(r["clip"], int(r["index"]), r["role"]): r
                      for r in read(root / f"{mode}.csv") if r["source"] != "seed"}
    clean, masked = data["clean"], data["masked"]
    assert clean.keys() == masked.keys() and len(clean) == 2*sum(n-start[k]-1 for k, n in lengths.items())
    samples = list(score(clean))
    write(out / "samples.csv", samples)
    counts = Counter(r["source"] for r in clean.values())
    print("Natural player frames", dict(counts), "coverage", 1-counts["missing"]/len(clean))
    print("Switches, wrong role, unmatched",
          *(sum(s[k] for s in samples) for k in ["switch", "wrong_role", "unassigned"]))
    groups = {"all": samples, **{r: [s for s in samples if s["role"] == r] for r in ROLES},
              "clear": [s for s in samples if not s["mask"]],
              "partial": [s for s in samples if s["mask"]],
              "boots_BCD": [s for s in samples if not s["clip"].startswith("A")]}
    scores = []
    for group, rows in groups.items():
        for field in ["midpoint_px", "head_px", "torso_px", "size_pct"]:
            m = metrics([s[field] for s in rows])
            scores.append(dict(group=group, metric=field, labels=len(rows), **m))
            if group == "all" or field == "midpoint_px":
                print(group, field, len(rows), m)
    write(out / "accuracy.csv", scores)
    print("Within 5px", sum(s["midpoint_px"] <= 5 for s in samples), "/", len(samples))
    summary, timing = [], []
    for clip, n in lengths.items():
        for role in ROLES:
            rows = [clean[clip, i, role] for i in range(start[clip]+1, n)]
            counts = Counter(r["source"] for r in rows)
            labels = [s for s in samples if (s["clip"], s["role"]) == (clip, role)]
            summary.append(dict(clip=clip, role=role, frames=len(rows),
                                **{k: counts[k] for k in ["both", "head", "torso", "reacquired", "missing"]},
                                labels=len(labels), switches=sum(s["switch"] for s in labels),
                                **metrics([s["midpoint_px"] for s in labels])))
    write(out / "clips.csv", summary)
    for mode in ("clean", "masked"):
        d = data[mode]
        for category in ("all", "both_paired", "other"):
            times = []
            for (c, i, role), r in d.items():
                if role == "back":
                    continue
                paired = r["source"] == d[c, i, "back"]["source"] == "both"
                if category == "all" or paired == (category == "both_paired"):
                    times.append(float(r["us"]))
            timing.append(dict(mode=mode, category=category, **metrics(times)))
            print(mode, category, "microseconds", timing[-1])
    write(out / "timing.csv", timing)
    print("Peak RSS bytes (clean)", max(int(r["rss_bytes"]) for r in runs))
    trials = list(stress(data, lengths))
    write(out / "blackouts.csv", trials)
    for mode in MODES[1:]:
        subset = [r for r in trials if r["mode"] == mode]
        print(mode, "hidden / teammate outputs", sum(r["blank_outputs"] for r in subset),
              sum(r["teammate_outputs"] for r in subset), "of", sum(r["resume"]-r["begin"] for r in subset))
        print("First output / agreement on visible frame number",
              Counter(r["first_visible_frame"] for r in subset), Counter(r["agree_frame"] for r in subset))
    manifest = [r for mode in MODES for r in read(root / f"{mode}-runs.csv")]
    write(out / "runs.csv", manifest)


if __name__ == "__main__":
    main()


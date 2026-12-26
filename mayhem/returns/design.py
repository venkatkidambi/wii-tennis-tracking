"""Frozen sampling and comparison design. Used only outside Dolphin."""
from pathlib import Path
import json
from mayhem.returns.motion import BASE,CONTROL
from mayhem.returns.run import ROOT,RESULTS,freeze


def arms():
    chosen = json.loads((RESULTS/"selection.json").read_text())
    rx,late = chosen["rx"],chosen["late"]
    return rx,late,rx+"+"+late


def records(folder):
    cfg = json.loads((folder/"condition.json").read_text())
    assert cfg["source"] and cfg["arm"]==CONTROL and cfg["sources"]==freeze(cfg["sources"])
    assert (folder/"wall.txt").exists()
    records = {}
    for path in sorted(folder.glob("*/starts.jsonl")):
        matches = list(map(json.loads,(path.parent/"results.jsonl").read_text().splitlines()))
        assert len(matches)==cfg["matches"]
        for line in path.read_text().splitlines():
            r = json.loads(line)
            k = r["key"]
            name,m,p = k.split("-")
            assert k not in records and name==path.parent.name and r["snapshot"]["name"]==k
            point = matches[int(m)-1]["points"][int(p)-1]
            assert all(point[a]==r[a] for a in ("live","won","served","opening","native","approaches","fifth"))
            assert point["vi"]-point["live"]==r["vis"]
            assert r["rx"] or r["late"]
            records[k] = r
    return records


def validation(folder):
    rx,late,both = arms()
    jobs = []
    for k,r in records(folder).items():
        path = folder/k.split("-")[0]
        job = dict(key=k,kind="late" if r["late"] else "rx",folder=str(path.relative_to(ROOT)),
                   live=r["live"],entry=r["entry"],arms=[CONTROL,BASE])
        if r["served"]:
            # On our own serve there is no first-reception substitution.
            job.update(boot=k,side="own",toss=r["snapshot"])
            job["arms"].append(late)
        else:
            job.update(state=r["snapshot"])
            job["arms"].extend([rx,late,both])
            # Secondary comparison with the best valid-opening count.
            if rx!="rx-r10":
                job["arms"].append("rx-r10")
        jobs.append(job)
    # Interleave profiles and prioritize long starts, then round-robin workers.
    return sorted(jobs,key=lambda j:(j["kind"]!="late",j["key"].split("-",1)[1],j["key"]))

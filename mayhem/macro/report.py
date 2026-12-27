"""Audit completed saves and compare equal-length openings of Fern's two careers."""
from collections import Counter
import csv
from hashlib import sha256
import json
from math import dist
from pathlib import Path
import sys
from mayhem.bf.scores import save_stamp
from mayhem.deterministic.league_report import scores
from mayhem.mm3.outcomes import validate

HERE = Path(__file__).resolve().parent


def audit(path,arm,n):
    rows = list(map(json.loads,(path/"results.jsonl").read_text().splitlines()))
    assert len(rows)>=n and rows[0]["before"]==0
    if arm=="macro":
        assert len(rows)==n
        starts = {1}
        launches = path.parent/"launches.csv"
        if launches.exists():
            starts.update(int(l[0]) for l in csv.reader(launches.read_text().splitlines()))
    assert save_stamp(path)==(rows[-1]["after_save"],rows[-1]["saved_skill"])
    for i,r in enumerate(rows[:n]):
        assert r["name"]=="Fern" and r["number"]==i+1
        assert r["swing"]==arm and r["service"]=="dic"
        assert r["before_save"]!=r["after_save"] and abs(r["after"]-r["saved_skill"])<1
        if i:
            assert r["before"]==rows[i-1]["after"] and r["before_save"]==rows[i-1]["after_save"]
        ps = r["points"]
        validate(ps,r["games"])
        assert r["won"]==int(sum(r["games"])==2)
        assert all(p["served"]==(p["before"][2]!=1) for p in ps)
        s = Counter(r["stats"])
        assert s["incoming"]==s["returns"]+s["miss"]+s["fault"]+s["opponent_error"]
        assert s["native_commands"]==s["native_verified"]==sum(p["native"] for p in ps)
        assert not s["commands"] and not any(p["direct"] for p in ps)
        assert s["serves"]==len(r["tosses"])==sum(p["served"] for p in ps)
        assert s["fast"]==sum(dist(t["origin"],t["end"])/3>6 for t in r["tosses"])
        if arm=="macro":
            if i+1 in starts:
                origin = ps[0]["first_tick"]
            assert r["origin"]==origin
            assert s["toss_frames"]==sum(t["delay"]+1 for t in r["tosses"])
            assert s["native_polls"]==sum(p["samples"] for p in ps)
            tails = {t["live"]:max(0,t["toss"]+t["delay"]+13-t["live"]) for t in r["tosses"]}
            for p in ps:
                assert p["first_tick"]>=r["origin"]
                assert p["samples"]==p["vi"]-p["live"]-(tails[p["live"]] if p["served"] else 0)
    return rows[:n]


def summarize(rows):
    s = scores(rows,1,"Fern",1)
    fields = ("matches match_w game_w games point_w points serve_w served receive_w received "
              "fast tosses first_return returns incoming faults misses opponent_errors native animations "
              "median_s p95_s active_s").split()
    return dict(arm=rows[0]["swing"],skill=rows[-1]["after"],**{k:s[k] for k in fields},
                service_games=sum(sum(r["games"][::2]) for r in rows),
                service_played=sum(len(r["games"][::2]) for r in rows),
                receive_games=sum(r["games"][1] for r in rows),
                opening_miss=sum(p["opening"]=="miss" for r in rows for p in r["points"]),
                opening_fault=sum(p["opening"]=="fault" for r in rows for p in r["points"]))


def report(base,folder):
    config = json.loads((base/"condition.json").read_text())
    for f,h in config["sources"].items():
        path = base/"initial-run.py" if f=="run.py" and (base/"initial-run.py").exists() else HERE/f
        assert sha256(path.read_bytes()).hexdigest()==h
    if (base/"launches.csv").exists():
        for _,log,h in csv.reader((base/"launches.csv").read_text().splitlines()):
            assert (base/"Fern"/log).is_file()
            assert sha256((HERE/"run.py").read_bytes()).hexdigest()==h
    matches,summary = [],[]
    for arm,path in (("macro",base),("cycle5",HERE.parents[1]/"build/bf/cycle5-pro")):
        rows = audit(path/"Fern",arm,config["matches"])
        summary.append(summarize(rows))
        for r in rows:
            matches.append(dict(match=r["number"],opponents=" / ".join(f"{a} {b}" for a,b in r["opponents"]),
                game_order="".join(map(str,r["games"])),gain=r["after"]-r["before"],
                **summarize([r])))
        if arm=="macro":
            print("Macro fields",sum(r["stats"]["native_polls"] for r in rows),
                  "serve tracking fields",sum(r["stats"]["toss_frames"] for r in rows))
    folder.mkdir(parents=True,exist_ok=True)
    for name,rows in (("matches",matches),("summary",summary)):
        with (folder/(name+".csv")).open("w") as f:
            writer = csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    print((folder/"summary.csv").read_text())


if __name__=="__main__":
    report(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE/"results")

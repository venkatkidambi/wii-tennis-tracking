"""Offline analysis of fresh saved careers. No access to the controller."""
from collections import Counter
from itertools import groupby
import json
from pathlib import Path
import sys

from mayhem.bf.native_report import OK
from mayhem.bf.profiles import name
from mayhem.bf.scores import save_stamp
from mayhem.deterministic.analysis import latency,table
from mayhem.mm3.outcomes import validate


def load_run(folder):
    condition = json.loads((folder/"condition.json").read_text())
    wall = float((folder/"wall.txt").read_text())
    profiles = []
    for index in range(3):
        who = name(index)
        path = folder/who
        rows = list(map(json.loads,(path/"results.jsonl").read_text().splitlines()))
        assert len(rows)==condition["matches"] and rows[0]["before"]==0
        last_stamp,raw = save_stamp(path)
        assert last_stamp==rows[-1]["after_save"] and raw==rows[-1]["saved_skill"]
        for i,r in enumerate(rows):
            assert r["name"]==who and r["number"]==i+1 and r["swing"]==condition["arm"]
            assert r["service"]=="dic" and abs(r["after"]-r["saved_skill"])<1
            if i:
                assert r["before"]==rows[i-1]["after"] and r["before_save"]==rows[i-1]["after_save"]
            assert r["before_save"]!=r["after_save"]
            validate(r["points"],r["games"])
            assert sum(r["games"])==1+r["won"] or (sum(r["games"])==0 and not r["won"])
            s = Counter(r["stats"])
            assert s["native_commands"]==s["native_verified"] and s["commands"]==s["adc"]
            assert s["fast"]==sum(t.get("speed",0)>6 for t in r["tosses"])
            assert s["serves"]==len(r["tosses"])
            assert all(p["vi"]>p["live"] for p in r["points"])
            assert 0<r["wall_to_finish"]<wall
        profiles.append(rows)
    return condition,wall,profiles


def scores(rows,wall,who,n):
    points = [p for r in rows for p in r["points"]]
    games = [g for r in rows for g in r["games"]]
    love = sum([p["won"] for p in ps]==[1]*4 for r in rows
               for _,ps in groupby(r["points"],key=lambda p:p["before"][2]))
    sweeps = sum(r["games"]==[1,1] for r in rows)
    s = Counter()
    for r in rows:
        s.update(r["stats"])
    gains = sum(r["after"]-r["before"] for r in rows)
    durations = [p["vi"]-p["live"] for p in points]
    m,p95 = latency(durations)
    return dict(arm=rows[0]["swing"],profile=who,skill_total=gains,
                wall_s=round(wall,3),gain_per_min_per_mii=round(60*gains/(n*wall),3),
                match_w=sum(r["won"] for r in rows),matches=len(rows),
                two_zero=sweeps,perfect=sum(len(r["points"])==8 and r["games"]==[1,1] for r in rows),
                game_w=sum(games),games=len(games),love_games=love,
                point_w=sum(p["won"] for p in points),points=len(points),
                serve_w=sum(p["served"] and p["won"] for p in points),served=sum(p["served"] for p in points),
                fast=s["fast"],tosses=s["serves"],unreturned=sum(p["unreturned"] for p in points),
                receive_w=sum(not p["served"] and p["won"] for p in points),
                received=sum(not p["served"] for p in points),
                first_return=sum(p["opening"] in OK for p in points if not p["served"]),
                returns=s["returns"],incoming=s["incoming"],faults=s["fault"],misses=s["miss"],
                opponent_errors=s["opponent_error"],median_s=m,p95_s=p95,
                direct=s["commands"],native=s["native_commands"],animations=s["animation0"]+s["animation1"],
                active_s=round(sum(r["seconds"] for r in rows),3),fields=sum(r["frames"] for r in rows))


def main(folders):
    groups,individual,matches = [],[],[]
    previous = None
    for folder in folders:
        condition,wall,batch = load_run(folder)
        if previous:
            assert previous["sources"]==condition["sources"] and previous["matches"]==condition["matches"]
        previous = condition
        all_rows = [r for profile in batch for r in profile]
        groups.append(scores(all_rows,wall,"all",len(batch)))
        for profile in batch:
            individual.append(scores(profile,wall,profile[0]["name"],1))
            for r in profile:
                matches.append(dict(arm=r["swing"],profile=r["name"],match=r["number"],
                    before=r["before"],after=r["after"],saved=r["saved_skill"],
                    opponents=" / ".join(f"{o} {l}" for o,l in r["opponents"]),
                    games="".join(map(str,r["games"])),won=r["won"],
                    points_w=sum(p["won"] for p in r["points"]),points=len(r["points"]),
                    elapsed_finish=round(r["wall_to_finish"],2)))
    table("live",groups)
    table("profiles",individual)
    table("matches",matches)
    print(*groups,sep="\n")


if __name__=="__main__":
    main([Path(f) for f in sys.argv[1:]])

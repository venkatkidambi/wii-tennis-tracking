"""Validate persistent private saves and summarize all scored points."""
from collections import Counter
import csv
from math import dist
from pathlib import Path
import sys

from mayhem.deterministic.league_report import load_run, scores
from mayhem.returns.analysis import save,arms,freeze,CONTROL,BASE,HZ


def main(dirs):
    runs,miis,matches,points = [],[],[],[]
    combined = arms()[-1]
    conditions = (CONTROL,combined,BASE) if len(dirs)==3 else (CONTROL,combined)
    for path,arm in zip(dirs,conditions,strict=True):
        cfg,wall,profiles = load_run(path)
        assert not cfg["source"] and cfg["arm"]==arm and cfg["sources"]==freeze(cfg["sources"])
        if arm==CONTROL:
            reference = cfg
        assert cfg["sources"]==reference["sources"] and reference["matches"]==cfg["matches"]
        rows = [r for profile in profiles for r in profile]
        stats = scores(rows,wall,"all",3)
        active = sum(r["seconds"] for r in rows)
        finish = sum(profile[-1]["wall_to_finish"] for profile in profiles)
        with (path/"host.csv").open() as f:
            host = list(csv.reader(f))
        for profile in profiles:
            miis.append(scores(profile,wall,profile[0]["name"],1))
        for r in rows:
            s = Counter(r["stats"])
            assert s["commands"]==0 and s["native_commands"]==sum(p["native"] for p in r["points"])
            tosses = {t["live"]:t for t in r["tosses"]}
            assert len(tosses)==sum(p["served"] for p in r["points"])
            common = dict(arm=arm,profile=r["name"],match=r["number"])
            matches.append(dict(**common,opponents=" / ".join(f"{n} {v}" for n,v in r["opponents"]),
                before=r["before"],after=r["after"],saved=r["saved_skill"],won=r["won"],
                games="".join(map(str,r["games"])),points=len(r["points"]),
                points_w=sum(p["won"] for p in r["points"]),seconds=round(r["seconds"],2),
                wall_to_finish=round(r["wall_to_finish"],2)))
            for i,p in enumerate(r["points"],1):
                t = tosses.get(p["live"])
                assert bool(t)==p["served"]
                if t:
                    assert dist(t["origin"],t["end"])/3==t["speed"]
                expected = []
                if arm==combined:
                    if not t and p["approaches"]:
                        expected.append(1)
                    if p["approaches"]>=5:
                        expected.append(5)
                assert p["used"]==expected
                assert (p["fifth"] is not None)==(p["approaches"]>=5)
                duration = p["vi"]-p["live"]
                points.append(dict(**common,point=i,serve=int(p["served"]),won=p["won"],
                    fields=duration,approaches=p["approaches"],first_return=p["opening"],
                    used=p["used"],native=p["native"],unreturned=int(p["unreturned"]),
                    speed=t["speed"] if t else "",dispatch=t["delay"] if t else "",
                    remaining=duration-p["fifth"] if p["fifth"] is not None else ""))
        current = [p for p in points if p["arm"]==arm]
        late = [p for p in current if p["remaining"]!=""]
        stats.update(late_n=len(late),late_w=sum(p["won"] for p in late),
            late_s=round(sum(p["remaining"] for p in late)/HZ,2),
            long_max_s=round(max(p["fields"] for p in current)/HZ,2),
            pooled_finish_rate=round(stats["skill_total"]*60/finish,2),
            active_rate=round(stats["skill_total"]*60/active,2),active_vi_s=round(stats["fields"]/active,2),
            thermal=max(int(r[5]) for r in host),pressure=max(int(r[6]) for r in host),
            peak_mib=max(int(r[3]) for r in host),swap_delta=float(host[-1][7])-float(host[0][7]))
        print(stats)
        runs.append(stats)
    for name,rows in (("live",runs),("profiles",miis),("matches",matches),("live-points",points)):
        save(name,rows)


if __name__=="__main__":
    main([Path(folder) for folder in sys.argv[1:]])

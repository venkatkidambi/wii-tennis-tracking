"""Offline sensitivity to long rallies, independent checks on own-serve telemetry."""
import csv
from math import dist
from pathlib import Path
import sys

from mayhem.deterministic.league_report import load_run, table


def main(folders):
    points,timing = [],[]
    for folder in folders:
        cfg,wall,profiles = load_run(folder)
        arm = cfg["arm"]
        with (folder/"host.csv").open() as f:
            host = list(csv.reader(f))
        gains = sum(profile[-1]["after"] for profile in profiles)
        elapsed = sum(profile[-1]["wall_to_finish"] for profile in profiles)
        fields = active = 0
        for profile in profiles:
            for r in profile:
                fields += r["frames"]
                active += r["seconds"]
                serve = {q["live"]:q for q in r["tosses"] if "live" in q}
                assert len(serve)==sum(p["served"] for p in r["points"])
                for i,p in enumerate(r["points"]):
                    toss = serve.get(p["live"])
                    assert bool(toss)==p["served"]
                    if toss:
                        assert dist(toss["origin"],toss["end"])/3==toss["speed"]
                    points.append(dict(arm=arm,profile=r["name"],match=r["number"],point=i+1,
                        game=p["before"][2]+1,serve=int(p["served"]),won=p["won"],
                        fields=p["vi"]-p["live"],approaches=p["approaches"],
                        native=p["native"],direct=p["direct"],opening=p["opening"],
                        unreturned=int(p["unreturned"]),dispatch=toss["delay"] if toss else None,
                        speed=toss["speed"] if toss else None))
        subset = [p for p in points if p["arm"]==arm]
        late = [p for p in subset if p["approaches"]>=5]
        timing.append(dict(arm=arm,skill=gains,wall_s=wall,per_mii_min=round(gains*20/wall,3),
            pooled_finish_min=round(gains*60/elapsed,3),active_only_min=round(gains*60/active,3),
            live_fields=sum(p["fields"] for p in subset),late_points=len(late),
            late_won=sum(p["won"] for p in late),late_fields=sum(p["fields"] for p in late),
            max_fields=max(p["fields"] for p in subset),vi_per_active_s=round(fields/active,2),
            peak_mib=max(int(r[3]) for r in host),thermal_max=max(int(r[5]) for r in host),
            pressure_max=max(int(r[6]) for r in host),swap_delta=float(host[-1][7])-float(host[0][7])))
    table("live-points",points)
    table("timing",timing)


if __name__=="__main__":
    main([Path(f) for f in sys.argv[1:]])

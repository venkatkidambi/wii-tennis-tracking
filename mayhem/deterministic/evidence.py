"""Reduce raw logs to auditable per-trial tables without game data or profiles."""
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

from mayhem.deterministic.analysis import DEST, HZ, OK, archived, data, group, table
from mayhem.deterministic.motion import BASE


def boot(k):
    return k[:2] if k[0]=="T" else k.split("-")[0]


def paired(rows,stage):
    keys = sorted({k for k,a in rows})
    blocks = sorted({boot(k) for k in keys})
    output = []
    for a in sorted({a for k,a in rows}-{BASE}):
        for b in ["all",*blocks]:
            sub = [k for k in keys if b=="all" or boot(k)==b]
            pairs = [(rows[k,a],rows[k,BASE]) for k in sub]
            w = Counter((x["won"],y["won"]) for x,y in pairs)
            output.append(dict(stage=stage,arm=a,source=b,n=len(pairs),
                      gain=w[1,0],loss=w[0,1],both_won=w[1,1],both_lost=w[0,0],
                      censored=sum(x["won"] is None or y["won"] is None for x,y in pairs),
                      time_delta_s=round(sum(x["vis"]-y["vis"] for x,y in pairs)/HZ,3),
                      first_changed=sum(x["outgoing"]!=y["outgoing"] for x,y in pairs)))
    return output


def main(root):
    old = archived()
    per_point,comparison,performance = [],[],[]
    for stage in ("screen","serve","dev","check"):
        d = root/stage
        source = json.loads((d/"sources.json").read_text())
        for name,digest in source.items():
            assert sha256((DEST.parent/name).read_bytes()).hexdigest()==digest
        rows = data(stage,[d])
        with (d/"host.csv").open() as f:
            host = list(csv.DictReader(f))
        wall = float((d/"wall.txt").read_text())
        performance.append(dict(stage=stage,workers=max(int(r["live"]) for r in host),trials=len(rows),
            elapsed_s=wall,peak_mib=round(max(float(r["footprint_mib"]) for r in host)),
            thermal_max=max(int(r["thermal"]) for r in host),pressure_max=max(int(r["pressure"]) for r in host),
            swap_delta_mib=float(host[-1]["swap_mib"])-float(host[0]["swap_mib"])))
        if stage=="screen":
            table("openings",[dict(key=k,arm=a,first=r["first"],result=r["result"],fields=r["vis"],
                  commands=r["commands"],outgoing=r["outgoing"]) for (k,a),r in sorted(rows.items())])
        elif stage=="serve":
            table("tosses",[dict(key=k,arm=a,dispatch=r.get("delay"),lead=r.get("lead"),
                  speed=r.get("speed"),result=r["result"],live=r.get("live"),origin=r.get("origin"),
                  xyz3=r.get("xyz3"),bounce=r.get("bounce"),reply=r.get("reply"))
                  for (k,a),r in sorted(rows.items())])
        else:
            comparison.extend(paired(rows,stage))
            for k in sorted({k for k,a in rows}):
                rows[k,"archived_rapid"] = old[k,"rapid"]
            for (k,a),r in sorted(rows.items()):
                s = Counter(r["stats"])
                per_point.append(dict(stage=stage,key=k,group=group(k),arm=a,won=r["won"],
                    fields=r["vis"],opening=r["result"],approaches=r.get("approaches"),
                    first_gate=r["first"],direct=r.get("direct"),native=r.get("native"),
                    returns=s["returns"],incoming=s["incoming"],faults=s["fault"],miss=s["miss"],
                    anim_front=s["animation0"],anim_back=s["animation1"],rails=s["rail_on"],
                    serve_delay=r.get("delay"),speed=r.get("speed"),after=r.get("after")))
    table("points",per_point)
    table("paired",comparison)
    table("workers",performance)


if __name__=="__main__":
    main(Path(sys.argv[1]))

"""Select a small timing and direction table on development shots only."""
from collections import Counter, defaultdict
import json
from mayhem.intercept.experiment import RESULT, OK, DEV, write
from mayhem.intercept.motion import DIRECTIONS
from mayhem.intercept.predict import delay

LEADS = (6,9,12,15)


def select(records):
    arms = defaultdict(dict)
    first = {}
    config = json.loads((RESULT/"wave.json").read_text())
    for r in records:
        key = r["key"]
        assert key.startswith(DEV)
        sign,shape,n,wait = r["arm"]
        assert (shape,n)==(config["shape"],config["length"])
        arms[key][sign,wait] = r
        aim = r["trace"][0][2] if r["trace"] else None
        assert first.setdefault(key,aim)==aim

    def score(fixed,left,right,lead):
        # Replay a constant arm's observed *opening* as a selection proxy.
        # Re-evaluate the actual causal policy in Dolphin before reporting.
        rows = []
        waits = 0
        for k,a in first.items():
            sign = fixed if not a or a[0]=="away" else left if a[2]<0 else right
            t = delay(a,lead) if lead else 0
            waits += t
            rows.append(arms[k][sign,t])
        return dict(fixed=fixed,left=left,right=right,lead=lead,
                    valid=sum(r["result"] in OK for r in rows),
                    faults=sum(r["result"]=="fault" for r in rows),delay_sum=waits)

    def best(values):
        return min(values,key=lambda v:(-v["valid"],v["faults"],v["delay_sum"]))

    fixed = [score(d,d,d,0) for d in DIRECTIONS]
    sign = best(fixed)["fixed"]
    timing = [score(sign,sign,sign,lead) for lead in LEADS]
    lead = best(timing)["lead"]
    mirrored = [score(sign,d,("+" if d[0]=="-" else "-")+d[1],lead) for d in DIRECTIONS]
    winner = best(mirrored)
    config.update({k:winner[k] for k in ("fixed","left","right","lead")})
    print("First gates",Counter(a[0] if a else "missing" for a in first.values()))
    print(best(fixed),best(timing),winner)
    write(RESULT/"selection-proxies.csv",fixed+timing+mirrored)
    (RESULT/"selection.json").write_text(json.dumps(config,indent=2)+"\n")

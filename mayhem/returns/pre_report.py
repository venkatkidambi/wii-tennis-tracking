"""Check field-by-field commands against source play and before each intervention."""
from pathlib import Path
import json
import sys
from mayhem.returns import analysis as a
from mayhem.returns.design import validation,CONTROL,BASE,arms
from mayhem.returns.run import RESULTS


def main(source,folder):
    a.RESULTS = RESULTS/"pre"
    a.RESULTS.mkdir(exist_ok=True)
    jobs = validation(source)
    d = a.read(jobs,[folder])
    late = arms()[1]
    traces,verified = [],[]
    for job in jobs:
        k = job["key"]
        name,m,i = k.split("-")
        log = json.loads((source/name/"results.jsonl").read_text().splitlines()[int(m)-1])
        p = log["points"][int(i)-1]
        b = d[k,CONTROL]
        for arm in (late,BASE):
            assert b["prefix"]==d[k,arm]["prefix"] and b["fifth"]==d[k,arm]["fifth"]
        match = (p["digest"]==b["digest"] and b["entry"]==job["entry"]
                 and b["live"]==p["live"] and b["vis"]==p["vi"]-p["live"] and b["won"]==p["won"])
        traces.append(dict(key=k,identical=int(match),source=p["digest"],replay=b["digest"],
                           same_until_fifth=int(p["prefix"]==b["prefix"]),fifth=b["fifth"]))
        if match and b["fifth"] is not None:
            verified.append(k)
    a.save("traces",traces)
    print(len(verified),"field-exact replays out of",len(traces))
    if verified:
        a.save("verified",a.summarize(d,"late",verified,[CONTROL,BASE,late]))
    a.compare(source,[folder])


if __name__=="__main__":
    main(*(Path(f).resolve() for f in sys.argv[1:]))

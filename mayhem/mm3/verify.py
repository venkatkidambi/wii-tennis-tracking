"""Check original outcomes, animation timelines and MM-2 trigger times offline."""
import gzip
import json
from pathlib import Path
import sys
from mayhem.mm3.report import records

MAYHEM = Path(__file__).resolve().parent.parent
PLAYERS = (0x91c21880,0x91c3c600)


def originals():
    index = {}
    for stage in ("comparison","rates","duration"):
        with gzip.open(MAYHEM/"results"/(stage+".jsonl.gz")) as f:
            for row in map(json.loads,f):
                shape,delay,*args = row["cmd"]
                if delay: continue
                if shape=="pair":
                    assert args==[12]
                    name = "fixed24"
                elif shape in ("fixed","neutral"):
                    name = shape
                elif args[:-1]==[32,20,"+++",0]:
                    name = shape if args[-1]==24 else shape+"12"
                else:
                    continue
                index[row["key"],name] = row
    for path in (MAYHEM/"mm2/results/paired").glob("T?.jsonl"):
        with path.open() as f:
            for row in map(json.loads,f):
                if row["mode"] in ("proximity","near_fixed"):
                    index[row["key"],"mm2" if row["mode"]=="proximity" else "near_fixed"] = row
    return index


def verify(folder):
    old = originals()
    compared = set()
    animations = triggers = 0
    for t,rows in records(folder):
        key = t["key"],t["arm"]
        if key[1] in ("near_triangle","near_pulse"): continue
        ref = old[key]
        assert t["success"]==(ref["reward"]>0) and t["reason"]==ref["reason"]
        assert (None if t["hitter"] is None else PLAYERS[t["hitter"]])==ref.get("hit",ref.get("hitter"))
        if "clips" in ref:
            assert t["vis"]==ref["n"] and int(rows[0]["vi"])==ref["vi"]-1
            for label,changes in zip(("fanim","banim"),ref["clips"]):
                changes = dict(changes)
                for i,r in enumerate(rows):
                    if i in changes:
                        code = set(changes[i])
                    assert int(r[label])==int({11,12}<=code)+2*int({8,9}<=code)
                    animations += 1
        else:
            assert t["vis"]==ref["frames"] and t["contact"]==ref["contact"]
            actual = [(int(r["vi"]),int(r["trigger"])) for r in rows if r["trigger"]]
            assert actual==[(a["vi"],int(a["role"]=="back")) for a in ref["triggers"]]
            triggers += len(actual)
        compared.add(key)
    assert len(compared)==(128 if any(k[1]=="fixed24" for k in compared) else 224)
    print(folder,len(compared),"unique case outcomes matched,",animations,
          "player-frame animation samples and",triggers,"triggers including repeats")


if __name__=="__main__":
    for folder in sys.argv[1:]:
        verify(Path(folder))

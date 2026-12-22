"""Verify local snapshots and summarize provenance without importing Dolphin."""
import hashlib
import json
from pathlib import Path
import sys
import zlib


def check(root):
    seen = set()
    records = []
    for path in sorted(root.glob("*/manifest.json")):
        boot = json.loads(path.read_text())
        group = boot["boot"]
        split = boot["split"]
        if group!=path.parent.name or split not in ("train","held"):
            raise ValueError("invalid boot group")
        if not group.isalnum() or [c["key"] for c in boot["cases"]]!=[group+"-17",group+"-20"]:
            raise ValueError("unexpected serve schedule")
        for meta in [boot["toss"]]+[c["state"] for c in boot["cases"] if "state" in c]:
            data = zlib.decompress((path.parent/(meta["name"]+".z")).read_bytes())
            digest = hashlib.sha256(data).hexdigest()
            if digest in seen or digest!=meta["sha256"] or len(data)!=meta["size"]:
                raise ValueError("duplicate or corrupt state")
            seen.add(digest)
            del data
        for c in boot["cases"]:
            if c["key"]!=f'{group}-{c["wait"]}':
                raise ValueError("case outside parent group or incorrect timing")
            if "state" in c:
                if c["state"]["name"]!=c["key"] or c["entry"][0] in (0,c["server"]):
                    raise ValueError("incorrect checkpoint or hitter")
                print(split,c["key"],"VI",c["state"]["clock"][0],
                      "xyz",*(round(v,2) for v in c["entry"][3:]),
                      "delta",*(round(v,2) for v in c["velocity"]))
            else:
                print(split,c["key"],c["exclusion"])
        records.append(boot)
    if {b["split"] for b in records}!={"train","held"}:
        raise ValueError("both partitions are required")
    print("Verified",len(seen),"unique checkpoints from",len(records),"boots")
    return records


if __name__=="__main__":
    if len(sys.argv)>1:
        check(Path(sys.argv[1]))
    else:
        records = check(Path("build/rl2/library"))
        original = Path(__file__).parent/"results/manifest.json"
        if records!=json.loads(original.read_text()):
            raise ValueError("local library differs from the archived experiment")
        print("Matches archived manifest")

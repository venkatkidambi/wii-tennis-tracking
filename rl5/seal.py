"""Check independence and seal the roster before assigning any controller outcomes."""
import hashlib
import json
from pathlib import Path
from rl5.frozen import ROOT, HASHES, verify


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def seal(home,boots):
    fixed,height = verify()
    previous = set()
    states = set()
    for p in (ROOT/"build/rl3/library").glob("*/manifest.json"):
        for c in json.loads(p.read_text())["cases"]:
            if "state" in c:
                previous.add(tuple(c["shot"]))
                states.add(c["state"]["sha256"])
    assert len(previous)==64
    shots = set()
    files = {}
    for i in boots:
        boot = f"F{i}"
        p = home/"library"/boot/"manifest.json"
        m = json.loads(p.read_text())
        assert m["split"]=="fresh" and m["boot"]==boot
        assert set(m["tosses"])=={"L","R"}
        files[boot] = digest(p)
        for c in m["cases"]:
            if "state" not in c:
                continue
            identity = tuple(c["shot"])
            sha = c["state"]["sha256"]
            if sha in states or identity in previous or identity in shots:
                raise ValueError("repeated source trajectory: "+c["key"])
            shots.add(identity)
            states.add(sha)
    if len(shots)<64:
        raise ValueError("fewer than 64 distinct shots")
    sources = dict(HASHES)
    for p in ("rl5/guest.py","rl5/evaluate.py","rl5/policy.py","rl5/frozen.py","rl5/storage.py","rl5/run.py","rl5/seal.py"):
        sources[p] = digest(ROOT/p)
    data = dict(fixed=fixed,vision=height,prior_shots=len(previous),cases=len(shots),
                sources=sources,manifests=files)
    path = home/"seal.json"
    if path.exists():
        if json.loads(path.read_text())!=data:
            raise RuntimeError("sealed study changed")
    else:
        path.write_text(json.dumps(data,indent=2)+"\n")
    print("Verified frozen controllers and",len(shots),"fresh trajectories in",len(boots),"boots")

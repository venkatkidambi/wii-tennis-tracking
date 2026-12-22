"""Reconstruct every score from a causal vector history and the measured swing grid."""
import csv
import gzip
import hashlib
import json
from types import SimpleNamespace
from rl3.controllers import act, DRAWS, SEED, random_delay

FIELDS = "u v d du dv dd ddu ddv tracking uncertain searching valid".split()


def collect(home):
    seal = json.loads((home/"seal.json").read_text())
    raw = {"seal":seal,"manifests":{},"traces":{}}
    for boot in seal["manifests"]:
        manifest = json.loads((home/"library"/boot/"manifest.json").read_text())
        raw["manifests"][boot] = manifest
        path = home/"results"/boot
        for c in manifest["cases"]:
            if "state" not in c:
                continue
            name = c["key"]
            with (path/(name+".csv")).open() as f:
                trials = list(csv.DictReader(f))
            with gzip.open(path/(name+".csv.gz"),"rt") as f:
                vectors = list(csv.DictReader(f))
            policy = json.loads((path/(name+".json")).read_text())
            raw["traces"][name] = dict(trials=trials,vectors=vectors,policy=policy)
    return raw


def verify_shot(c,boot,index,raw,native=None):
    trials,vectors,p = (raw[k] for k in ("trials","vectors","policy"))
    L = len(vectors)
    assert L==int(trials[0]["length"]) and len(trials)==L+2
    assert trials[0]["kind"]=="neutral" and trials[-1]["kind"]=="repeat"
    grid = {int(r["delay"]):r for r in trials[:-1]}
    assert set(grid)==set(range(-1,L)) and grid[-1]["reward"]=="-1"
    assert c["server"]==0x91C3C600 and p["start_vi"]==c["state"]["clock"][0]+2
    seed = SEED+300000+1000*int(boot[1:])+DRAWS*index
    rules = [["dqn",0],["vision",58],["fixed",60]]+[["random",random_delay(seed+i)] for i in range(DRAWS)]
    assert rules==p["rules"]
    delays = [-1]*len(rules)
    history = []
    for age,v in enumerate(vectors):
        x = tuple(float(v[k]) for k in FIELDS)
        assert int(v["age"])==age and int(v["frame"])==int(vectors[0]["frame"])+age
        assert not age or int(v["ticks"])>int(vectors[age-1]["ticks"])
        assert sum(x[8:11])==1 and x[11] in (0,1)
        q = (float(v["wait"]),float(v["swing"]))
        if native:
            native.action(("dqn",0),age,x)
            assert q==tuple(native.q)
        for i,(rule,param) in enumerate(rules):
            fire = q[1]>q[0] if i==0 else act(rule,param,age,x)
            if delays[i]<0 and fire:
                delays[i] = age
        history.append(SimpleNamespace(x=x,source=v["source"],wait=q[0],swing=q[1],margin=q[1]-q[0]))
    assert p["delays"]==delays and p["rewards"]==[int(grid[d]["reward"]) for d in delays]
    assert [int(t["delay"]) for t in trials if t["kind"]=="policy"]==sorted(set(delays)-{-1})
    rep = trials[-1]
    assert all(rep[k]==grid[delays[0]][k] for k in rep if k not in ("kind","ms","peak_bytes"))
    contacts,windows = {},{"front":[],"back":[]}
    for d,r in sorted(grid.items()):
        n = int(r["length"])
        assert d<n<=210 and int(r["reward"]) in (-1,1)
        assert (r["reward"]=="1")==(r["reason"] in ("live_landing","opponent_reply"))
        hitter = int(r["hitter"])
        if hitter:
            assert d>=0 and d<int(r["contact"])<=n
            assert hitter in (0x91C21880,c["server"])
            contacts[d] = "back" if hitter==c["server"] else "front"
        if r["reward"]=="1":
            windows[contacts[d]].append(d)
    hits = sorted(windows["front"]+windows["back"])
    decisions = {"dqn":[delays[0]],"vision":[delays[1]],"fixed":[delays[2]],"random":delays[3:]}
    wins = {k:[int(d in hits) for d in dd] for k,dd in decisions.items()}
    wins["oracle"] = [int(bool(hits))]
    return SimpleNamespace(key=c["key"],boot=boot,side=c["side"],gate=c["gate"],L=L,
           q=history,grid=grid,delays=decisions,wins=wins,windows=windows,contacts=contacts,hits=hits)


def audit(raw,native=None):
    seal = raw["seal"]
    states,shots,set_keys = set(),set(),set()
    output = []
    assert seal["fixed"]==60 and seal["vision"]==58
    for boot,sha in seal["manifests"].items():
        manifest = raw["manifests"][boot]
        assert hashlib.sha256((json.dumps(manifest,indent=2)+"\n").encode()).hexdigest()==sha
        assert manifest["split"]=="fresh" and manifest["boot"]==boot
        cases = [c for c in manifest["cases"] if "state" in c]
        for index,c in enumerate(cases):
            states.add(c["state"]["sha256"])
            shots.add(tuple(c["shot"]))
            set_keys.add(c["key"])
            output.append(verify_shot(c,boot,index,raw["traces"][c["key"]],native))
    assert len(output)==len(states)==len(shots)==len(set_keys)==seal["cases"]>=64
    assert set_keys==set(raw["traces"])
    return output

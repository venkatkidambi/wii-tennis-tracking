"""Offline comparison only. Replay outcomes never enter the command path."""
import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODES = ("fixed","vision","near_fixed","proximity")
HITTER = {0x91c21880:"front",0x91c3c600:"back",None:""}


def metrics(rows):
    starts = [t for r in rows for t in r["triggers"]]
    total = sum(r["frames"] for r in rows)
    refs, scored = (sum(r[k] for r in rows) for k in ("refs","scored"))
    ms = sum(r["ms"] for r in rows)
    contacts = [HITTER[r["hitter"]] for r in rows]
    late = sum(1 for r in rows for t in r["triggers"] if t["incoming"] and
               (r["contact"] is None or r["contact"]-t["age"]>33))
    return dict(mode=rows[0]["mode"],trials=len(rows),returns=sum(r["reward"]==1 for r in rows),
                faults=sum(r["reason"]=="fault" for r in rows),front_contacts=contacts.count("front"),
                back_contacts=contacts.count("back"),starts=len(starts),
                front_starts=sum(t["role"]=="front" for t in starts),
                back_starts=sum(t["role"]=="back" for t in starts),
                outgoing=sum(not t["incoming"] for t in starts),
                no_contact_33vi=late,
                no_contact=sum(r["contact"] is None and bool(r["triggers"]) for r in rows),
                no_attempt=sum(not r["triggers"] for r in rows),
                repeated=sum(len(r["triggers"])>1 for r in rows),
                cancelled=sum(r["aborted"] for r in rows),
                scored_starts=sum(t["err"] is not None for t in starts),
                wrong_starts=sum(t["err"] is not None and t["err"]>5 for t in starts),
                frames=total,front=sum(r["players"][0] for r in rows),back=sum(r["players"][1] for r in rows),
                refs=refs,ball_scored=scored,ball_wrong=sum(r["wrong"] for r in rows),
                ball_mean_px=round(sum(r["error_sum"] for r in rows)/max(scored,1),4),
                cpu_us=round(sum(r["compute_ns"] for r in rows)/total/1000,3),
                worker_vis_s=round(1000*total/ms,2))


def analyze(folder):
    cfg = json.loads((folder/"config.json").read_text())
    with (ROOT/"rl3/results/trajectories.csv").open() as f:
        original = {r["key"]:r for r in csv.DictReader(f) if r["split"] in ("train","validation")}
    trials = {}
    for log in sorted(folder.glob("*.jsonl")):
        with log.open() as f:
            for line in f:
                r = json.loads(line)
                key, mode = r["key"],r["mode"]
                assert key[:2]==log.stem and (key,mode) not in trials
                assert mode in MODES and r["reward"] in (-1,1) and key in original
                triggers = r["triggers"]
                if mode in ("fixed","vision"):
                    assert int(original[key][mode+"_wins"])==(r["reward"]==1)
                    assert int(original[key][mode+"_delays"])==(triggers[0]["age"] if triggers else -1)
                else:
                    for t in triggers:
                        assert t["source"] not in ("abstain","verified")
                        assert t["distance"]<=cfg[t["role"]]+.001 and t["closing"]>=cfg["speed"]-.01
                        if "growth" in cfg:
                            assert t["growth"]>=cfg["growth"]-.001
                    assert all(b["age"]-a["age"]>=cfg["cooldown"] for a,b in zip(triggers,triggers[1:]))
                trials[key,mode] = r
    assert trials
    keys = sorted({key for key,m in trials})
    assert len(keys)*4==len(trials)
    for split in ("T","V"):
        names = [key for key in keys if key.startswith(split)]
        if not names:
            continue
        summary = [metrics([trials[k,m] for k in names]) for m in MODES]
        print(folder,split,"paired cases",len(names))
        for r in summary:
            print(r["mode"],r["returns"],"returns",r["outgoing"],"outgoing /",r["starts"],"starts",r["cpu_us"],"us")
        with (folder/(split+"-summary.csv")).open("w") as f:
            w = csv.DictWriter(f,summary[0],lineterminator="\n")
            w.writeheader()
            w.writerows(summary)
        for m in MODES[:-1]:
            a = {k for k in names if trials[k,"proximity"]["reward"]==1}
            b = {k for k in names if trials[k,m]["reward"]==1}
            print(m,"both / burst only / baseline only / neither",len(a&b),len(a-b),len(b-a),len(names)-len(a|b))
    wall = float((folder/"wall.txt").read_text())
    print("Including startup, prefixes and restores",round(len(trials)/wall,2),"trials/s")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folders",nargs="+",type=Path)
    for path in p.parse_args().folders:
        analyze(path)

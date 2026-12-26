"""Recompute trial statistics from numerical records, including unfinished leagues."""
from pathlib import Path
from collections import Counter,defaultdict
from math import atan2, degrees, dist
import argparse
import csv
import json
from statistics import mean
from mayhem.mm3.outcomes import validate
from mayhem.bf.profiles import name

ROOT = Path(__file__).resolve().parents[2]


def rows(p):
    return [json.loads(s) for s in p.read_text().splitlines()] if p.exists() else []


def write(folder,filename,table):
    if not table:return
    folder.mkdir(exist_ok=True,parents=True)
    with (folder/filename).open("w") as f:
        w = csv.DictWriter(f,list(table[0]),lineterminator="\n")
        w.writeheader()
        for row in table:
            w.writerow({key:round(x,5) if isinstance(x,float) else x for key,x in row.items()})


def calibration(base,output):
    summary = []
    paired = []
    for stage in ("calibration","depth","gated"):
        data = rows(base/stage/"worker0.jsonl")
        if not data:continue
        groups = defaultdict(list)
        seen = {}
        for row in data:
            key = row["amp"],row["hold"],row["key"]
            if key in seen:
                assert seen[key]==row
                continue
            seen[key] = row
            groups[key[:2]].append(row)
        for (a,h),runs in sorted(groups.items()):
            summary.append(dict(stage=stage,amplitude=a,hold=h,shots=len(runs),
                                recognized=sum(any(t["events"]) for t in runs),
                                front=sum(len(t["events"][0]) for t in runs),
                                back=sum(len(t["events"][1]) for t in runs),
                                wins=sum(t["won"] for t in runs),
                                faults=sum(t["result"]=="fault" for t in runs),
                                clipped=sum(t["clipped"] for t in runs),
                                commands=sum(len(t.get("starts",[])) for t in runs) if stage=="gated" else None))
        if stage=="gated":
            with (ROOT/"mayhem/mm3/results/checkpoints/details.csv").open() as f:
                refs = {r["key"]:r for r in csv.DictReader(f) if r["arm"]=="mm2"}
            for t in groups[38,1]:
                old = refs[t["key"]]
                paired.append(dict(key=t["key"],won=t["won"],reference_won=old["won"],
                                   start=t["starts"][0][0] if t["starts"] else None,
                                   first_animation=min(sum(t["events"],[]),default=None),
                                   reference_contact=old["contact"],commands=len(t["starts"])))
    write(output,"calibration.csv",summary)
    write(output,"paired.csv",paired)
    trials = rows(base/"rapid/worker0.jsonl")
    if trials:
        baseline = {t["key"]:t for t in rows(base/"gated/worker0.jsonl")
                    if (t["amp"],t["hold"])==(38,1)}
        assert len(baseline)==32
        tests = defaultdict(dict)
        shot_rows = []
        for t in trials:
            group = tests[t["amp"],t["hz"]]
            assert t["key"] not in group
            group[t["key"]] = t
            old = baseline[t["key"]]
            assert t["starts"][:1]==old["starts"][:1]
            first,role = t["starts"][0] if t["starts"] else (None,None)
            shot_rows.append(dict(key=t["key"],amplitude=t["amp"],hz=t["hz"],
                                  first_step=first,role=role,cycle_return=old["won"],rapid_return=t["won"],
                                  outcome=t["result"],commands=len(t["starts"]),
                                  front_onsets=len(t["events"][0]),back_onsets=len(t["events"][1])))
        comparison = []
        for (amp,hz),group in sorted(tests.items()):
            assert group.keys()==baseline.keys()
            trials = list(group.values())
            comparison.append(dict(amplitude=amp,hz=hz,shots=len(group),
                returns=sum(t["won"] for t in trials),
                faults=sum(t["result"]=="fault" for t in trials),
                gained=sum(t["won"]>baseline[t["key"]]["won"] for t in trials),
                lost=sum(t["won"]<baseline[t["key"]]["won"] for t in trials),
                recognized=sum(any(t["events"]) for t in trials),
                commands=sum(len(t["starts"]) for t in trials),
                clipped=sum(t["clipped"] for t in trials)))
        write(output,"rapid.csv",comparison)
        write(output,"rapid-shots.csv",shot_rows)


def randomized_shots(base,output,variant):
    folder = base/(variant+"-shots")
    if not (folder/"wall.txt").exists():return
    shots = defaultdict(dict)
    trials = rows(folder/"worker0.jsonl")
    for t in trials:
        group = shots[t["key"]]
        assert group.setdefault(t["seed"],t)==t,("seed replay mismatch",t["key"])
    assert len(shots)==32 and len(trials)==100
    table = []
    for key,group in shots.items():
        assert len(group)==3 and None in group
        for seed,t in group.items():
            if variant=="scatter":
                assert t["starts"][:1]==group[None]["starts"][:1],("trigger changed",key)
            angle = None
            if len(t["outgoing"])==2:
                a,b = t["outgoing"]
                angle = degrees(atan2(b[0]-a[0],a[2]-b[2]))
            table.append(dict(key=key,mode="rapid" if seed is None else variant,seed=seed,
                              commands=len(t["starts"]),clipped=t["clipped"],
                              animated=int(any(t["events"])),result=t["result"],won=t["won"],
                              heading_deg=angle))
    write(output,variant+"-shots.csv",table)
    for mode in ("rapid",variant):
        group = [r for r in table if r["mode"]==mode]
        print(mode,sum(r["won"] for r in group),"/",len(group),"returns,",
              sum(r["clipped"] for r in group),"clipped")


def rally_shots(base,output):
    folder = base/"rally-shots"
    if not (folder/"wall.txt").exists():return
    # The direction-only experiment includes the original Rapid controls.
    controls = {r["key"]:r for r in rows(ROOT/"mayhem/bf/results/scatter-shots/worker0.jsonl")
                if r["seed"] is None}
    trials = rows(folder/"worker0.jsonl")
    unique = {}
    for t in trials:
        key,n = t["key"],t["approach"]
        assert unique.setdefault((key,n),t)==t,("replay changed",key,n)
        if n==1:
            assert all(t[k]==v for k,v in controls[key].items() if k!="seed"),("Rapid mismatch",key)
    assert len(trials)==132 and len(controls)==32
    assert set(unique)=={(k,n) for k in controls for n in (1,6,11,16)}
    table = []
    for (key,n),t in unique.items():
        counts = Counter(mode for _,mode in t["modes"])
        assert [[i,int(mode=="back")] for i,mode in t["modes"] if mode!="wait"]==t["starts"]
        table.append(dict(key=key,approach=n,seed=t["seed"],won=t["won"],result=t["result"],
                          rapid_won=controls[key]["won"],clipped=t["clipped"],commands=len(t["starts"]),
                          early=counts["early"],back=counts["back"],scatter=counts["scatter"],
                          late=counts["late"],wait=counts["wait"]))
    write(output,"rally-shots.csv",table)
    for n in (1,6,11,16):
        group = [t for t in table if t["approach"]==n]
        print("Rally stage",n,sum(t["won"] for t in group),"/ 32 returns")


def serves(base,output):
    table = []
    for stage in ("serve","apex"):
        counts = Counter()
        repeats = {}
        for r in rows(base/stage/"worker0.jsonl"):
            t = r["trace"]
            assert [(a[0],a[1]) for a in t]==[(i,i-1) for i in range(10,73)]
            key = r["key"]
            mode = "dic" if r.get("dic") else "neutral" if not r["delay"] else "fixed"
            counts[key,mode,r["delay"]] += 1
            if mode=="dic":
                assert repeats.setdefault(key,r)==r,("replay changed",key)
            # Trace columns are delivery, source, phase, friendly hitter, XYZ,
            # track kind and optional u, v, diameter. Use identical live intervals.
            j = next((i for i,a in enumerate(t) if a[2]==9),None)
            contact = live = speed = physical = visible = None
            if j is not None:
                assert t[j-1][6]<t[0][6] and t[j-1][3] and t[j+3][3]
                contact,live = t[j-1][0],t[j][0]
                speed = dist(t[j][4:7],t[j+3][4:7])/3
            elif mode=="neutral":
                physical = max(t,key=lambda x:x[5])[0]
                visible = min((x for x in t if x[7]=="measured"),key=lambda x:x[9])[0]
            table.append(dict(stage=stage,key=key,mode=mode,repeat=counts[key,mode,r["delay"]],
                              command=r["delay"] or None,forecast_lead=r.get("lead"),contact=contact,
                              live=live,speed=speed,fast=int(speed is not None and speed>6),
                              world_apex=physical,dic_apex=visible))
    write(output,"serves.csv",table)
    for mode in ("fixed","dic"):
        group = [r for r in table if r["stage"]=="apex" and r["mode"]==mode]
        if group:
            print(mode,sum(r["fast"] for r in group),"/",len(group),"fast serves")


def aggregate(label,records):
    c = Counter()
    for r in records:c.update(r["stats"])
    wins = sum(r["won"] for r in records)
    points = [p["won"] for r in records for p in r["points"]]
    games = [g for r in records for g in r["games"]]
    opponents = [skill for r in records for _,skill in r["opponents"]]
    legal = c["incoming"]-c["opponent_error"]
    return dict(profile=label,matches=len(records),wins=wins,win_rate=wins/len(records),
                games=len(games),games_won=sum(games),game_rate=mean(games),
                points=len(points),points_won=sum(points),point_rate=mean(points),
                skill=records[-1]["after"] if label!="All" else None,peak=max(r["after"] for r in records),
                opponent_mean=mean(opponents),opponent_min=min(opponents),opponent_max=max(opponents),
                incoming=c["incoming"],returns=c["returns"],all_return_rate=c["returns"]/c["incoming"] if c["incoming"] else None,
                opponent_errors=c["opponent_error"],legal=legal,return_rate=c["returns"]/legal if legal else None,
                faults=c["fault"],misses=c["miss"],front_contacts=c["hit0"],back_contacts=c["hit1"],
                commands=c["commands"],adc=c["adc"],positive=c["positive"],negative=c["negative"],
                up=c["dir0"],left=c["dir1"],down=c["dir2"],right=c["dir3"],
                front_commands=c["target0"],back_commands=c["target1"],front_onsets=c["animation0"],
                back_onsets=c["animation1"],front_after_cmd=c["post_command0"],back_after_cmd=c["post_command1"],
                serves=c["serves"],fast=c["fast"] if all("tosses" in r for r in records) else None,
                vision=c["vision"],both=c["both"],ball=c["ball"],
                frames=sum(r["frames"] for r in records),play_seconds=sum(r["seconds"] for r in records))


def league(base,output,target=None):
    all_rows,table,summary,blocks = [],[],[],[]
    attempts,rallies = [],[]
    for i in ([3] if (base/"Test").exists() else range(3)):
        who = name(i)
        group = rows(base/who/"results.jsonl")
        if target is not None:assert len(group)==target,(who,len(group))
        if not group:continue
        prior = 0
        stamp = None
        for number,r in enumerate(group,1):
            assert r["name"]==who and r["number"]==number and r["before"]==prior
            assert stamp is None or r["before_save"]==stamp
            assert r["after_save"]!=r["before_save"] and len(r["opponents"])==2
            assert int(r["saved_skill"])==r["after"],(who,number,r["saved_skill"],r["after"])
            prior,stamp = r["after"],r["after_save"]
            validate(r["points"],r["games"])
            assert int(sum(r["games"])==2)==r["won"]
            c = Counter(r["stats"])
            if "tosses" in r:
                assert len(r["tosses"])==c["serves"]
                for toss in r["tosses"]:
                    if "speed" in toss:
                        assert dist(toss["origin"],toss["end"])/3==toss["speed"]
                    if "delay" in toss:
                        assert toss["source"]==toss["toss"]+toss["delay"]-1
                        if r["service"]=="dic":assert 8.5<=toss["lead"]<=11
                    point = next((p for p in r["points"] if p["vi"]>toss["live"]),None) if "live" in toss else None
                    attempts.append(dict(profile=who,match=number,mode=r["service"],toss_vi=toss["toss"],
                                         source_vi=toss.get("source"),delay=toss.get("delay"),lead=toss.get("lead"),
                                         live_vi=toss.get("live"),x=toss.get("origin",[None])[0],
                                         speed=toss.get("speed"),fast=int(toss.get("speed",0)>6),
                                         point_vi=point and point["vi"],won=point and point["won"]))
                assert sum(t.get("speed",0)>6 for t in r["tosses"])==c["fast"]
            assert c["commands"]==c["adc"]==c["target0"]+c["target1"]
            if r.get("swing","cycle") in ("rapid","wild","scatter","rally","selected"):
                assert c["commands"]==c["positive"]+c["negative"]
                if r["swing"] in ("wild","scatter","rally"):
                    assert c["seed_base"]==(i+1)*1_000_000+(number-1)*10_000
                    assert c["streams"]==len(r["points"]) and r["service"]=="dic"
                if r["swing"]=="rally":
                    total = Counter()
                    assert sum(p["incoming"] for p in r["points"])==c["incoming"]
                    for j,p in enumerate(r["points"],1):
                        a = Counter(p["actions"])
                        total.update(a)
                        rallies.append(dict(profile=who,match=number,point=j,won=p["won"],
                              seconds=(p["vi"]-p["live"])/59.94,visual=p["visual"],incoming=p["incoming"],
                              early=a["early"],back=a["back"],scatter=a["scatter"],late=a["late"],
                              wait=a["wait"],premature=a["premature"],premature_timing=a["premature_timing"]))
                    assert total["back"]==c["target1"]
                    assert total["early"]+total["scatter"]+total["late"]==c["target0"]
            else:
                assert c["commands"]==sum(c["dir"+str(j)] for j in range(4))
                assert c["dir0"]>=c["dir1"]>=c["dir2"]>=c["dir3"]
            assert c["incoming"]==c["returns"]+c["opponent_error"]+c["fault"]+c["miss"]
            assert c["hit0"]+c["hit1"]==c["returns"]+c["fault"]
            a,b = r["opponents"]
            table.append(dict(number=number,before=r["before"],saved=r["saved_skill"],opponent_a=a[0],level_a=a[1],
                              opponent_b=b[0],level_b=b[1],**aggregate(who,[r])))
        all_rows.extend(group)
        summary.append(aggregate(who,group))
        for j in range(0,len(group),10):
            part = group[j:j+10]
            blocks.append(dict(first=j+1,last=j+len(part),**aggregate(who,part)))
    if all_rows:
        summary.append(aggregate("All",all_rows))
        write(output,"matches.csv",table)
        write(output,"summary.csv",summary)
        write(output,"blocks.csv",blocks)
        write(output,"live-serves.csv",attempts)
        write(output,"rallies.csv",rallies)
        for r in summary:
            print(r["profile"],r["matches"],"matches,",r["wins"],"wins, peak",r["peak"],
                  "returns",r["returns"],"/",r["legal"])


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base",type=Path,help="directory containing calibration, depth, gated and league")
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--league",type=Path,help="live run folder, including a single-Mii smoke test")
    p.add_argument("--target",type=int)
    args = p.parse_args()
    calibration(args.base,args.out)
    for variant in ("wild","scatter"):
        randomized_shots(args.base,args.out,variant)
    rally_shots(args.base,args.out)
    serves(args.base,args.out)
    league(args.league or args.base/"league",args.out,args.target)

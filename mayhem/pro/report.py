"""Audit zero-to-Pro results and export compact, save-free evidence."""
import argparse
from ast import literal_eval
from collections import Counter
import csv
from datetime import datetime
from hashlib import sha256
import json
from math import dist
from pathlib import Path
import subprocess
from mayhem.bf.profiles import name
from mayhem.bf.scores import save_stamp
from mayhem.deterministic.league_report import scores
from mayhem.mm3.outcomes import validate
from mayhem.pro.panel import pro_decode

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def save(folder,stem,rows):
    with (folder/(stem+".csv")).open("w",newline="") as stream:
        w = csv.DictWriter(stream,fieldnames=rows[0],lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def logged_draw(path,row):
    """Recover a missing opening draw from the diagnostic session's panel text."""
    marker = f'BF begin {row["name"]} {row["number"]} {row["before"]} []'
    for log in sorted(path.glob("*.log"),reverse=True):
        lines = log.read_text(errors="replace").splitlines()
        panel = []
        for line in lines:
            if "Pro panel " in line:
                left,right = line.split("Pro panel ")[-1].rsplit(" ",1)
                panel.append((literal_eval(left)+"Skill Level: "+literal_eval(right)+"\0").encode("utf-16be"))
            if line.endswith(marker):
                decoded = pro_decode(b"".join(panel))
                ours = [(row["name"],row["before"])]*4
                others = [x for x in decoded if x[0]!=row["name"]]
                if ([x for x in decoded if x[0]==row["name"]]==ours and
                    len(others)==4 and others[::2]==others[1::2]):
                    return others[::2]
            if "BF begin " in line or "BF saved " in line:
                panel.clear()
    return []


def read(base,who,complete):
    path = base/who
    rows = list(map(json.loads,(path/"results.jsonl").read_text().splitlines()))
    with (path/"timing.csv").open() as stream:
        times = list(csv.reader(stream))
    assert len(times)==len(rows) and rows[0]["before"]==0
    result = []
    for i,(r,(n,clock,level)) in enumerate(zip(rows,times,strict=True)):
        assert r["name"]==who and r["number"]==i+1==int(n) and r["after"]==int(level)
        assert r["swing"]=="cycle5" and r["service"]=="dic"
        assert r["before"]<=1000 and abs(r["after"]-r["saved_skill"])<1
        if i:
            assert r["before_save"]==rows[i-1]["after_save"] and r["before"]==rows[i-1]["after"]
            assert result[-1]["elapsed_s"]<r["wall_to_finish"]
        assert r["before_save"]!=r["after_save"] and r["wall_to_finish"]<float(clock)
        points,games,s = r["points"],r["games"],Counter(r["stats"])
        validate(points,games)
        assert int(sum(games)==2)==r["won"]
        assert s["commands"]==0 and s["native_verified"]==s["native_commands"]==sum(p["native"] for p in points)
        assert s["incoming"]==s["returns"]+s["fault"]+s["miss"]+s["opponent_error"]
        assert s["serves"]==len(r["tosses"])
        assert s["fast"]==sum(t.get("speed",0)>6 for t in r["tosses"])
        for t in r["tosses"]:
            if "speed" in t:
                assert dist(t["origin"],t["end"])/3==t["speed"]
        draw = r["opponents"] or logged_draw(path,r)
        result.append(dict(profile=who,match=i+1,elapsed_s=float(clock),before=r["before"],
            skill=r["after"],saved=r["saved_skill"],gain=r["after"]-r["before"],won=r["won"],
            opponents=" / ".join(f"{x} {level}" for x,level in draw),
            games="".join(map(str,games)),point_w=sum(p["won"] for p in points),points=len(points),
            serve_w=sum(p["won"] for p in points if p["served"]),served=sum(p["served"] for p in points),
            receive_w=sum(p["won"] for p in points if not p["served"]),received=sum(not p["served"] for p in points),
            opening_misses=sum(p["opening"]=="miss" for p in points if not p["served"]),
            commanded_misses=sum(p["opening"]=="miss" and p["native"]>0 for p in points if not p["served"]),
            opening_faults=sum(p["opening"]=="fault" for p in points if not p["served"]),
            returns=s["returns"],incoming=s["incoming"],faults=s["fault"],miss=s["miss"],
            fast=s["fast"],tosses=s["serves"],unreturned=sum(p["unreturned"] for p in points),
            late=sum(p["approaches"]>=5 for p in points),fields=r["frames"],active_s=round(r["seconds"],3)))
    if complete:
        last = rows[-1]
        assert save_stamp(path)==(last["after_save"],last["saved_skill"])
    return rows,result


def report(base,folder,first=False,partial=False):
    cfg = json.loads((base/"condition.json").read_text())
    assert cfg["arm"]=="cycle5" and cfg["from_skill"]==0 and cfg["above"]==1000
    for path,digest in cfg["sources"].items():
        assert sha256((ROOT/path).read_bytes()).hexdigest()==digest
        if path.endswith(".sha256"):
            subprocess.run(["shasum","-a","256","-c",path],cwd=ROOT,check=True,stdout=subprocess.DEVNULL)
    careers = {}
    for i in range(3):
        who = name(i)
        rows,progress = read(base,who,True)
        last = rows[-1]
        if not first and not partial:
            assert last["after"]>1000 and last["saved_skill"]>1000
        careers[who] = rows,progress
    if partial:
        elapsed = float((base/"host.csv").read_text().splitlines()[-1].split(",")[1])
    elif first:
        elapsed = min(p[-1]["elapsed_s"] for rows,p in careers.values()
                      if rows[-1]["after"]>1000 and rows[-1]["saved_skill"]>1000)
    else:
        elapsed = float((base/"wall.txt").read_text())
    with (base/"host.csv").open() as stream:
        samples = [r for r in csv.reader(stream) if float(r[1])<=elapsed]
    # Each launch stamp is local wall time to one second. The monotonic
    # benchmark clock carries over the last sample, excluding repair time.
    starts = {}
    for stamp,t,*_ in samples:
        starts.setdefault(stamp,float(t))
    start = datetime.strptime(samples[0][0],"%Y%m%d-%H%M%S")
    def real_time(t):
        stamp = next(key for key in reversed(starts) if starts[key]<=t)
        gap = (datetime.strptime(stamp,"%Y%m%d-%H%M%S")-start).total_seconds()
        return round(gap+t-starts[stamp]+starts[samples[0][0]],1)
    profiles,history,entries = [],[],[]
    for who,(rows,progress) in careers.items():
        if first:
            progress = [r for r in progress if r["elapsed_s"]<=elapsed]
            rows = rows[:len(progress)]
        t = elapsed if first or partial else progress[-1]["elapsed_s"]
        assert progress[-1]["elapsed_s"]<=t<=elapsed
        for r in progress:
            r["clock_s_approx"] = real_time(r["elapsed_s"])
        profiles.append(dict(scores(rows,t,who,1),last_save_s=progress[-1]["elapsed_s"],
                             pro=int(rows[-1]["after"]>1000 and rows[-1]["saved_skill"]>1000),
                             clock_s_approx=real_time(t)))
        history.extend(rows)
        entries.extend(progress)
    profiles.append(dict(scores(history,elapsed,"batch",3),clock_s_approx=real_time(elapsed)))
    folder.mkdir(parents=True,exist_ok=True)
    save(folder,"progression",entries)
    save(folder,"summary",profiles)
    # Point boundaries are precise in emulated fields. Wall time is only
    # recorded per match, so avoid claiming measured per-rally wall time.
    fields = [p["vi"]-p["live"] for r in history for p in r["points"]]
    assert min(fields)>0
    n = round(len(fields)/10)
    live_est = sum(r["seconds"]*sum(p["vi"]-p["live"] for p in r["points"])/r["frames"]
                   for r in history)
    timing = dict(through_last_save_worker_s=round(sum(p["last_save_s"] for p in profiles[:3]),3),
                  in_match_s=profiles[-1]["active_s"],live_est_s=round(live_est,3),
                  fields=sum(r["frames"] for r in history),live_fields=sum(fields),
                  longest_count=n,longest_fields=sum(sorted(fields,reverse=True)[:n]))
    for k in (2,3):
        group = [r for r in history if len(r["games"])==k]
        timing[f"matches_{k}g"] = len(group)
        timing[f"seconds_{k}g"] = round(sum(r["seconds"] for r in group),3)
    save(folder,"timing",[timing])
    host = dict(elapsed_s=elapsed,clock_s_approx=real_time(elapsed),launches=len(starts),
                peak_mib=max(int(r[3]) for r in samples),thermal_max=max(int(r[5]) for r in samples),
                pressure_max=max(int(r[6]) for r in samples),swap_delta_mib=float(samples[-1][7])-float(samples[0][7]),
                peak_gpu_pct=max(int(r[4]) for r in samples))
    save(folder,"host",[host])
    print((folder/"summary.csv").read_text(),host)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base",type=Path)
    parser.add_argument("folder",type=Path,nargs="?",default=HERE/"results")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--first",action="store_true",help="include only saves through the first Pro result")
    mode.add_argument("--partial",action="store_true",help="audit saves through a manual stop")
    report(**vars(parser.parse_args()))

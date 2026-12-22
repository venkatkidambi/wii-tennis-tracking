"""Score already frozen predictions against the exact M4 join and tolerance."""
from pathlib import Path
import csv
import hashlib
import math
import statistics as st
import sys

HERE = Path(__file__).resolve().parent
OUT = HERE/"results"
sys.path.insert(0, str(HERE.parent/"milestone4"))
import evaluate as dic  # Always run this file as a script with python3 -IB.

# Manually inspected on the original PNGs, inclusive through the last partial overlap.
EVENTS = {k:[("Server",3267,3269)] for k in "abc"}
EVENTS["a"].append(("Out",3411,3412))
EVENTS["c"].append(("2nd Bounce",3346,3349))


def save(name, rows):
    with (OUT/name).open("w", newline="") as f:
        w = csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def join(rows, name):
    scale, translation = (dic.join(name,m) for m in ("scale","translation"))
    if len(rows)!=155:
        raise ValueError("Wrong clip length")
    for i,(r,s,t) in enumerate(zip(rows,scale,translation,strict=True)):
        if any(r[k]!=s[k] or s[k]!=t[k] for k in ("png","frame_id","index","rally")):
            raise ValueError("Image identity mismatch")
        ok = float(r["confidence"])>.5
        if not i:
            if any((p["status"],float(p["u"]),float(p["v"]))!=("seed",344,370) for p in (r,s,t)):
                raise ValueError("Seed mismatch")
        elif (r["status"]!=("ok" if ok else "rejected") or bool(r["u"])!=ok or bool(r["v"])!=ok):
            raise ValueError("Visibility mismatch")
        raw = error = ""
        label = "seed" if not i else "unscored"
        if i and name!="d":
            raw = math.hypot(*(float(r["raw_"+k])-float(s["ref_"+k]) for k in ("u","v")))
            error = raw if ok else ""
            label = "rejected" if not ok else "outlier" if error>dic.TOLERANCE else "pass"
        r.update(ref_u=s["ref_u"], ref_v=s["ref_v"], error_px=error, raw_error_px=raw,
                 evaluation=label, scale_status=s["status"], scale_eval=s["evaluation"],
                 translation_status=t["status"], translation_eval=t["evaluation"])


def accuracy(rows, measured=True):
    n = len(rows)
    errs = [r["error_px"] for r in rows if r["error_px"]!=""]
    bad = sum(r["evaluation"]=="outlier" for r in rows)
    accepted = sum(r["status"]=="ok" for r in rows)
    correct = sum(r["evaluation"]=="pass" for r in rows)
    return dict(frames=n, accepted=accepted, coverage_pct=100*accepted/n if n else "",
                abstained=n-accepted, over_3px=bad if measured else "", passed=correct if measured else "",
                failure_pct=100*(n-correct)/n if measured and n else "",
                mean_px=st.mean(errs) if errs else "",
                rms_px=math.sqrt(st.mean(e*e for e in errs)) if errs else "",
                p95_px=dic.p95(errs) if errs else "", max_px=max(errs,default=""))


def compare(device,rows,method):
    def count(a,b):
        return sum((r[method+"_eval"]=="pass")==a and (r["evaluation"]=="pass")==b for r in rows)
    rejects = [r for r in rows if r[method+"_eval"]=="rejected"]
    return dict(device=device,dic=method,both_pass=count(True,True),dic_only=count(True,False),
                tapir_only=count(False,True),both_fail=count(False,False),
                **{"on_reject_"+k:v for k,v in accuracy(rejects).items()})


def event(device,k,kind,rows,first,last):
    inside, after = rows[first-3259:last-3258],rows[last-3258:]
    if kind=="tapir":
        # Only the immediately following visible run can count for this abstention.
        end = next((i for i,r in enumerate(after) if r["evaluation"]=="rejected"),len(after))
        after = after[:end]
    def delay(n):
        return next((i for i in range(len(after)-n+1)
                     if all(r["evaluation"]=="pass" for r in after[i:i+n])), "")
    return dict(device=device,rally=k,event=kind,first=first,last=last,
                before=rows[first-3260]["evaluation"], during=len(inside),
                accepted=sum(r["status"]=="ok" for r in inside),
                passed=sum(r["evaluation"]=="pass" for r in inside),
                after=len(after), first_after=after[0]["evaluation"] if after else "",
                delay_frames=delay(1),delay_three_frames=delay(3),
                passed_next_5=sum(r["evaluation"]=="pass" for r in after[:5]),
                available_next_5=min(5,len(after)))


def gaps(rows,field):
    i = 1
    while i<len(rows):
        if rows[i][field]!="rejected":
            i+=1
            continue
        first=i
        while i<len(rows) and rows[i][field]=="rejected":
            i+=1
        yield first+3259,i+3258


def timing(device, times, name):
    selected = [r for r in times if r["rally"] in name and int(r["trial"])]
    durations = [float(r["seconds"]) for r in selected]
    decode = st.mean(float(r["decode_s"]) for r in selected if r["decode_s"])
    ms = st.mean(durations)*1000/155
    return dict(device=device,rally=name,trials=len(selected),mean_clip_s=st.mean(durations),
                decode_mean_s=decode,ms_frame=ms,median_ms_frame=st.median(durations)*1000/155,
                p95_ms_frame=dic.p95(durations)*1000/155,fps=1000/ms,
                with_decode_ms_frame=ms+decode*1000/155,
                max_repeat_axis_px=max(float(r["max_repeat_axis_px"]) for r in selected),
                flag_changes=sum(int(r["changed_flags"]) for r in selected))


def frozen(path):
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if f"{digest}  {path.name}" not in (path.parent/"tracks.sha256").read_text().splitlines():
        raise ValueError("Freeze and verify image-only results before evaluation")
    rows = dic.read(path)
    if len(rows)!=620 or any(r["device"]!=path.stem.removeprefix("masked-") for r in rows):
        raise ValueError("Wrong backend or frame count")
    return rows


def mask_control(original):
    masked = frozen(OUT/"masked-mps.csv")
    summary=[]
    for k in "abcd":
        rows=[r for r in masked if r["rally"]==k]
        join(rows,k)
        for r in rows:
            # The original DIC runs never received masked images.
            for field in ("scale_status","scale_eval","translation_status","translation_eval"):
                del r[field]
            r["masked"]=int(15<=int(r["index"])<20)
        if k!="d":
            for kind,seq in (("original",[r for r in original if r["rally"]==k]),("mask",rows)):
                summary.append(event("mps",k,kind,seq,3274,3278))
    save("control-frames.csv",masked)
    save("control.csv",summary)


def agreement(name,first,second):
    pairs=list(zip(first,second,strict=True))
    if any((a["rally"],a["png"])!=(b["rally"],b["png"]) for a,b in pairs):
        raise ValueError("Mismatched sequences")
    delta=[math.hypot(*(float(a[key])-float(b[key]) for key in ("raw_u","raw_v")))
           for a,b in pairs if a["index"]!="0"]
    return dict(comparison=name,updates=len(delta),mean_px=st.mean(delta),max_px=max(delta),
                changed_status=sum(a["status"]!=b["status"] for a,b in pairs),
                changed_verdict=sum(a["evaluation"]!=b["evaluation"] for a,b in pairs))


def main(devices):
    tracks,stats,timings,overlap,events,intervals = [],[],[],[],[],[]
    raw, hashes = {}, {}
    for d in devices:
        raw[d]=frozen(OUT/f"{d}.csv")
        times=dic.read(OUT/f"{d}-times.csv")
        rgb={r["rally"]:r["rgb_sha256"] for r in times if r["rgb_sha256"]}
        if len(rgb)!=4 or (hashes and rgb!=hashes):
            raise ValueError("Mismatched input streams")
        hashes=rgb
        for k in ("a","b","c","d","abc","abcd"):
            timings.append(timing(d,times,k))
    for d,frames in raw.items():
        pooled=[]
        for k in "abcd":
            rows=[r for r in frames if r["rally"]==k]
            join(rows,k)
            tracks.extend(rows)
            stats.append(dict(device=d,rally=k,**accuracy(rows[1:],k!="d")))
            if k=="d":
                continue
            pooled.extend(rows[1:])
            for name,start,end in EVENTS[k]:
                events.append(event(d,k,name,rows,start,end))
            for field in ("evaluation","scale_eval"):
                for start,end in gaps(rows,field):
                    intervals.append(event(d,k,"tapir" if field=="evaluation" else "scale",rows,start,end))
        stats.append(dict(device=d,rally="abc",**accuracy(pooled)))
        for method in ("scale","translation"):
            overlap.append(compare(d,pooled,method))
    save("frames.csv",tracks)
    save("accuracy.csv",stats)
    save("timing.csv",timings)
    save("complement.csv",overlap)
    save("occlusion.csv",events)
    save("gaps.csv",intervals)
    checks=[]
    if {"cpu","mps"} <= raw.keys():
        checks.append(agreement("cpu vs mps",raw["cpu"],raw["mps"]))
    if "mps" in raw and (OUT/"masked-mps.csv").exists():
        mask_control(raw["mps"])
    for d in devices:
        path=OUT/"reference"/f"{d}.csv"
        if path.exists():
            stock=frozen(path)
            for k in "abcd":
                join([r for r in stock if r["rally"]==k],k)
            checks.append(agreement(d+" vs stock",raw[d],stock))
    if checks:
        save("agreement.csv",checks)


if __name__=="__main__":
    main(sys.argv[1:] or ["cpu","mps"])

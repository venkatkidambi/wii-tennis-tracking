"""Post-hoc evidence only. Reference positions never enter the native replay."""
import csv
from math import hypot
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
M7=ROOT/"milestone7"
POINTS=["B3","B4","C4","D1","D4"]


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def save(name,rows):
    with (HERE/name).open("w",newline="") as f:
        w=csv.DictWriter(f,rows[0],lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def join(k,records):
    prior=records[0]
    result=[]
    for s,r in zip(read(ROOT/f"build/m71/{k}.csv"),records[1:],strict=True):
        assert not (None in s or None in s.values())
        assert (s["status"],s["index"])==(r["dic_status"],r["index"])
        assert not s["confidence"] or float(s["confidence"])==float(r["confidence"])
        if r["source"]=="measured":
            assert (s["fit_u"],s["fit_v"])==(r["u"],r["v"])
        def xy(row,prefix):
            return tuple(float(row[prefix+v]) for v in ("u","v"))
        def distance(a,b):
            return round(hypot(a[0]-b[0],a[1]-b[1]),5)
        gt=xy(r,"ref_") if r["phase"]=="target" else None
        d=dict(point=k,frame_id=int(r["frame_id"]),png=r["png"],phase=r["phase"],event=r["event"],
               source=r["source"],verdict=r["evaluation"],error_px=r["error_px"],
               ref_u=r["ref_u"] if gt else "",ref_v=r["ref_v"] if gt else "",**s)
        d.update(step_px="",delta_u="",delta_v="",pred_error="",dx_from_center="",dy_from_center="",
                 in_box="",in_box_plus_2="",peak_error="",fit_error="",correction_px="")
        if gt and prior["phase"] in ("seed","target"):
            p=xy(prior,"ref_")
            d.update(step_px=distance(gt,p),delta_u=round(gt[0]-p[0],5),delta_v=round(gt[1]-p[1],5))
        if s["radius"]:
            if s["fit_u"]:
                d["correction_px"]=distance(xy(s,"pred_"),xy(s,"fit_"))
            if gt:
                dx,dy=gt[0]-int(s["cx"]),gt[1]-int(s["cy"])
                diff=max(abs(dx),abs(dy))
                d.update(pred_error=distance(xy(s,"pred_"),gt),dx_from_center=round(dx,5),
                         dy_from_center=round(dy,5),in_box=int(diff<=int(s["radius"])),
                         in_box_plus_2=int(diff<=int(s["radius"])+2))
                for key in ("peak","fit"):
                    if s[key+"_u"]:
                        d[key+"_error"]=distance(xy(s,key+"_"),gt)
        result.append(d)
        prior=r
    return result


if __name__=="__main__":
    records=[r for r in read(M7/"results/frames.csv") if r["method"]=="verified"]
    all_rows,events=[],[]
    for k in POINTS:
        rows=join(k,[r for r in records if r["point"]==k])
        j=next(i for i,r in enumerate(rows) if r["status"]=="lost")
        assert all(r["status"]=="lost" for r in rows[j:])
        assert [int(r["dt"]) for r in rows[j-8:j]]==list(range(1,9))
        bad=[r for r in rows if r["verdict"]=="outlier"]
        first=bad[0] if bad else rows[j-8]
        gap=[r for r in rows[j-8:j] if r["phase"]=="target"]
        assert all(r["source"]=="abstain" for r in rows[j-8:])
        events.append(dict(point=k,first_failure=first["frame_id"],first_pred_error=first["pred_error"],
                           first_final_miss=rows[j-8]["frame_id"],first_target_in_gap=gap[0]["frame_id"],
                           gap_pred_error=gap[0]["pred_error"],gap_half_width=gap[0]["radius"],
                           gap_targets=len(gap),gap_in_box_plus_2=sum(r["in_box_plus_2"] for r in gap),
                           last_attempt=rows[j-1]["frame_id"],
                           first_lost=rows[j]["frame_id"],last=rows[-1]["frame_id"],
                           wrong=len(bad),lost_frames=len(rows)-j))
        all_rows.extend(rows)
    wrong=[r for r in all_rows if r["verdict"]=="outlier"]
    def ids(table):
        return [(r["point"],int(r["frame_id"])) for r in table]
    assert ids(wrong)==ids(read(M7/"results/wrong-measurements.csv"))
    save("trace.csv",all_rows)
    save("wrong.csv",wrong)
    save("episodes.csv",events)
    print(len(all_rows),"updates verified,",len(wrong),"accepted outliers")

"""Exercise edge conditions and replay development probes without a live terminal cut."""
import csv
import gzip
from itertools import groupby
from pathlib import Path
from types import SimpleNamespace
from judge import Judge


def edges():
    incoming = SimpleNamespace(hitter=1,bounces=1)
    hit = SimpleNamespace(hitter=2,bounces=0)
    reply = SimpleNamespace(hitter=3,bounces=0)
    for q,phase,swung,expired,reason in (
            (hit,9,False,False,"uncommanded"), (incoming,9,False,True,"timeout"),
            (hit,10,True,True,"miss")):
        judge = Judge(incoming,9)
        assert judge.advance(q,phase,swung,expired)==-1 and judge.reason==reason
    judge = Judge(incoming,9)
    assert judge.advance(hit,9,True,False)==0
    assert judge.advance(reply,9,True,False)==1 and judge.reason=="opponent_reply"
    try:
        judge.advance(reply,9,True,False)
    except RuntimeError:
        pass
    else:
        raise AssertionError("second terminal accepted")
    print("Synthetic referee checks passed")


def check(group):
    delay = int(group[0]["delay"])
    assert len(group)==176
    samples = [SimpleNamespace(hitter=int(r["hitter"]),bounces=int(r["bounces"])) for r in group]
    judge = Judge(samples[0],int(group[0]["phase"]))
    for t,q in enumerate(samples[1:],1):
        reward = judge.advance(q,int(group[t]["phase"]),0<=delay<t,False)
        if reward:
            break
    # With the full continuation available, independently identify opponent
    # replies from court-scale reversals. Exclude wall collisions.
    z = [float(r["z"]) for r in group]
    turns = [i for i in range(1,len(z)-1) if abs(z[i])<190
             and (z[i]-z[i-1])*(z[i+1]-z[i])<0]
    cue = next((i for i,r in enumerate(group) if int(r["red"])>=75),None)
    reply = next((i for i in turns if z[i]<0 and z[i+1]>z[i]),None)
    assert reward and ((reward==1 and reply and cue is None and t<reply)
                       or (reward==-1 and not reply and cue==t+2))
    print(delay,judge.reason,t,"graphic",cue,"opponent reply",reply)


if __name__=="__main__":
    edges()
    with gzip.open(Path(__file__).parent/"results/probe.csv.gz","rt") as data:
        for _,rows in groupby(csv.DictReader(data),lambda r:r["delay"]):
            check(list(rows))

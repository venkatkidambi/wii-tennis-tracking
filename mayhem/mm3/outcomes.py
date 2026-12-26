"""Check tennis counters independently of the controlling code."""
from pathlib import Path
import json
import sys


def validate(points,games):
    expected = [0,0]
    winners = []
    disagree = 0
    for p in points:
        assert p["before"]==expected+[len(winners)]
        winner = 1-p["won"]
        assert winner in (0,1) and p["winner"]==winner
        expected[winner] += 1
        if expected==[4,4]:
            expected = [3,3]
        assert p["after"][:2]==expected
        disagree += int(p["last_near"]==(p["bounces"]>=2))!=p["won"]
        if expected[winner]>=4 and expected[winner]-expected[1-winner]>=2:
            winners.append(p["won"])
            expected = [0,0]
        assert p["after"][2]==len(winners)
    assert games==winners and expected==[0,0] and len(games) in (2,3)
    assert games.count(games[-1])==2 and max(games[:-1].count(i) for i in (0,1))==1
    return disagree


def probe(folder):
    for i in range(4):
        d = json.loads((folder/f"probe{i}.json").read_text())
        keys = ("0x92140fdf","0x92140fe3")
        observed = d["markers"]
        points = games = disagree = 0
        for j,(vi,p,h,b,*_) in enumerate(d["rows"]):
            if p==9:
                before = j
            elif p==10 and d["rows"][j-1][1]==9:
                # Discovery retained changing bytes only. A +1 on one side
                # identifies a winner even when the other byte was filtered.
                delta = [(side,observed[k][j]-observed[k][before])
                         for side,k in enumerate(keys) if k in observed]
                [(side,change)] = [(side,v) for side,v in delta if v]
                assert abs(change)==1
                winner = side if change>0 else 1-side
                if "0x9214100b" in observed:
                    assert observed["0x9214100b"][j]==winner
                last_near = h in (0x91c21880,0x91c3c600)
                disagree += (last_near==(b>=2))!=(winner==0)
                points += 1
            elif p in (7,12):
                games += 1
                if "0x92140ff3" in observed:
                    assert observed["0x92140ff3"][j]==games
        print(i,points,"points",games,"games","disagree",disagree)


def audit(folders):
    starts = {}
    for folder in folders:
        if (folder/"probe0.json").is_file():
            probe(folder)
            continue
        seen = set()
        points = games = disagree = 0
        for i in range(4):
            with (folder/f"trials{i}.jsonl").open() as f:
                for t in map(json.loads,f):
                    boot = t["boot"]
                    assert starts.setdefault(boot,t["hash"])==t["hash"]
                    assert t["success"]==(sum(t["games"])==2)
                    assert (boot,t["arm"],t["rep"]) not in seen
                    seen.add((boot,t["arm"],t["rep"]))
                    disagree += validate(t["points"],t["games"])
                    points += len(t["points"])
                    games += len(t["games"])
        assert len(set(starts.values()))==4
        assert all({b for b,a,r in seen if (a,r)==(arm,rep)}==set(starts) for _,arm,rep in seen)
        assert len({arm for _,arm,_ in seen})==4
        print(folder,len(seen),"matches",games,"games",points,"points",disagree,"bounce disagreements")


if __name__=="__main__":
    audit([Path(arg) for arg in sys.argv[1:]])

"""Replay the immutable M7.2 RGB test set without labels or a window."""
import csv
import math
import sys
from pathlib import Path
from itertools import groupby
import zlib

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/"build/m8"))
import tennis_live as live


def raw(path):
    data=zlib.decompress(path.read_bytes()[41:-16])
    assert len(data)==1921*456 and not any(data[::1921])
    return b"".join(data[j+1:j+1921] for j in range(0,len(data),1921))


def test():
    total=clips=missing=0
    with (root/"milestone7.2/results/tracks.csv").open() as f:
        rows=(r for r in csv.DictReader(f) if r["method"]=="combined")
        for point, group in groupby(rows,lambda r:r["point"]):
            clips+=1
            for i,r in enumerate(group):
                total+=1
                image=raw(root/"milestone7/clips"/point/r["png"])
                checksum=zlib.crc32(image)
                seed=(int(r["u"]),int(r["v"])) if not i else (-1,-1)
                phase,source,u,v,d,us,count,queued=live.frame(image,total,total*100,total,*seed)
                assert (phase,source)==(r["after"],r["source"]), (point,i)
                assert not queued and checksum==zlib.crc32(image)
                if source=="abstain":
                    assert not count and all(map(math.isnan,(u,v,d)))
                    # Every pixel below the HUD must be the original, including
                    # the site of the last accepted mark and the entire trail.
                    pixels=live.preview(image,total)[26*640*4:]
                    for channel in range(3):
                        assert pixels[2-channel::4]==image[26*640*3+channel::3]
                    assert zlib.crc32(image)==checksum
                    missing+=1
                else:
                    assert 1<=count<=12 and d>0
                    assert abs(u-float(r["u"]))<=.0000051 and abs(v-float(r["v"]))<=.0000051
    print(clips,"clips,",total,"matching frames,",missing,"abstentions with no geometry or marked pixels")
    assert clips==16
    assert live.frame(image,total,total*100,total) is None
    assert live.frame(image,total-1,total*100+1,total+1) is None
    assert live.frame(image,total+1,total*100-1,total+1) is None
    assert live.frame(image,total+1,total*100+1,total) is None
    assert live.frame(image[:-1],total+1,total*100+1,total+1) is None
    assert live.frame(image,total+2,total*100+2,total+2)[:2]==("idle","abstain")
    assert live.frame(image,total+3,total*100+3,total+3,1,1)[:2]==("bad seed","abstain")
    print("Duplicate, stale ID/tick/VI, malformed RGB, gap and border guards passed")


if __name__=="__main__":
    test()

"""No Dolphin. Confirm the real native stream refuses ambiguous and stale inputs."""
import sys
sys.path.insert(0,"build/rl1")
from rl1_vision import create


def image(*centers):
    rgb = bytearray(640*456*3)
    for cx,cy in centers:
        for y in range(-6,7):
            for x in range(-6,7):
                if x*x+y*y<=36:
                    j = ((cy+y)*640+cx+x)*3
                    rgb[j:j+3] = bytes((240,120 if x<0 else 225,40))
    return bytes(rgb)


def check(scene):
    update = create()
    return [update(image(*scene(i)),1+i,100+i*12162000,300+i) for i in range(6)]


for scene in (lambda i: (), lambda i: ((110,80),),
              lambda i: ((50+i*3,100),(400,200-i*4))):
    for source,q in check(scene):
        assert source=="abstain" and q==(0,)*10+(1,0)
for x,y in ((100,150),(400,290)):
    actual = check(lambda i: ((x+3*i,y),))
    assert [s for s,q in actual[:3]]==["abstain","abstain","seed"]
    assert round(actual[2][1][0]*640)==x+6
update = create()
blank = image()
update(blank,1,100,5)
for args in ((blank,1,100,5),(blank,3,300,7),(blank,2,99,6),(b"",2,200,6)):
    try:
        update(*args)
    except ValueError:
        continue
    raise AssertionError("invalid frame was accepted")
print("Blank, stationary, ambiguous, moving, malformed and out-of-order inputs passed")

"""Standard-library checks for the motion generator and deterministic grids."""
from math import isclose
from mayhem.motion import burst, report, REST
from mayhem.plan import SHAPES, STAGES, grid


def test():
    for shape in SHAPES:
        seq = burst(shape,32,15,"+-0",0,4)
        for (x,y,z),v in zip(seq, (32,32,-32,-32) if shape=="pulse" else (0,32,0,-32)):
            assert isclose(x,v,abs_tol=1e-12) and x==-y and z==REST[2]
        assert burst(shape,0,30,"+++",.25,1)==(REST,)
    assert report((11.,19.,29.))==((629,712,820),0)
    assert report((71.,-71.,66.))==((1023,0,1020),3)
    for i,value in enumerate(("invalid",81,31,"000",1,121)):
        args = ["sine",32,10,"0-+",.25,12]
        args[i] = value
        try:
            burst(*args)
        except ValueError:
            continue
        raise AssertionError(args)
    for stage in STAGES:
        for shape,_,*params in grid(stage):
            if shape in SHAPES:
                seq = burst(shape,*params)
                assert seq==burst(shape,*params) and len(seq)==params[-1]
                for row in seq:
                    assert all(abs(x-g)<=params[0]+1e-10 for x,g in zip(row,REST))
                    (x,y,z),_ = report(row)
                    assert min(x,y,z)>=0 and max(x,y,z)<1024 and y%2==z%4==0
    print("Motion bounds, axes, phase, quantization and schedule checks passed")


if __name__=="__main__":
    test()

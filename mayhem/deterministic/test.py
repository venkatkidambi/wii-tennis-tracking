"""No emulator, files or telemetry. Verify the command path using synthetic gates."""
from math import isclose
from types import SimpleNamespace
from mayhem.bf.native_motion import policy
from mayhem.deterministic.motion import BASE, SETTINGS, HYBRIDS, BREAKERS, Response, QUIET
from mayhem.motion import REST


def test():
    diagonal = policy("diagonal")
    rapid = policy("rapid")
    scene = SimpleNamespace(vi=0,q=[0.]*12,growth=0.)
    scene.q[4] = scene.q[11] = 1.
    players = {a:Response(a) for a in (*SETTINGS,*HYBRIDS,*BREAKERS)}
    for n in range(1,10):
        for i in range(15+QUIET+1):
            scene.vi += 1
            on = i<15 and i!=7
            scene.growth = float(on)
            scene.relative = [SimpleNamespace(closing=80,proximity=1+j) for j in range(2)]
            ref = diagonal.step(scene)
            fast = rapid.step(scene)
            for a,p in players.items():
                cmd,role,index = actual = p.step(scene)
                assert p.count==n and role==ref[1]
                if a==BASE:
                    assert actual==ref
                if a in HYBRIDS:
                    assert actual==(fast if n<=int(a[1:]) else ref)
                if a in BREAKERS:
                    k = n-int(a[-1])
                    idx = 0 if k<0 else (k+1)%4 if a.startswith("cycle") else 1 if a=="mirror3" else 2
                    assert p.index==idx
                if not on:
                    assert index is None and (cmd==REST or (len(cmd)==7 and cmd[:3]==(0.,)*3))
                elif len(cmd)==7:
                    assert isclose(sum(v*v for v in cmd[:3]),1.)
                    assert index==(i%8//p.hold)%2
    for p in players.values():
        assert p.native+p.direct==9*14
        try:
            p.step(scene)
        except ValueError:
            pass
        else:
            raise AssertionError("stale frame")
    print(len(players),"policies passed. Baseline commands, gaps, transitions, bounds and stale frames checked.")


if __name__=="__main__":
    test()

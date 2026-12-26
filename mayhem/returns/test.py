"""Gate, release and command regressions without a game-state object."""
from types import SimpleNamespace
from mayhem.returns.motion import BASE, CONTROL, RECEIVE, LATE, Return, Response


def test():
    for own in (False,True):
        names = [BASE,CONTROL]+["rx-"+a for a in RECEIVE]+["late-"+a for a in LATE]
        names += ["rx-"+a+"+late-"+b for a in RECEIVE for b in LATE]
        ctrl = {a:Return(a,own) for a in names}
        frozen = {a:Response(a) for a in set((BASE,CONTROL)+RECEIVE+LATE)}
        scene = SimpleNamespace(vi=0,q=[0.]*12,growth=0.)
        scene.q[4] = scene.q[11] = 1.
        for n in range(1,9):
            for i in range(81):
                scene.vi += 1
                scene.growth = float(i<15 and i!=7)
                scene.relative = [SimpleNamespace(closing=90,proximity=1+abs(n%2-j)) for j in (0,1)]
                refs = {name:p.step(scene) for name,p in frozen.items()}
                for name,p in ctrl.items():
                    expected = refs[BASE if name==BASE else CONTROL]
                    for token in name.split("+"):
                        if (n==1 and not own and token.startswith("rx-")) or (n==5 and token.startswith("late-")):
                            if i<75:
                                expected = refs[token.split("-")[1]]
                    got = p.step(scene)
                    assert got==expected,(name,n,i,expected,got)
                    assert p.count==n and (got[1] is not None or got[0][:3]==(0.,0.,0.))
        for name,p in ctrl.items():
            expected = ([1] if "rx-" in name and not own else [])+([5] if "late-" in name else [])
            assert expected==p.used and p.fifth==325
            try:
                p.step(scene)
            except ValueError:
                pass
            else:
                raise AssertionError("stale scene accepted")
    print(len(names),"variants verified on both service roles, with interrupted gates and stale frames")


if __name__=="__main__":
    test()

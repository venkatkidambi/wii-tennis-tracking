"""Small deterministic checks of Huber targets, Adam, ring wrap and checkpoints."""
import ctypes as C
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from rl4.common import CAP, COUNT, TRACES, STATE, VECTOR, lib
from rl4.checkpoint import State


def check():
    trace = TRACES()
    trace[0],trace[12],trace[24] = .5,.6,.7
    ring = (C.c_float*(27*CAP))()
    lib.append(ring,CAP-1,trace,2,1,-1)
    assert ring[0]==trace[12] and ring[27*(CAP-1)+12]==trace[12]
    net = STATE()
    # Zero net, terminal swing. First Adam step decreases only the online swing bias.
    assert lib.update(net,ring,1,1,17)==.5
    assert abs(net[COUNT-1]+.001)<1e-7 and net[2*COUNT-1]==0
    lib.update(net,ring,1,500,9)
    assert net[:COUNT]==net[COUNT:2*COUNT]
    # Nonterminal wait with target values -3 and +2. Huber(-2) = 1.5.
    lib.append(ring,0,trace,2,0,1)
    net = STATE()
    net[2*COUNT-2],net[2*COUNT-1]=-3,2
    assert lib.update(net,ring,1,1,18)==1.5
    assert abs(net[COUNT-2]-.001)<1e-7
    # Exercise both hidden layers and the alternate output. Only one path
    # is live, so the gradient carried in the first moment is analytic.
    net = STATE()
    x = VECTOR()
    x[0] = .75
    trace[:12] = x[:]
    lib.append(ring,0,trace,1,1,1)
    net[0] = 1
    net[416] = 2
    net[1473] = .75
    q = (C.c_float*2)()
    assert lib.infer(net,x,q)==1 and tuple(q)==(0,.75)
    assert lib.update(net,ring,1,1,19)==.03125
    for k,expected in [(0,-.1875),(416,-.09375),(1473,-.25),(COUNT-1,-.25)]:
        assert abs(net[2*COUNT+k]-.1*expected)<1e-6
    assert net[2*COUNT+1]==0 and net[2*COUNT-1]==0
    state = State(123)
    worker = SimpleNamespace(trace=trace)
    for i in range(9):
        state.learn(0,worker,(0,100,-1,-1))
    assert state.model.updates==0
    state.learn(0,worker,(0,100,99,1))
    assert state.model.updates==1
    with TemporaryDirectory() as d:
        path = Path(d)/"test.ckpt"
        state.save(path)
        restored = State.load(path)
        assert bytes(state.model.net)==bytes(restored.model.net)
        assert state.model.rng.getstate()==restored.model.rng.getstate()
        # Replay lives in RAM. Use this synthetic prefix for the next
        # optimization step, then compare moments, weights and target.
        C.memmove(restored.model.ring,state.model.ring,C.sizeof(state.model.ring))
        restored.model.size = restored.model.cursor = restored.model.total
        for s in (state,restored):
            s.learn(0,worker,(0,2,1,1))
        assert restored.model.updates==state.model.updates==2
        assert bytes(state.model.net)==bytes(restored.model.net)
        assert state.model.loss==restored.model.loss
    print("RL4_NUMERICS_PASS")


if __name__=="__main__":
    check()

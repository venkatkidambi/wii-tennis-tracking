"""Central Adam, fixed-capacity RAM replay and numerical weight synchronization."""
import ctypes as C
import math
import random
from rl4.common import COUNT, CAP, POLICY, STATE, lib

WARMUP = 1000
PER_UPDATE = 2


class Learner:
    def __init__(self,seed):
        self.rng = random.Random(seed)
        self.net = STATE()
        self.policy = POLICY.from_buffer(self.net)
        self.ring = (C.c_float*(CAP*27))()
        self.total = self.size = self.cursor = self.updates = 0
        self.loss = None
        k = 0
        for a,b in ((12,32),(32,32),(32,2)):
            limit = math.sqrt(6/(a+b)) if b!=2 else .02
            for j in range(a*b):
                self.net[k+j] = self.rng.uniform(-limit,limit)
            k += a*b+b
        assert k==COUNT
        self.net[COUNT:2*COUNT] = self.policy[:]

    def add(self,w,result,period=PER_UPDATE):
        _,n,delay,reward,*_ = result
        lib.append(self.ring,self.cursor,w.trace,n,delay>=0,reward)
        self.cursor = (self.cursor+n)%CAP
        before = self.total
        self.total += n
        self.size = min(CAP,self.size+n)
        first = max(before+1,self.total-self.size+WARMUP)
        for _ in range((first+period-1)//period,self.total//period+1):
            self.updates += 1
            loss = lib.update(self.net,self.ring,self.size,self.updates,self.rng.getrandbits(32))
            if not math.isfinite(loss):
                raise ValueError("nonfinite loss")
            self.loss = loss if self.loss is None else .98*self.loss+.02*loss

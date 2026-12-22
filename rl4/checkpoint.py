"""Rebuild replay from deterministic train-only histories. No observation arrays on disk."""
import hashlib
import json
import os
import zlib
from collections import deque
from rl4.common import CAP, lib
from rl4.learner import Learner
from rl4.pool import finished


def fingerprint(trace,n):
    return hashlib.blake2b(memoryview(trace).cast("B")[:n*48],digest_size=12).hexdigest()


class State:
    def __init__(self,seed):
        self.seed = seed
        self.model = Learner(seed)
        self.episodes = 0
        self.best = -1
        self.recent = deque(maxlen=100)
        self.history = deque()
        self.length = 0
        self.seconds = 0.
        self.log_offset = 0

    def learn(self,case,w,r):
        _,n,delay,reward,*_ = r
        self.model.add(w,r)
        self.episodes += 1
        self.recent.append(int(reward==1))
        self.history.append((case,n,int(delay>=0),reward,fingerprint(w.trace,n)))
        self.length += n
        while self.length-self.history[0][1]>=CAP:
            self.length -= self.history.popleft()[1]

    def save(self,path):
        m = self.model
        state = dict(format=1,seed=self.seed,episodes=self.episodes,best=self.best,
                     recent=list(self.recent),history=list(self.history),seconds=self.seconds,
                     weights=list(m.net),steps=m.updates,total=m.total,loss=m.loss,
                     rng=m.rng.getstate(),offset=self.log_offset)
        temp = path.with_suffix(".part")
        temp.write_bytes(zlib.compress(json.dumps(state,allow_nan=False,separators=(",",":")).encode(),1))
        os.replace(temp,path)

    @classmethod
    def load(cls,path):
        d = json.loads(zlib.decompress(path.read_bytes()))
        if d["format"]!=1 or any(not 0<=r[0]<32 for r in d["history"]):
            raise ValueError("invalid training checkpoint")
        s = cls(d["seed"])
        s.episodes,s.best,s.seconds,s.log_offset = d["episodes"],d["best"],d["seconds"],d["offset"]
        s.recent.extend(d["recent"])
        s.history.extend(d["history"])
        s.length = sum(r[1] for r in s.history)
        m = s.model
        m.net[:] = d["weights"]
        m.updates,m.total,m.loss = d["steps"],d["total"],d["loss"]
        a,b,c = d["rng"]
        m.rng.setstate((a,tuple(b),c))
        return s

    def rebuild(self,workers):
        # Before SWING all decisions are waits. One neutral pass per previously
        # visited case recovers the vectors, checked against each episode hash.
        pending = iter(sorted({r[0] for r in self.history}))
        active = {}
        prefixes = {}
        def send(w):
            i = next(pending,None)
            if i is not None:
                w.send(i,i,True,-1,0,0,-2,self.model.policy)
                active[w] = i
        for w in workers:
            send(w)
        while active:
            for w in finished(active):
                r = w.result()
                i = active.pop(w)
                if r[2]!=-1 or r[5]!=1:
                    raise RuntimeError("invalid replay reconstruction")
                prefixes[i] = type(w.trace).from_buffer_copy(w.trace)
                send(w)
        m = self.model
        m.cursor = (m.total-self.length)%CAP
        for case,n,swung,reward,digest in self.history:
            trace = prefixes[case]
            if fingerprint(trace,n)!=digest:
                raise RuntimeError("reconstructed observations differ, refusing to resume")
            lib.append(m.ring,m.cursor,trace,n,swung,reward)
            m.cursor = (m.cursor+n)%CAP
        m.size = min(CAP,m.total)
        return len(prefixes)

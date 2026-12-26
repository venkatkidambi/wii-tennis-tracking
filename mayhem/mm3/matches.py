"""Four matched openings, each replayed with each command in a rotating order."""
import os
from pathlib import Path
import sys
from time import perf_counter as clock
import traceback

sys.dont_write_bytecode = True
root = Path(os.environ["ROOT"])
sys.path[:0] = [str(root)]+[str(root/"build"/s) for s in ("rl1","mm2","mm3")]
from dolphin import controller,event,memory
from acquisition import frames
from benchmarks.guest import inputs
from rl0.environment import Tennis,_SWING,_REST,_polled,_write
from rl2.state import phase,load,sample
from mayhem.mm3.common import worker,library,near,rounds,gated,direct,command,policy,Log
from mayhem.mm3.vision import View

arms = gated if os.environ["MM3_SCHEDULE"]=="gated" else direct


def counters():
    # Last bytes of the two game-point counters and completed games.
    return [memory.read_u8(a) for a in (0x92140fdf,0x92140fe3,0x92140ff3)]


class Score:
    """Evaluation only. Phase boundaries and the serve script are independent."""
    def __init__(self):
        self.points = []
        self.games = []
        self.before = None

    def begin(self):
        self.before = counters()
        assert self.before[2]==len(self.games)

    def point(self,vi):
        q = sample()
        after = counters()
        step = [after[i]-self.before[i] for i in range(2)]
        # Losing advantage removes the leader's advantage instead of adding
        # one to the opponent's internal score.
        if after[:2]==[3,3] and self.before[:2] in ([4,3],[3,4]):
            step = [-step[1],-step[0]]
        if step not in ([1,0],[0,1]):
            raise RuntimeError(f"invalid score change {self.before} to {after}")
        self.points.append(dict(vi=vi,before=self.before,after=after,won=step[0],
                                last_near=int(q.hitter in near),bounces=q.bounces,
                                winner=memory.read_u8(0x9214100b)))
        print("MM3 point",len(self.points),vi,after,flush=True)

    def boundary(self,p):
        n = counters()[2]
        if n!=len(self.games)+1:
            raise RuntimeError("game counter failed")
        point = self.points[-1]
        self.games.append(point["won"])
        if p==12 and max(sum(self.games),n-sum(self.games))!=2:
            raise RuntimeError("unexpected match length")


class Series:
    def __init__(self):
        self.jobs = iter((rep,f"T{i+1}",arms[(i+worker)%4])
                         for rep in range(rounds) for i in range(4))
        self.log = Log()
        self.reset = Tennis()
        self.stopped = False
        self.last = None

    def next_match(self,ticks):
        job = next(self.jobs,None)
        if not job:
            self.log.close()
            self.stop("RL0_COMPLETE MM3")
            return
        self.rep,self.boot,self.arm = job
        folder,m = library(self.boot)
        g = self.reset
        g._saved_clock,g._snapshot = load(folder,m["tosses"]["R"])
        assert g._saved_clock[0]==3308
        self.hash = m["tosses"]["R"]["sha256"]
        g._waiting,g._waits,g._last_xfb = True,0,ticks
        self.prior = self.action = self.last = None
        self.served = 3300
        self.score = Score()
        self.starts = self.vis = self.polls = 0
        frames.recent.clear()
        _write(_REST)

    def stop(self,text):
        self.stopped = True
        _write(_REST)
        print(text,flush=True)
        os.kill(os.getpid(),2)

    def tick(self):
        if self.stopped: return
        try:
            g = self.reset
            if g._waiting:
                g._restore()
                if g._waiting: return
            vi = event.vi_info()[0]
            if vi<3308:
                inputs(vi,vi-3300)
                if vi==3260:
                    frames.listen(self.draw)
            if vi>=3260:
                frames.advance(clock())
        except Exception:
            self.stop("FAIL "+traceback.format_exc())

    def draw(self,w,h,rgb,fid,ticks):
        g = self.reset
        if self.stopped: return
        if g._waiting:
            g._last_xfb = ticks
            return
        if g._snapshot is None:
            if event.vi_info()[0]>=3308:
                self.next_match(ticks)
            return
        if g._warmup:
            g._warmup -= 1
            _write(_REST)
            return
        try:
            source,vi,_ = frames.source(w,h,rgb,ticks)
            if self.last is None:
                assert vi==3310 and phase()==8
                self.start = clock()
            elif self.last!=(vi-1,fid-1):
                raise RuntimeError("skipped callback")
            self.last = vi,fid
            if self.action is not None:
                _polled(self.action)
                self.polls += 1
            self.vis += 1
            if self.vis>90000:
                raise RuntimeError("unexpected match duration")
            p = phase()
            if p!=self.prior:
                self.entered = vi
                if p==8:
                    if self.prior is not None: self.served = None
                    self.view = View()
                    self.ctrl = policy(self.arm)
                if p==9:
                    self.opening = None
                    self.score.begin()
                if p==10 and self.prior==9:
                    self.score.point(vi)
                if p in (7,12):
                    self.score.boundary(p)
                    if p==12:
                        self.log.finish(boot=self.boot,arm=self.arm,hash=self.hash,rep=self.rep,
                                        points=self.score.points,games=self.score.games,
                                        success=int(sum(self.score.games)==2),starts=self.starts,
                                        vis=self.vis,polls=self.polls,ms=round((clock()-self.start)*1000,3))
                        print("MM3",self.boot,self.arm,self.score.games,vi,flush=True)
                        self.next_match(ticks)
                        return
            self.prior = p
            a,press,trigger = _REST,False,None
            if p==8:
                if vi-(self.entered if self.served is None else self.served)>=210:
                    self.served = vi
                    self.view = View()
                press = self.served is not None and vi-self.served<6
            elif p!=9:
                press = (vi-self.entered)%45<5
            if p in (8,9):
                self.view(rgb,fid,ticks,source)
                k = vi-self.served-27 if self.served is not None else -1
                if 0<=k<len(_SWING):
                    a = _SWING[k]
                elif p==9:
                    # Start the periodic control on the first available field.
                    # A scripted serve may still own the first few live fields.
                    if self.opening is None:
                        self.opening = vi
                    a,trigger = command(self.arm,self.ctrl,self.view,(vi-self.opening)%45)
                    self.starts += trigger is not None
            if event.vi_info()!=frames.recent[-1][:2]:
                raise RuntimeError("late input")
            _write(a)
            if press: controller.set_wiimote_buttons(0,{"A":True})
            self.action = None if press else a
            if p==9:
                self.log.sample(self.view,len(self.score.points),trigger)
        except Exception:
            self.stop("FAIL "+traceback.format_exc())


series = Series()
event.on_frameadvance(series.tick)

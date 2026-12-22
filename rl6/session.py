"""One continuous guest. Only the RL-1 observation vector enters greedy inference."""
import ctypes as C
from collections import namedtuple
import os
import sys
from time import perf_counter as clock
import traceback

sys.dont_write_bytecode = True
root = os.environ["ROOT"]
sys.path[:0] = [root,root+"/build/rl1"]
from dolphin import controller,event,memory,savestate
from acquisition import frames
from benchmarks.guest import inputs
from rl0.environment import Tennis,_SWING,_REST,_write,_polled
import rl1_vision
from rl2.state import BALL,phase
from rl2.judge import Judge
from rl4.common import VECTOR,lib
from rl5.frozen import weights

limit = int(os.environ["RL6_POINTS"])
near = (0x91C21880,0x91C3C600)  # RSPE01, same guest on both near players
Hit = namedtuple("Hit","hitter bounces")


def say(text):
    print("RL6 "+text,flush=True)


class Greedy:
    def __init__(self):
        self.net = weights()
        self.x,self.q = VECTOR(),(C.c_float*2)()

    def decide(self,vector):
        self.x[:] = vector
        return lib.infer(self.net,self.x,self.q)


class Match:
    def __init__(self):
        self.policy = Greedy()
        self.restart = Tennis()
        self.matches = 1
        self.tracker = self.judge = None
        self.wave = ()
        self.previous = self.side = None
        self.swung = self.stopped = False
        self.points = self.returns = self.misses = self.swings = self.armed = 0
        self.peak = self.streak = self.polls = self.decisions = self.valid = 0
        self.frames = self.serve_count = 0
        self.compute = self.inference = self.age = 0.
        self.first = self.served = self.entered = None
        self.last_id = self.last_vi = self.last_action = None

    def summary(self,vi):
        rate = (self.frames-1)/max(.001,clock()-self.first)
        n = max(1,self.decisions)
        say(f"POINT {self.points}  returns {self.returns}  misses {self.misses}  swings {self.swings}/{self.armed}"
            f"  best rally {self.peak}  {rate:.2f} VI/s")
        say(f"TIMING  {self.decisions} choices  {self.valid} valid fits  CPU {1000*self.compute/n:.3f} ms"
            f"  net {1e6*self.inference/n:.1f} us  source-to-input {1000*self.age/n:.2f} ms")

    def finish(self,message):
        self.stopped = True
        _write(_REST)
        say(message)
        os.kill(os.getpid(),2)

    def tick(self):
        if self.stopped:
            return
        try:
            vi = event.vi_info()[0]
            if self.restart._waiting:
                self.restart._restore()
                if self.restart._waiting:
                    return
                vi = event.vi_info()[0]
            # Leave ten fields before the toss for the restored render pipeline.
            if vi==3290 and self.restart._snapshot is None:
                self.restart._saved_clock = event.vi_info()
                self.restart._snapshot = savestate.save_to_bytes()
            if vi<3300:
                inputs(vi,vi-3300)
                if vi%900==0:
                    say(f"SCRIPT guest setup  {vi}/3300 VIs")
            if vi==3260:
                frames.listen(self.draw)
            if vi>=3260:
                frames.advance(clock())
        except Exception:
            self.finish("FAIL "+traceback.format_exc().replace("\n"," "))

    def rally(self,vi,p,hitter):
        # Possession is the episode boundary. Outcome bookkeeping cannot select a delay.
        if self.judge:
            verdict = self.judge.advance(Hit(hitter,memory.read_u32(BALL-0x2c)),p,self.swung,False)
            if verdict:
                self.returns += int(verdict>0)
                self.misses += int(verdict<0)
                self.streak += int(verdict>0)
                self.peak = max(self.streak,self.peak)
                result = "RETURN" if verdict>0 else "MISS"
                say(f"RESULT {result}  {self.judge.reason}  rally returns {self.streak}")
                self.judge = None
        opponent = p==9 and hitter and hitter not in near
        if opponent and self.side!="opponent":
            if self.judge or self.wave:
                raise RuntimeError("overlapping incoming episodes")
            self.judge = Judge(Hit(hitter,0),p)
            self.armed += 1
            self.swung = False
            self.opened = vi
        self.side = ("opponent" if opponent else "near") if p==9 else None

    def draw(self,w,h,rgb,fid,ticks):
        if self.restart._waiting:
            self.restart._last_xfb = ticks
            return
        if self.stopped or event.vi_info()[0]<3300:
            return
        try:
            stamp = frames.source(w,h,rgb,ticks)
            if stamp is None:
                raise RuntimeError("invalid one-VI RGB handoff")
            source,vi,origin = stamp
            if event.vi_info()!=frames.recent[-1][:2] or (self.last_vi is not None and
                    (vi!=self.last_vi+1 or fid!=self.last_id+1)):
                raise RuntimeError("nonconsecutive callback")
            self.last_vi,self.last_id = vi,fid
            if self.last_action is not None:
                _polled(self.last_action)
                self.polls += 1
            if self.first is None:
                self.first = clock()
            self.frames += 1
            p = phase()
            hitter = memory.read_u32(BALL-0x1c)
            if p!=self.previous:
                self.entered = vi
                if p==8:
                    self.served = None
                    self.streak = 0
                if p==9:
                    server = "guest" if hitter in near else "opponent"
                    say(f"PLAY {server} serve  VI {vi}")
                if p not in (8,9):
                    self.wave = ()
                    self.tracker = None
                if p==7:
                    say("SCRIPT change of service")
                if p==12:
                    self.matches += 1
                    say(f"SCRIPT match over  |  opening reset for match {self.matches}")
                    self.restart._last_xfb = ticks
                    self.restart._waits = 0
                    self.restart._waiting = True
                    self.previous = self.side = self.judge = None
                    self.last_id = self.last_vi = self.last_action = None
                    frames.recent.clear()
                    _write(_REST)
                    return
            self.rally(vi,p,hitter)
            if p==10 and self.previous==9:
                self.points += 1
                self.summary(vi)
                if self.points==limit:
                    self.finish(f"COMPLETE  {self.frames} frames  {self.polls} checked polls  {self.serve_count} tosses  {self.matches} matches")
                    return
            self.previous = p
            press = False
            if p==8:
                # The opposing server starts play on its own in phase 8.
                # Never send a serve command in phase 9, even on a retry.
                if vi==3300 or vi-(self.entered if self.served is None else self.served)>=210:
                    self.served = vi
                    self.serve_count += 1
                    self.tracker = rl1_vision.create()
                    say(f"SCRIPT toss {self.serve_count}  serve at VI {vi+27}")
                if self.served is not None:
                    press = vi-self.served<6
                    if vi==self.served+27:
                        self.wave = _SWING
            elif p!=9:
                press = (vi-self.entered)%45<5
            if p in (8,9) and self.tracker is None:
                self.tracker = rl1_vision.create()
            t = clock()
            if self.tracker:
                kind,x = self.tracker(rgb,fid,ticks,source)
            choice = self.judge is not None and not self.swung
            if choice:
                started = clock()
                action = self.policy.decide(x)
                self.inference += clock()-started
                self.valid += int(x[11])
                self.decisions += 1
                if action:
                    self.swung = True
                    self.swings += 1
                    self.wave = _SWING[:12]
            if event.vi_info()!=frames.recent[-1][:2]:
                raise RuntimeError("late action")
            accel = self.wave[0] if self.wave else _REST
            if self.wave:
                self.wave = self.wave[1:]
            _write(accel)
            if press:
                controller.set_wiimote_buttons(0,{"A":True})
            self.last_action = None if press else accel
            if choice:
                elapsed = clock()-t
                self.compute += elapsed
                self.age += clock()-origin
                if action or (vi-self.opened)%45==0:
                    a = "SWING" if action else "WAIT"
                    wait,swing = self.policy.q
                    say(f"DQN {a:5}  VI {vi}  +{vi-self.opened}  Q(wait) {wait:+.3f}  Q(swing) {swing:+.3f}"
                        f"  {kind}  {elapsed*1000:.2f} ms")
        except Exception:
            self.finish("FAIL "+traceback.format_exc().replace("\n"," "))


match = Match()
say("Frozen RL-4 best  |  CPU greedy  |  Metal 1x  |  SCRIPT serves, DQN returns")
event.on_frameadvance(match.tick)

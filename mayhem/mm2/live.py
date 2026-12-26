"""Felk native one-VI handoff. The referee only receives already selected actions."""
from collections import namedtuple
from math import isfinite
import json
import os
import sys
from time import perf_counter as clock
import traceback

sys.dont_write_bytecode = True
root = os.environ["ROOT"]
sys.path[:0] = [root,root+"/build/rl1",root+"/build/mm2"]
from dolphin import controller, event, memory, savestate
from acquisition import frames
from benchmarks.guest import inputs
from rl0.environment import Tennis, _REST, _SWING, _polled, _write
from rl2.judge import Judge
from rl2.state import BALL, phase
from mayhem.mm2.control import Config, Control
from mayhem.mm2.scene import ROLES, Scene

cfg = Config(**json.loads(os.environ["MM2_CONFIG"]))
limit = int(os.environ["MM2_POINTS"])
near = (0x91c21880,0x91c3c600)
Hit = namedtuple("Hit","hitter bounces")


def say(message):
    print("MM2 "+message,flush=True)


class Score:
    def __init__(self):
        self.judge = None
        self.opponent = False
        self.returns = self.misses = self.faults = self.incoming = 0
        self.starts = self.outgoing = self.attempts = 0

    def observe(self,p,start):
        hit = Hit(memory.read_u32(BALL-0x1c),memory.read_u32(BALL-0x2c))
        if self.judge:
            result = self.judge.advance(hit,p,self.attempts>0,False)
            if result:
                self.returns += result>0
                self.misses += result<0
                self.faults += self.judge.reason=="fault"
                say(f"RESULT {self.judge.reason}   {self.attempts} bursts on incoming ball")
                self.judge = None
        incoming = p==9 and hit.hitter and hit.hitter not in near
        if incoming and not self.opponent:
            self.judge = Judge(hit,p)
            self.incoming += 1
            self.attempts = 0
        self.opponent = bool(incoming)
        if start is not None:
            self.starts += 1
            if incoming:
                self.attempts += 1
            else:
                self.outgoing += 1


class Match:
    def __init__(self):
        self.reset = Tennis()
        self.scene = self.prior = self.served = self.last = self.action = None
        self.first = self.entered = None
        self.stopped = False
        self.score = Score()
        self.fields = self.polls = self.points = self.aborts = self.active = 0
        self.cpu = self.age = self.peak = 0.
        self.both = self.ball = self.scored = self.wrong = self.valid = self.missing = 0
        self.error = 0.
        self.audit = None
        if int(os.environ["MM2_AUDIT"]):
            from mayhem.mm2.audit import Reference
            self.audit = Reference()

    def stop(self,text):
        self.stopped = True
        _write(_REST)
        say(text)
        os.kill(os.getpid(),2)

    def tick(self):
        if self.stopped:
            return
        try:
            g = self.reset
            if g._waiting:
                g._restore()
                if g._waiting:
                    return
            vi = event.vi_info()[0]
            if vi==3290 and g._snapshot is None:
                g._saved_clock = event.vi_info()
                g._snapshot = savestate.save_to_bytes()
            if vi<3300:
                inputs(vi,vi-3300)
                if vi%900==0:
                    say(f"SETUP guest selection {vi}/3300")
            if vi==3260:
                frames.listen(self.draw)
            if vi>=3260:
                frames.advance(clock())
                if self.audit:
                    self.audit.sample(vi)
        except Exception:
            self.stop("FAIL "+traceback.format_exc().replace("\n"," "))

    def new_scene(self):
        self.scene = Scene()
        self.control = Control(cfg,_SWING)

    def advance(self,p,vi):
        if p!=self.prior:
            self.entered = vi
            if p==8:
                self.served = None
                self.new_scene()
            elif p!=9:
                self.scene = self.served = None
        press = False
        if p==8:
            since = self.entered if self.served is None else self.served
            if vi==3300 or vi-since>=210:
                self.served = vi
                self.new_scene()
                say(f"SERVE scripted toss at VI {vi}")
            press = self.served is not None and vi-self.served<6
        elif p!=9:
            press = (vi-self.entered)%45<5
        return press

    def summary(self):
        s = self.score
        n = max(1,self.active)
        rate = (self.fields-1)/max(clock()-self.first,.001)
        say(f"POINT {self.points} | returns {s.returns}/{s.incoming}  misses {s.misses} incl {s.faults} faults"
            f" | bursts {s.starts}  outgoing {s.outgoing}  aborts {self.aborts}")
        say(f"VISION {self.active} frames  pair {self.both/n:.1%}  ball {self.ball/n:.1%}"
            f" | CPU {1000*self.cpu/n:.3f} ms  max {1000*self.peak:.2f}  age {1000*self.age/n:.2f} ms  {rate:.2f} VI/s")
        if self.audit:
            say(f"AUDIT projected ball {self.scored}/{self.valid}  MAE {self.error/max(self.scored,1):.3f} px"
                f"  >5px {self.wrong}  unscored {self.missing}")

    def draw(self,w,h,rgb,fid,ticks):
        if self.reset._waiting:
            self.reset._last_xfb = ticks
            return
        if self.stopped or event.vi_info()[0]<3300:
            return
        try:
            stamp = frames.source(w,h,rgb,ticks)
            if stamp is None:
                raise RuntimeError("invalid RGB handoff")
            source,vi,origin = stamp
            if self.last and self.last!=(vi-1,fid-1):
                raise RuntimeError("nonconsecutive callback")
            self.last = vi,fid
            if self.action is not None:
                _polled(self.action)
                self.polls += 1
            if self.first is None:
                self.first = clock()
            self.fields += 1
            p = phase()
            press = self.advance(p,vi)
            t = clock()
            a,start = _REST,None
            scene = self.scene
            if scene:
                scene(rgb,fid,ticks,source)
                k = vi-self.served-27 if self.served is not None else -1
                if 0<=k<len(_SWING):
                    a = _SWING[k]
                elif p==9:
                    prior = self.control.aborts
                    a,start = self.control.step(scene)
                    self.aborts += self.control.aborts-prior
            if event.vi_info()!=frames.recent[-1][:2]:
                raise RuntimeError("late action")
            _write(a)
            if press:
                controller.set_wiimote_buttons(0,{"A":True})
            self.action = None if press else a
            elapsed = clock()-t
            if scene:
                self.active += 1
                self.cpu += elapsed
                self.peak = max(self.peak,elapsed)
                self.age += clock()-origin
                self.both += all(q.source!="missing" for q in scene.poses)
                self.ball += scene.kind!="abstain"
                if self.audit and p==9:
                    err = self.audit.error(scene)
                    if err is None:
                        self.missing += 1
                    else:
                        self.valid += 1
                        if isfinite(err):
                            self.scored += 1
                            self.error += err
                            self.wrong += err>5
                if start is not None:
                    r = scene.relative[start]
                    say(f"BURST {ROLES[start]} F{fid}  {r.proximity:.2f} heads  closing {r.closing:.0f} px/s"
                        f"  ball ({scene.u:.0f},{scene.v:.0f})  {1000*elapsed:.2f} ms")
                elif scene.poses[0].source=="seed" or (p==9 and vi%120==0):
                    say(f"TRACK F{fid}  ball {scene.kind}  front {scene.poses[0].source}  back {scene.poses[1].source}")
            self.score.observe(p,start)
            if p==10 and self.prior==9:
                self.points += 1
                self.summary()
                if self.points==limit:
                    self.stop(f"COMPLETE {self.fields} VIs  {self.polls} checked polls")
                    return
            self.prior = p
            if p==12:
                say("MATCH complete, restoring opening setup")
                self.reset._last_xfb = ticks
                self.reset._waits = 0
                self.reset._waiting = True
                self.last = self.action = self.prior = None
                frames.recent.clear()
                if self.audit:
                    self.audit.samples.clear()
                _write(_REST)
        except Exception:
            self.stop("FAIL "+traceback.format_exc().replace("\n"," "))


match = Match()
say(f"Metal 1x | {cfg.shape} 20 Hz x {cfg.duration} VIs | cooldown {cfg.cooldown} | scripted serves, visual returns")
event.on_frameadvance(match.tick)

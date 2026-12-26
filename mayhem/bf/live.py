"""One persistent Wii Sports session. DIC times serves and rapid returns."""
from collections import Counter
import ctypes
import json
from math import dist
import os
from pathlib import Path
import sys
from time import perf_counter as clock
import traceback

sys.dont_write_bytecode = True
root = Path(os.environ["ROOT"])
sys.path[:0] = [str(root)]+[str(root/"build"/s) for s in ("rl1","mm2")]
from dolphin import controller,event,memory
from acquisition import frames
from benchmarks.guest import inputs
from rl0.environment import _REST,_SWING,_polled,_write
from rl2.state import phase,sample
from rl2.judge import Judge
from mayhem.mm2.scene import Scene
from mayhem.mm3 import common
from mayhem.mm3.common import animation,near,tile,out,worker
from mayhem.mm3.outcomes import validate
from mayhem.bf.policy import Cycle
from mayhem.bf.rapid import Rapid
from mayhem.bf.serve import Apex
from mayhem.bf.profiles import name
from mayhem.bf.scores import read_panel,save_stamp
from mayhem.motion import report

# Use MM-3's score observer, disabling its own file sink and match loop.
common.Log = lambda: None
from mayhem.mm3 import matches
matches.series.stopped = True
(ctypes.c_uint64*8).in_dll(ctypes.CDLL(None),"mm4_counters")[:2] = 4,2
who = name(int(os.environ["BF_SLOT"]))
limit = int(os.environ["BF_LIMIT"])
swing = os.environ["BF_SWING"]
service = os.environ.get("BF_SERVE","fixed")
policy = {"rapid":Rapid,"cycle":Cycle}[swing]
samples = ("positive","negative") if swing=="rapid" else ("dir0","dir1","dir2","dir3")
journal = out/"results.jsonl"
pending = out/"pending.json"
status = out/"live.json"


def publish(path,row):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(row,separators=(",",":"),allow_nan=False))
    temp.replace(path)


def setup(vi):
    if 1120<=vi<1450:
        controller.set_wiimote_pointer(0,-.56,.10)
        controller.set_wiimote_buttons(0,{"A":vi%30<6,"B":False})
    else:
        inputs(vi,vi-3300)


class Session:
    def __init__(self):
        self.history = [json.loads(s) for s in journal.read_text().splitlines()] if journal.exists() else []
        self.prior = self.last = self.action = self.end = self.score = None
        self.stopped = False
        self.start = self.pulse = 0
        self.stats = Counter()

    def stop(self,msg):
        self.stopped = True
        _write(_REST)
        print("BF",who,msg,flush=True)
        os.kill(os.getpid(),2)

    def tick(self):
        if self.stopped: return
        try:
            vi = event.vi_info()[0]
            if vi<2240: setup(vi)
            if vi==2200: frames.listen(self.draw)
            if vi>=2200: frames.advance(clock())
        except Exception:
            self.stop("FAIL "+traceback.format_exc())

    def commit(self,skill):
        row = json.loads(pending.read_text())
        if row["number"]==len(self.history): return
        assert row["number"]==len(self.history)+1
        stamp,raw = save_stamp(out)
        if stamp==row["before_save"]:
            raise RuntimeError("no persistent tennis save change")
        row.update(after=skill,after_save=stamp,saved_skill=raw)
        with journal.open("a") as stream:
            stream.write(json.dumps(row,separators=(",",":"))+"\n")
            stream.flush()
            os.fsync(stream.fileno())
        self.history.append(row)
        print("BF saved",who,len(self.history),row["before"],skill,flush=True)
        if len(self.history)>=limit:
            self.stop("RL0_COMPLETE BF")

    def begin(self,vi):
        self.before,self.opponents = read_panel(who,True)
        self.stamp,raw = save_stamp(out)
        if pending.exists():
            row = json.loads(pending.read_text())
            if row["number"]>len(self.history) and self.stamp!=row["before_save"]:
                self.commit(self.before)
                if self.stopped:return
            elif row["number"]>len(self.history):
                with (out/"unsaved.jsonl").open("a") as f:
                    f.write(json.dumps(row)+"\n")
        if self.history:
            last = self.history[-1]
            assert last["after"]==self.before and last["after_save"]==self.stamp,(last["after"],self.before)
        elif self.before!=0:
            raise RuntimeError("not a fresh Mii")
        self.score = matches.Score()
        self.stats = Counter()
        self.tosses = []
        self.start,self.began = vi,clock()
        self.previous_anim = [False,False]
        self.action = None
        self.end = None
        print("BF begin",who,len(self.history)+1,self.before,self.opponents,flush=True)

    def finish(self,vi):
        assert tile.is_tiled()==1
        points,games = self.score.points,self.score.games
        validate(points,games)
        assert self.stats["commands"]==self.stats["adc"]
        assert self.stats["incoming"]==sum(self.stats[k] for k in ("returns","miss","fault","opponent_error"))
        row = dict(number=len(self.history)+1,name=who,swing=swing,before=self.before,before_save=self.stamp,
                   service=service,tosses=self.tosses,
                   opponents=self.opponents,points=points,games=games,won=int(sum(games)==2),
                   frames=vi-self.start+1,seconds=clock()-self.began,stats=self.stats)
        publish(pending,row)
        self.pending_number = row["number"]
        self.end,self.score = vi,None

    def observe(self,p,vi):
        # Possession, bounce and score are observers only. Count opponent errors
        # separately from missed legal incoming balls.
        q = sample()
        if self.served is not None and p==9 and vi-self.entered in (0,3) and q.hitter in near:
            row = self.tosses[-1]
            if vi==self.entered:
                row.update(live=vi,origin=q[3:])
            elif "origin" in row:
                speed = dist(row["origin"],q[3:])/3
                row.update(end=q[3:],speed=speed)
                self.stats["fast"] += int(speed>6)
                print("BF serve",who,row.get("delay"),round(speed,3),flush=True)
        if self.judge:
            result = self.judge.advance(q,p,True,False)
            if result:
                reason = "returns" if result>0 else self.judge.reason
                if reason=="miss" and self.score.points[-1]["won"]:
                    reason = "opponent_error"
                self.stats[reason] += 1
                if self.judge.contact:
                    self.stats["hit"+str(near.index(self.judge.contact))] += 1
                self.judge = None
        incoming = p==9 and q.hitter and q.hitter not in near
        if incoming and not self.opponent:
            assert self.judge is None
            self.judge = Judge(q,p)
            self.stats["incoming"] += 1
        self.opponent = incoming
        for j,addr in enumerate(near):
            active = bool(animation(addr)&1)
            if active and not self.previous_anim[j]:
                self.stats["animation"+str(j)] += 1
                if self.commanded:
                    self.stats["post_command"+str(j)] += 1
            self.previous_anim[j] = active

    def draw(self,w,h,rgb,fid,ticks):
        if self.stopped or event.vi_info()[0]<2240: return
        try:
            vi = event.vi_info()[0]
            p = phase()
            # Result menus may re-present the same XFB. Enforce continuity on
            # every field from service through the verified final score.
            if self.score is not None and self.last is not None and self.last!=(vi-1,fid-1):
                raise RuntimeError(f"callback gap {self.last} -> {vi},{fid}")
            self.last = (vi,fid) if self.score is not None or p==8 else None
            if vi-self.pulse>=240:
                if tile.is_tiled()!=1:raise RuntimeError("Sidecar tile unavailable")
                publish(status,dict(vi=vi,phase=p,skill=getattr(self,"before",0),
                                    points=len(self.score.points) if self.score else 0,stats=self.stats))
                self.pulse = vi
            if self.score is None:
                if self.end is None:
                    if vi>5100:raise RuntimeError("initial menu timed out")
                    if p!=8:
                        setup(vi)
                        return
                else:
                    age = vi-self.end
                    if age>4500:raise RuntimeError(f"rematch stalled phase {p}")
                    if age>=1020 and len(self.history)<self.pending_number:
                        self.commit(read_panel(who,False)[0])
                        if self.stopped:return
                    if p!=8:
                        _write(_REST)
                        controller.set_wiimote_pointer(0,0.,-.85 if age>1050 else 0.)
                        controller.set_wiimote_buttons(0,{"A":vi%45<5})
                        return
                    if age<=1020:raise RuntimeError("early rematch")
                self.begin(vi)
                if self.stopped:return
                self.prior = None
            if vi-self.start>180000:raise RuntimeError("match timed out")
            source,delivery,_ = frames.source(w,h,rgb,ticks)
            assert vi==delivery
            if self.action is not None:
                _polled(self.action)
                self.stats["polls"] += 1
                if self.directional:
                    expected,_ = report(self.action)
                    assert tuple(memory.read_s16(0x80410702+j)+512 for j in (0,2,4))==expected
                    self.stats["adc"] += 1
            if p!=self.prior:
                self.entered = vi
                if p==8:
                    self.served = self.fire = self.judge = None
                    self.commanded = self.opponent = False
                    self.view,self.ctrl = Scene(),policy()
                    self.previous_anim = [False,False]
                elif p==9:
                    self.score.begin()
                elif p==10 and self.prior==9:
                    self.score.point(vi)
                elif p in (7,12):
                    self.score.boundary(p)
                    if p==12:
                        self.finish(vi)
                        _write(_REST)
                        return
            self.prior = p
            if p in (9,10):
                self.observe(p,vi)
            accel,press = _REST,False
            self.directional = False
            if p==8 and vi-(self.served or self.entered)>=210:
                self.served = vi
                self.fire = None
                self.trigger = Apex() if service=="dic" else None
                self.tosses.append(dict(toss=vi))
                self.view = Scene()
                self.stats["serves"] += 1
            if p in (8,9):
                self.view(rgb,fid,ticks,source)
                self.stats["vision"] += 1
                self.stats["both"] += all(t.source!="missing" for t in self.view.poses)
                self.stats["ball"] += self.view.kind not in ("abstain","verified")
                t = vi-self.served if self.served else -1
                if p==8 and t>=0 and self.fire is None:
                    ready = self.trigger.step(self.view) if self.trigger else t==27
                    if ready:
                        self.fire = vi
                        self.tosses[-1].update(delay=t,source=source,
                                             lead=self.trigger.lead if self.trigger else None)
                if self.fire is not None and vi-self.fire<len(_SWING):
                    accel = _SWING[vi-self.fire]
                elif p==9:
                    accel,role,index = self.ctrl.step(self.view)
                    if index is not None:
                        self.directional = self.commanded = True
                        self.stats["commands"] += 1
                        self.stats[samples[index]] += 1
                        self.stats["target"+str(role)] += 1
                else:
                    press = 0<=t<6
            else:
                press = (vi-self.entered)%45<5
            assert event.vi_info()==frames.recent[-1][:2]
            _write(accel)
            if press:controller.set_wiimote_buttons(0,{"A":True})
            self.action = None if press else accel
        except Exception:
            self.stop("FAIL "+traceback.format_exc())


game = Session()
event.on_frameadvance(game.tick)

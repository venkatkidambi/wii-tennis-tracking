"""Run the MM-3 Series callback with a bounded in-memory audit sink."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
from time import perf_counter as clock
import traceback
import zlib

sys.dont_write_bytecode = True
root = Path(os.environ["ROOT"])
sys.path[:0] = [str(root)]+[str(root/"build"/s) for s in ("rl1","mm2","mm3")]
from mayhem.mm3 import common
from mayhem.mm3.vision import View

out,worker = common.out,common.worker
stream = (out/f"worker{worker}.jsonl").open("x")
tasks = json.loads(os.environ["MM4_TASKS"])
stock = os.environ["MM4_STOCK"]=="1"
native = (ctypes.c_uint64*8)
counters = native() if stock else native.in_dll(ctypes.CDLL(None),"mm4_counters")
sample = common.Log.sample


def emit(kind,**data):
    stream.write(json.dumps(dict(kind=kind,time=clock(),**data),separators=(",",":"),allow_nan=False)+"\n")
    stream.flush()


def configure(interval,raw):
    assert interval>=1 and raw in (0,1,2)
    counters[:2] = interval,raw


class Observed(View):
    def __call__(self,*args):
        result = super().__call__(*args)
        if audit.probe:
            audit.crcs[-1] = 1
        audit.observations.update(repr((result,self.poses,self.relative,self.growth,self.hands)).encode())
        audit.vision += 1
        audit.compute += self.ns+self.hand_ns
        return result


class Audit:
    def start(self,job):
        self.job = job
        self.probe = "original" in job
        if self.probe:
            self.crcs = bytearray()
            self.timeline = hashlib.sha256()
        self.vision = self.compute = self.scored = self.renders = 0
        self.rgb = hashlib.sha256()
        self.observations = hashlib.sha256()
        self.actions = hashlib.sha256()
        self.trace = hashlib.sha256()
        self.csv,self.index = self,0
        self.start_time = None
        self.tiled = True
        configure(job["interval"],job["raw"])
        emit("reset",job=job)

    def writerow(self,row):
        # Exact MM-3 report.digest field order, excluding trial, FID and host clocks.
        self.trace.update((",".join(map(str,[*row[1:3],row[4],*row[7:]]))+"\n").encode())

    def sample(self,view,point,trigger):
        self.scored += 1
        self.actions.update(bytes([2 if trigger is None else trigger+1]))
        if self.job["audit"]:
            sample(self,view,point,trigger)

    def finish(self,**fields):
        self.tiled &= bool(common.tile.is_tiled()==1)
        delta = [v-u for v,u in zip(counters,self.before)]
        if self.probe:
            fields.update(fingerprints=self.crcs.hex(),timeline=self.timeline.hexdigest())
        emit("result",job=self.job,start=self.start_time,tiled=self.tiled,
             rgb=self.rgb.hexdigest(),observations=self.observations.hexdigest(),
             decisions=self.actions.hexdigest(),mm3=self.trace.hexdigest() if self.job["audit"] else None,
             scored=self.scored,vision=self.vision,compute=self.compute,rendered=self.renders,
             native=delta[2:],**fields)

    def close(self):
        stream.close()


# MM-3 registers its VI callback at import. Supply the numerical sink before
# registration, then replace only the work iterator and add observation audits.
audit = Audit()
common.Log = lambda: audit
from mayhem.mm3 import matches as m
series = m.series
m.View = Observed
draw = series.draw
release = os.environ["MM4_RELEASE"]=="1"
read_snapshot = m.load


def load(folder,meta):
    # The tuning runs restore the same toss over and over in one process.
    g = series.reset
    if g._snapshot and series.hash==meta["sha256"]:
        return g._saved_clock,g._snapshot
    return read_snapshot(folder,meta)


if not release:
    m.load = load


def jobs():
    for job in tasks:
        audit.start(job)
        yield job["id"],job["boot"],job["arm"]
    if os.environ["MM4_QUEUE"]=="1":
        for p in sorted(out.glob("job*.json")):
            try:
                p.rename(dest:=out/f"claimed-{worker}-{p.name}")
            except FileNotFoundError:
                continue
            job = json.loads(dest.read_text())
            audit.start(job)
            yield job["id"],job["boot"],job["arm"]


def measured_draw(w,h,rgb,fid,ticks):
    g = series.reset
    if series.stopped or g._waiting or g._snapshot is None or g._warmup:
        return draw(w,h,rgb,fid,ticks)
    try:
        if audit.start_time is None:
            # The restore and warmup are complete. Series uses None for pre-boot
            # and loads a new verified snapshot before each subsequent restore.
            if release:
                g._snapshot = b""
            audit.start_time = clock()
            audit.before = tuple(counters)
            audit.first = fid
            emit("active",id=audit.job["id"])
        audit.renders += 1
        crc = zlib.crc32(rgb)
        audit.rgb.update(struct.pack("<QQI",fid-audit.first,ticks,crc))
        if audit.probe:
            audit.crcs.extend(struct.pack("<IB",crc,0))
            audit.timeline.update(struct.pack("<QQ",fid-audit.first,ticks))
        job = audit.job
        prior = len(series.score.points)
        draw(w,h,rgb,fid,ticks)
        if series.stopped or g._waiting:
            return
        audit.actions.update(struct.pack("<?3d",series.action is None,*(series.action or m._REST)))
        if len(series.score.points)>prior:
            emit("point",id=job["id"],vi=series.vis,points=prior+1)
        if series.vis%240==0:
            audit.tiled &= bool(common.tile.is_tiled()==1)
            emit("tick",id=job["id"],vi=series.vis,points=len(series.score.points),tiled=audit.tiled)
        if job["limit"] and len(series.score.points)==job["limit"]:
            audit.finish(boot=series.boot,arm=series.arm,hash=series.hash,rep=series.rep,
                         points=series.score.points,games=series.score.games,success=None,
                         starts=series.starts,vis=series.vis,polls=series.polls,
                         ms=(clock()-series.start)*1000)
            series.next_match(ticks)
    except Exception:
        series.stop("FAIL "+traceback.format_exc())


emit("boot",pid=os.getpid())
configure(tasks[0]["interval"],tasks[0]["raw"])
series.jobs = jobs()
series.draw = measured_draw

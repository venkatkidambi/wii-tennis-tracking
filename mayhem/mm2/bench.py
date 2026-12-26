"""Embedded deterministic comparison. One VI per command, no stored images."""
import ctypes
import json
import math
import os
from pathlib import Path
import sys
from time import perf_counter as clock, perf_counter_ns
from types import coroutine

sys.dont_write_bytecode = True
root = Path(os.environ["ROOT"])
sys.path[:0] = [str(root),str(root/"build/rl1"),str(root/"build/mm2")]
from dolphin import event
from mayhem.game import Motion
from mayhem.mm2.control import Config, Control
from mayhem.mm2.scene import ROLES, Scene
from mayhem.mm2.audit import Reference
from rl0.environment import _SWING
from rl3.environment import Tennis

config = Config(**json.loads(os.environ["MM2_CONFIG"]))
tile = ctypes.CDLL(str(root/"build/rl4/tile.dylib"))
tile.tile(int(os.environ["MM2_TILE"]))
boots = os.environ["MM2_BOOTS"].split(",")
ref = Reference()


def library(boot):
    assert boot in ("T1","T2","T3","T4","V1","V2")
    folder = root/"build/rl3/library"/boot
    m = json.loads((folder/"manifest.json").read_text())
    assert m["boot"]==boot and m["split"]==("validation" if boot.startswith("V") else "train")
    return folder,m


class Game(Motion):
    prefix_ref = ()

    def _restore(self):
        super()._restore()
        if not self._waiting:
            ref.samples.clear()
            if self.starting:
                ref.samples.extend(self.prefix_ref)

    @coroutine
    def sample_input(self, accel):
        yield (accel,),1


class Match(Tennis):
    def __init__(self):
        self.episode = 0
        self._game = Game(*library(boots[0]))
        self._game._factory = Scene


async def trial(env, key, mode):
    begin = clock()
    first = await env.reset(key)
    game = env._game
    scene = game.tracker
    control = Control(config,_SWING,mode)
    start = clock()
    triggers, costs = [], []
    contact = None
    ready = [0,0]
    valid = measured = wrong = scored = 0
    error_sum = 0.
    while game.active:
        age = game.elapsed
        assert scene.vi+1==first.delivery_vi+age
        t = perf_counter_ns()
        command, role = control.step(scene,age)
        costs.append(scene.ns+perf_counter_ns()-t)
        # The independent reference can be unavailable on the first restored image.
        err = ref.error(scene)
        if err is not None:
            valid += 1
            if math.isfinite(err):
                scored += 1
                error_sum += err
                wrong += err>5
        measured += scene.kind not in ("abstain","verified")
        for i,p in enumerate(scene.poses):
            ready[i] += p.source!="missing"
        if role is not None:
            game.swung = True
            triggers.append(dict(age=age,role=ROLES[role] if role>=0 else "timer",
                                 fid=scene.fid,vi=scene.vi,incoming=game.judge.contact is None,
                                 source=scene.kind,err=round(err,3) if err is not None and math.isfinite(err) else None,
                                 distance=round(scene.relative[role].proximity,3) if role>=0 else None,
                                 closing=round(scene.relative[role].closing,2) if role>=0 else None,
                                 growth=round(scene.growth,3) if math.isfinite(scene.growth) else None))
        await game.sample_input(command)
        if game.judge.contact and contact is None:
            contact = game.elapsed
    elapsed = clock()-start
    assert len(costs)==game.elapsed and game.reward in (-1,1) and tile.is_tiled()==1
    assert game.judge.reason!="uncommanded"
    return dict(key=key,mode=mode,reward=game.reward,reason=game.judge.reason,
                contact=contact,hitter=game.judge.contact,frames=len(costs),triggers=triggers,
                aborted=control.aborts,players=ready,measured=measured,refs=valid,scored=scored,
                wrong=wrong,error_sum=round(error_sum,4),compute_ns=sum(costs),
                reset_ms=round((start-begin)*1000,3),ms=round(elapsed*1000,3))


async def compare(env):
    g = env._game
    for boot in boots:
        g.library, manifest = library(boot)
        g.cases = {c["key"]:c for c in manifest["cases"] if "state" in c}
        g.tosses = manifest["tosses"]
        with (Path(os.environ["MM2_OUT"])/(boot+".jsonl")).open("x") as f:
            for key in g.cases:
                for mode in ("fixed","vision","near_fixed","proximity"):
                    result = await trial(env,key,mode)
                    f.write(json.dumps(result,allow_nan=False,separators=(",",":"))+"\n")
                f.flush()
                print("MM2",key,"complete",flush=True)


env = Match()
env.run(compare)


def observe():
    game = env._game
    if (game.active or game.preparing or game.starting) and not game._waiting:
        ref.sample(event.vi_info()[0])
        if game.preparing:
            game.prefix_ref = tuple(ref.samples)


event.on_frameadvance(observe)

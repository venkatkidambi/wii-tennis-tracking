"""Reconstruct a full point prefix when restoring after the opening RGBs changes Rapid."""
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(os.environ["ROOT"])))
from mayhem.bf import sweep_guest as sweep
from mayhem.bf.rapid import Rapid
from dolphin import controller, event
import rl0.environment as rgb

prepare = sweep.prepare


async def press_a(g):
    # RL-0's standard poll requires every button released. This single menu
    # command has the same checks except that A must be down for the next poll.
    apply,polled = g._apply,rgb._polled

    def press(vi):
        apply(vi)
        controller.set_wiimote_buttons(0,{"A":True})

    def verify(expected):
        assert expected==rgb._REST
        actual = controller.get_wiimote_acceleration(0)
        assert all(abs(a-b)<=.00001 for a,b in zip(actual,expected))
        assert controller.get_wiimote_pointer(0)==(0.,0.)
        assert {k for k,v in controller.get_wiimote_buttons(0).items() if v}=={"A"}
        return actual

    try:
        g._apply,rgb._polled = press,verify
        await g.step()
    finally:
        g._apply,rgb._polled = apply,polled


async def from_previous(g,job):
    previous = job["previous"]
    await prepare(g,previous)
    g.prefix.clear()
    await g.step()
    assert sweep.phase()==9 and list(sweep.sample())==previous["entry"]
    ctrl = Rapid()
    start = job["state"]["clock"][0]-4
    while sweep.phase()==9:
        assert event.vi_info()[0]<start
        await sweep.send(ctrl.step(g.tracker)[0])
    end = event.vi_info()[0]
    assert end<start and sweep.phase()==10
    prior = None
    for vi in range(end,start):
        p = sweep.phase()
        if p!=prior:
            entered,prior = vi,p
            print("BF transition",entered,p,"expected opening",start,flush=True)
        assert p not in (8,9,12)
        g.preparing = vi==start-1
        if (vi-entered)%45<5:
            await press_a(g)
        else:
            await g.step()
    assert sweep.phase()==8 and g.prefix[0].delivery_vi==start
    g.fork_at = job["live"]-2
    await g.step(frames=job["live"]-1-start)
    assert g.fork_at is None and sweep.phase()==8
    g._saved_clock = g.fork_clock
    g.preparing = False


sweep.prepare = from_previous

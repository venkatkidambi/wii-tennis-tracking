"""Single-core Felk environment. Run an async episode loop on the emulation thread."""
from collections import namedtuple
import math
import os
import time
import traceback
from types import coroutine

from dolphin import controller, event, savestate
from acquisition import frames
from benchmarks.guest import inputs

Observation = namedtuple("Observation", "episode frame_id xfb_ticks source_vi delivery_vi rgb")
NEUTRAL, SWING, RETURN = "neutral", "swing", "return"
_REST = (0.0, 0.0, 9.80665)
_SWING = tuple((v, v, v+8) for v in (32*math.sin(k*1.2) for k in range(13)))
_BUTTONS = dict.fromkeys("A B One Two Plus Minus Home Up Down Left Right".split(), False)
# RSPE01, NTSC. Between alternate XFBs the two field lengths total this many ticks.
_TWO_FIELDS = 24_324_300
_SAVE_VI = 3308


def _write(acceleration):
    controller.set_wiimote_buttons(0, _BUTTONS)
    controller.set_wiimote_pointer(0, 0, 0)
    controller.set_wiimote_acceleration(0, *acceleration)


def _polled(expected):
    # Felk getters return the last polled input, not the currently queued override.
    actual = controller.get_wiimote_acceleration(0)
    if (not all(abs(a-b)<=0.00001 for a,b in zip(actual,expected)) or
            any(controller.get_wiimote_buttons(0).values()) or
            controller.get_wiimote_pointer(0)!=(0.0,0.0)):
        raise RuntimeError(f"unexpected Wiimote poll: {actual}, wanted {expected}")
    return actual


class Tennis:
    """One in-memory toss checkpoint. The caller yields only at reset and step."""
    def __init__(self, tracker_factory=None, audit=None):
        self._factory = tracker_factory
        self._audit = audit
        self.tracker = None
        self.episode = 0
        self._boot = 0
        self._last_xfb = None
        self._waiting = False
        self._finished = False
        self._need_draw = False
        self._issued = None
        self._last_frame = None
        self._warmup = 0
        self._snapshot = None

    @coroutine
    def reset(self):
        """Restore the same bytes, clear history, and return the first clean observation."""
        return (yield None)

    @coroutine
    def step(self, action=NEUTRAL, frames=None):
        """Neutral lasts one or more VIs. The two fixed swings last 13 and 12 VIs."""
        if not self.episode:
            raise RuntimeError("reset before step")
        if action==NEUTRAL:
            n = 1 if frames is None else frames
            if type(n) is not int or n<=0:
                raise ValueError("frames must be a positive integer")
        elif action in (SWING, RETURN) and frames is None:
            n = 13 if action==SWING else 12
        else:
            raise ValueError("expected neutral with optional frame count, swing, or return")
        return (yield action,n)

    def run(self, rollout):
        self._policy = rollout(self)
        event.on_frameadvance(self._begin)

    def _resume(self, observation):
        # The policy runs synchronously in the callback. No further VI can run
        # until it submits a command. No worker thread or observation queue.
        try:
            request = self._policy.send(observation)
        except StopIteration:
            return self._stop("RL0_COMPLETE")
        if request is None:
            self._waiting = True
            self._issued = self.tracker = self._last_frame = None
            self._action = None
            self._sample = 0
            self._waits = 0
            self._remaining = 0
            frames.recent.clear()
            _write(_REST)
        else:
            self._action, self._remaining = request
            self._sample = 0
            self._apply(observation.delivery_vi)

    def _apply(self, vi):
        if event.vi_info()!=frames.recent[-1][:2] or vi!=frames.recent[-1][0]:
            raise RuntimeError("emulation advanced during decision")
        accel = _REST if self._action==NEUTRAL else _SWING[self._sample]
        _write(accel)
        self._issued = (vi, self._action, self._sample, accel)
        self._sample += 1
        self._remaining -= 1

    def _restore(self):
        # VICallback schedules the next half-line with the *old* cycles_late
        # after Python returns. Load only at zero lateness, before OutputField.
        vi,ticks = event.vi_info()
        late = ticks-self._last_xfb-_TWO_FIELDS
        if not 0<=late<10000 or self._waits>=240:
            raise RuntimeError(f"VI alignment failed at {vi}, late={late}")
        if late:
            self._waits += 1
            _write(_REST)
            return
        start = time.perf_counter()
        savestate.load_from_bytes(self._snapshot)
        self.load_ms = 1000*(time.perf_counter()-start)
        if event.vi_info()!=self._saved_clock:
            raise RuntimeError("savestate did not restore the saved clock")
        self.alignment_vis = self._waits
        self._waiting = False
        self._warmup = 2
        self._last_xfb = None
        self.episode += 1
        if self._factory is not None:
            # M8 reset() alone retains its frame high-water mark. A rewind
            # requires a fresh stream. There is no implicit template seed.
            self.tracker = self._factory()
        _write(_REST)

    def _begin(self):
        if self._finished:
            return
        try:
            self._boot += 1
            if self._boot<_SAVE_VI:
                inputs(self._boot,self._boot-3300)
                if self._boot==3260:
                    frames.listen(self._draw)
                return
            if self._need_draw:
                raise RuntimeError("missing RGB callback at prior VI")
            if self._snapshot is None:
                self._saved_clock = event.vi_info()
                if self._saved_clock[0]!=_SAVE_VI:
                    raise RuntimeError("unexpected guest timeline")
                self._snapshot = savestate.save_to_bytes()
                self.snapshot_bytes = len(self._snapshot)
                self._resume(None)
                if self._finished:
                    return
            if self._waiting:
                self._restore()
            if not self._waiting:
                frames.advance(time.perf_counter())
            self._need_draw = True
        except Exception:
            self._stop("RL0_FAIL "+traceback.format_exc())

    def _draw(self, w, h, rgb, fid, ticks):
        if self._finished:
            return
        try:
            previous = self._last_xfb
            self._last_xfb = ticks
            if self._boot<_SAVE_VI:
                return
            if not self._need_draw:
                raise RuntimeError("extra RGB callback")
            self._need_draw = False
            if self._waiting:
                return
            if self._warmup:
                # A buffered pre-load frame, then the swap whose scheduled
                # ticks belong to the old VI stack. Neither reaches the policy.
                self._warmup -= 1
                _write(_REST)
                return
            stamp = frames.source(w,h,rgb,ticks)
            if (stamp is None or fid<=0 or ticks<=self._saved_clock[1] or
                    event.vi_info()!=frames.recent[-1][:2]):
                raise RuntimeError(f"unmatched RGB frame {fid} at {event.vi_info()}")
            source,delivery,_ = stamp
            issued = self._issued
            if issued is None:
                if delivery!=_SAVE_VI+2:
                    raise RuntimeError("unexpected reset frame")
                polled = _polled(_REST)
            else:
                if issued[0]!=source or fid!=self._last_frame+1 or ticks<=previous:
                    raise RuntimeError("discontinuous action or frame ID")
                polled = _polled(issued[3])
            self._last_frame = fid
            obs = Observation(self.episode,fid,ticks,source,delivery,rgb)
            if self._audit is not None:
                self._audit(obs,issued,polled)
            if self._remaining:
                self._apply(delivery)
            else:
                self._resume(obs)
        except Exception:
            self._stop("RL0_FAIL "+traceback.format_exc())

    def _stop(self, message):
        self._finished = True
        _write(_REST)
        print(message,flush=True)
        os.kill(os.getpid(),2)

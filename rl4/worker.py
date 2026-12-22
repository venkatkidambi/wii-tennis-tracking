"""Embedded CPU actor. The trainer can request only training and validation cases."""
import ctypes as C
import os
import random
import resource
import socket
import sys
from time import perf_counter as now

sys.dont_write_bytecode = True
root = os.environ["ROOT"]
sys.path[:0] = [root,root+"/build/rl1"]
from rl4.common import HOME, JOB, RESULT, POLICY, TRACES, lib, library, receive, read_header
from rl3.environment import Tennis
from rl2.environment import WAIT, SWING

index = int(os.environ["RL4_ID"])
windows = C.CDLL(str(HOME/"tile.dylib"))
windows.tile.restype = None
windows.tile(index)
sock = socket.socket(fileno=int(os.environ["RL4_FD"]))
data,keys = library()
weights = POLICY()
trace = TRACES()
q = (C.c_float*2)()


async def play(env):
    sock.sendall(b"R")
    while True:
        ticket,case,sync,train,eps,uniform,seed = read_header(sock,JOB)
        if ticket<0:
            return
        if not (0<=case<32 if train else 32<=case<48):
            raise ValueError("split violation")
        if sync:
            receive(sock,weights)
        boot,key = keys[case]
        # Switch the existing RL-3 loader without changing the tracker or referee.
        game = env._game
        if game.library!=data[boot][0]:
            game.library,m = data[boot]
            game.cases = {c["key"]:c for c in m["cases"] if "state" in c}
            game.tosses = m["tosses"]
        rng = random.Random(seed)
        planned = rng.randrange(90) if train and rng.random()<uniform else -1
        t = now()
        obs = await env.reset(key)
        reset = now()-t
        first = obs.delivery_vi
        delay = -1
        n = 0
        while True:
            action = WAIT
            if delay<0:
                if n>=210 or obs.delivery_vi!=first+n:
                    raise RuntimeError("invalid decision timeline")
                trace[12*n:12*n+12] = obs.vector
                if train and eps<0:
                    action = WAIT  # reconstruct prior training prefixes on resume only
                elif planned>=0:
                    action = int(n==planned)
                elif train and rng.random()<eps:
                    action = rng.randrange(2)
                else:
                    action = lib.infer(weights,C.byref(trace,n*48),q)
                if action==SWING:
                    delay = n
                n += 1
            obs,reward,done = await env.step(action)
            if done:
                break
            if reward:
                raise RuntimeError("unexpected intermediate reward")
        trace[12*n:12*n+12] = obs.vector
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        sock.sendall(RESULT.pack(ticket,n,delay,reward,obs.delivery_vi-first,
                                 windows.is_tiled(),planned,reset,now()-t,rss))
        sock.sendall(memoryview(trace).cast("B")[:48*(n+1)])


Tennis(*data["T1"]).run(play)

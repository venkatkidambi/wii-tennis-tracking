"""Exercise action guards, a forced timeout, and a normal replay across a reset."""
import os
import sys
sys.dont_write_bytecode = True
root = os.environ["ROOT"]
sys.path[:0] = [root,root+"/build/rl1"]
from rl2.environment import Tennis, SWING, WAIT


async def reject(env,action,expected):
    try:
        await env.step(action)
    except expected:
        return
    raise AssertionError("illegal step accepted")


async def check(env):
    key = os.environ["RL2_KEYS"]
    await reject(env,WAIT,RuntimeError)
    first = await env.reset(key)
    for bad in (-1,2,True,1.0,"swing"):
        await reject(env,bad,ValueError)
    step = await env.step(SWING)
    assert not step.done and not step.reward
    assert step.observation.delivery_vi-first.delivery_vi==12
    await reject(env,SWING,ValueError)
    # The short test horizon exercises timeout without waiting for a natural miss.
    env._game.remaining_limit = 3
    again = await env.reset(key)
    assert again[1:]==first[1:]
    for i in range(3):
        step = await env.step(WAIT)
        assert step.done==(i==2) and step.reward==(-1 if i==2 else 0)
    assert env._game.judge.reason=="timeout"
    await reject(env,WAIT,RuntimeError)
    env._game.remaining_limit = 210
    obs = await env.reset(key)
    assert obs[1:]==first[1:]
    for _ in range(14):
        await env.step(WAIT)
    response = await env.step(SWING)
    while not response.done:
        response = await env.step(WAIT)
    assert response.reward==1 and response.observation.delivery_vi==first.delivery_vi+62
    print("RL2_GUARDS_PASS",key,response.reward,response.observation.delivery_vi)


Tennis().run(check)

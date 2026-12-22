import os
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["ROOT"])
from rl0.environment import Tennis, SWING, RETURN

async def play(env):
    for _ in range(2):
        first = await env.reset()
        obs = await env.step()             # one neutral VI
        obs = await env.step(frames=19)    # neutral through delivery VI 3330
        obs = await env.step(SWING)        # 13 samples
        obs = await env.step(frames=75)
        obs = await env.step(RETURN)       # 12 samples
        print(first.episode, first.frame_id, obs.frame_id, obs.source_vi, obs.delivery_vi)

Tennis().run(play)

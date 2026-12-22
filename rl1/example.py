import os
import sys

sys.dont_write_bytecode = True
root = os.environ["ROOT"]
sys.path[:0] = [root, root+"/build/rl1"]
from rl1.environment import Tennis, SWING, RETURN


async def play(env):
    for _ in range(2):
        obs = await env.reset()
        print(obs)
        for _ in range(20):
            obs = await env.step()
            if obs.source == "seed":
                print(obs)
        print(await env.step(SWING))
        await env.step(frames=75)
        print(await env.step(RETURN))


Tennis().run(play)

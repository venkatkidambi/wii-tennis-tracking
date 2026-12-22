"""Single isolated Felk guest. Use the existing RL-4 tile and RL-3 capture route."""
import ctypes as C
import os
import sys

sys.dont_write_bytecode = True
root = os.environ["ROOT"]
sys.path[:0] = [root,root+"/build/rl1"]
tile = C.CDLL(root+"/build/rl4/tile.dylib")
tile.tile.restype = None
tile.tile(int(os.environ["RL4_ID"]))

from rl5.storage import Load, Store
if os.environ["RL5_MODE"]=="capture":
    import rl2.state
    rl2.state.store = Store()
    import rl3.capture
else:
    import rl3.environment
    rl3.environment.load = Load()
    from rl5.evaluate import start
    start(tile)

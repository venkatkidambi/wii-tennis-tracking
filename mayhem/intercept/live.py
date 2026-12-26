"""Optional one-match adapter to the existing isolated BF gameplay loop."""
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
root = Path(os.environ["ROOT"])
sys.path[:0] = [str(root),str(root/"build/court")]
from mayhem.bf import live
from mayhem.intercept.aim import AimView
from mayhem.intercept.predict import controller

config = json.loads((root/"mayhem/intercept/results/selection.json").read_text())
assert live.service=="dic" and live.policy is live.Rapid
live.Scene = AimView
live.policy = lambda: controller(config,"adaptive")
live.swing = "intercept"
live.samples = tuple(f"sample{i}" for i in range(config["length"]))

"""Replay the same controlled shots, also logging the image-plane fallback."""
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(os.environ["ROOT"])))
from mayhem.intercept import guest
from mayhem.intercept.aim import AimView

guest.sweep.game._factory = AimView

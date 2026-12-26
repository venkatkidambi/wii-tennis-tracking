"""Isolate burst duration from permission to retry on the same player."""
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(os.environ["ROOT"])))
from mayhem.intercept.timing import guest


class Retry(guest.Swing):
    def step(self,scene):
        self.used.clear()
        return super().step(scene)


guest.Swing = Retry

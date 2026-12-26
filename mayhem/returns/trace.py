"""Observation-only fingerprints for the supplemental full-prefix study."""
from hashlib import sha256
from struct import Struct
from mayhem.returns.motion import Return

sample = Struct(">qbb7d")


class Traced(Return):
    def __init__(self,*args,**opts):
        super().__init__(*args,**opts)
        self.digest = sha256()
        self.prefix = None

    def step(self,scene):
        n = self.count
        command,role,index = result = super().step(scene)
        if n==4 and self.count==5:
            self.prefix = self.digest.hexdigest()
        self.digest.update(sample.pack(scene.vi,-1 if role is None else role,
                                       -1 if index is None else index,*command))
        return result

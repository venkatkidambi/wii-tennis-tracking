"""Deterministic controllers on a shared causal neutral prefix."""
import ctypes as C
from rl3.controllers import act, random_delay, DRAWS, SEED
from rl4.common import lib, VECTOR
from rl5.frozen import weights, verify


class Policies:
    def __init__(self):
        self.weights = weights()
        self.fixed,self.height = verify()
        self.x,self.q = VECTOR(),(C.c_float*2)()

    def rules(self,boot,index):
        seed = SEED+300000+1000*boot+DRAWS*index
        return [("dqn",0),("vision",self.height),("fixed",self.fixed)]+[
            ("random",random_delay(seed+j)) for j in range(DRAWS)]

    def action(self,rule,age,vector):
        if rule[0]=="dqn":
            self.x[:] = vector
            return lib.infer(self.weights,self.x,self.q)
        return act(*rule,age,vector)

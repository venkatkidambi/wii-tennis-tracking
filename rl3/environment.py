"""RL-2 with a per-side source toss and a relative prefix bound."""
from rl1.environment import Tennis as Vision, SWING
from rl2.environment import Tennis as Episode, _Game
from rl2.state import load, sample


class Game(_Game):
    def __init__(self, folder, manifest):
        super().__init__(folder)
        self.cases = {c["key"]: c for c in manifest["cases"] if "state" in c}
        self.tosses = manifest["tosses"]

    def _draw(self,*args):
        # RL-2 already checks the neutral poll on an arbitrary incoming restore.
        # Apply its same warm-up check to the second source toss.
        if self.preparing and self._warmup==1:
            self.starting = True
            super()._draw(*args)
            self.starting = False
        else:
            super()._draw(*args)

    async def select(self,key):
        if key==self.key:
            return
        c = self.cases[key]
        self.prefix.clear()
        self.active = False
        self.preparing = True
        self._saved_clock,self._snapshot = load(self.library,self.tosses[c["side"]])
        start = await Vision.reset(self)
        await self.step(frames=c["wait"])
        serve = await self.step(SWING)
        end = c["state"]["clock"][0]+1
        if not serve.delivery_vi < end < start.delivery_vi+240:
            raise RuntimeError("invalid prefix length")
        last = await self.step(frames=end-serve.delivery_vi)
        if list(sample())!=c["reset"] or list(last.vector)!=c["initial"]:
            raise RuntimeError("prefix mismatch for "+key)
        self.preparing = False
        self._saved_clock,self._snapshot = load(self.library,c["state"])
        self.key = key


class Tennis(Episode):
    def __init__(self, folder, manifest):
        self.episode = 0
        self._game = Game(folder,manifest)

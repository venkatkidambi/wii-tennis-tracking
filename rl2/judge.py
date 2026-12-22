"""Privileged point decision. No coordinates, projections or tracker state required."""
class Judge:
    def __init__(self, first, phase):
        if phase!=9 or not first.hitter or first.bounces>1:
            raise RuntimeError("not live incoming play")
        self.opponent = first.hitter
        self.contact = None
        self.since_bounce = 0
        self.reason = None

    def finish(self,reason,success=False):
        self.reason = reason
        return 1 if success else -1

    def advance(self,q,phase,swung,expired):
        if self.reason is not None:
            raise RuntimeError("episode already ended")
        if phase==10:
            return self.finish("fault" if self.contact else "miss")
        if phase!=9 or not q.hitter:
            raise RuntimeError("unexpected game phase or hitter")
        if not self.contact:
            if q.hitter!=self.opponent:
                if not swung:
                    return self.finish("uncommanded")
                self.contact = q.hitter
        elif q.hitter!=self.contact:
            return self.finish("opponent_reply",True)
        elif q.bounces:
            # A point-ending collision changes the game phase on the next VI.
            # Leave three further fields for that verdict before awarding credit.
            self.since_bounce += 1
            if self.since_bounce>=4:
                return self.finish("live_landing",True)
        if expired:
            return self.finish("timeout")
        return 0

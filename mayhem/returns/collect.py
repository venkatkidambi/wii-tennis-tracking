"""Observer only. Keep at most one pending pre-point state per worker."""
import json
from dolphin import event,savestate
from mayhem.bf import live
from rl2.state import sample,store

game = live.game
advance,observe = live.frames.advance,game.observe
journal = (live.out/"starts.jsonl").open("x",buffering=1)
pending = None
receives = late = 0


def checkpoint(now):
    global pending
    vi = event.vi_info()[0]
    if game.score is not None and game.prior==8:
        # The original receive prefix begins before the opponent's toss.
        # Our own toss is replayed from the standard +8-field checkpoint.
        if (vi-game.entered==4 and len(game.score.games)==1) or (
                game.served is not None and vi==game.served+8):
            pending = event.vi_info(),savestate.save_to_bytes()
    advance(now)


def audit(p,vi):
    global pending,entry,receives,late
    observe(p,vi)
    if p==9 and vi==game.entered:
        entry = sample()
    if p!=10 or vi!=game.entered:
        return
    r = game.score.points[-1]
    # First receptions and first long rallies, regardless of who won.
    rx = not r["served"] and receives<8
    long = r["fifth"] is not None and late<5
    if rx or long:
        assert pending is not None
        key = f"{live.who}-{len(game.history)+1}-{len(game.score.points)}"
        state = store(live.out,key,*pending)
        record = dict(key=key,entry=entry,live=r["live"],rx=rx,late=long,served=r["served"],
                      snapshot=state,won=r["won"],vis=vi-r["live"],opening=r["opening"],
                      approaches=r["approaches"],fifth=r["fifth"],native=r["native"])
        print(json.dumps(record,separators=(",",":")),file=journal)
        receives += int(rx)
        late += int(long)
    pending = None


live.frames.advance = checkpoint
game.observe = audit

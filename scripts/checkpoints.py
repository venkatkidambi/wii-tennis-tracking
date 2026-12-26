"""Install only missing release assets and audit the resumable state against the training log."""
import csv
import gzip
import io
import json
import sys

from rl5.frozen import ROOT, BEST, CONFIG, verify

release = ROOT/"checkpoints/rl4"
run = (ROOT/BEST).parent


def install(path,data):
    # Existing local runs and checkpoints must never be overwritten.
    if not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as f:
            f.write(data)
    if path.read_bytes()!=data:
        raise SystemExit(f"Different local release asset, left untouched: {path}")


def main(mode=None):
    if mode in ("--install","--live"):
        install(ROOT/CONFIG,(ROOT/"rl3/results/V1/frozen.json").read_bytes())
        install(ROOT/BEST,(release/"best.ckpt").read_bytes())
    verify()
    if mode=="--live":
        return

    from rl4.checkpoint import State
    from rl4.common import CAP
    log = gzip.decompress((ROOT/"rl4/results/episodes.csv.gz").read_bytes())
    if mode=="--install":
        install(run/"episodes.csv",log)
        install(run/"latest.ckpt",(release/"latest.ckpt").read_bytes())
    keys = []
    for i in range(1,5):
        manifest = json.loads((ROOT/f"rl3/results/T{i}/manifest.json").read_text())
        keys.extend(c["key"] for c in manifest["cases"] if "state" in c)
    assert len(keys)==32 and (run/"episodes.csv").read_bytes()==log
    for name,n in [("best.ckpt",1920),("latest.ckpt",4608)]:
        path = release/name
        assert path.read_bytes()==(run/name).read_bytes()
        state = State.load(path)
        rows = list(csv.DictReader(io.StringIO(log[:state.log_offset].decode())))
        train = [r for r in rows if r["phase"]=="train"]
        assert state.episodes==len(train)==n and state.best==13
        assert len(rows)==n+16*(1+n//384)
        assert state.model.total==sum(int(r["decisions"]) for r in train)
        assert state.model.updates==int(rows[-1]["updates"])
        assert list(state.recent)==[int(r["reward"]=="1") for r in train[-100:]]
        assert state.length>=CAP>state.length-state.history[0][1]
        for (case,count,swung,reward,digest),row in zip(state.history,train[-len(state.history):],strict=True):
            assert keys[case]==row["key"] and count==int(row["decisions"])
            assert swung==(int(row["delay"])>=0) and reward==int(row["reward"])
            assert len(bytes.fromhex(digest))==12
        print(name,n,"episodes,",state.model.updates,"updates, replay history matched")


if __name__=="__main__":
    if sys.argv[1:] not in ([],["--install"],["--live"]):
        raise SystemExit("Use --install, --live or no arguments to audit")
    main(*sys.argv[1:])

"""Pin the existing RL-3 thresholds, RL-4 online policy and native inference."""
import hashlib
import json
from pathlib import Path
import zlib

ROOT = Path(__file__).resolve().parents[1]
BEST = "build/rl4/training/best.ckpt"
CONFIG = "build/rl3/frozen.json"
HASHES = {
    BEST: "acf5a6b2cae50bb3edc6a47e3bfbf2ce161008bf29b218edb0d3b6c4f301d5d2",
    CONFIG: "0ded93a015cb36a3f99e57269e3a9b86736b36b8b59c1d754844dd26d9059b36",
    "rl4/dqn.cpp": "387413c6d5ec1d892ddc6b62a1c50e966393683eafd788d2cf02ce08e4ecd2d2",
    "build/rl4/dqn.dylib": "a6581a5ac2f8968936b4be10923895ad03361b1c64e927ead90bf628eed592a1",
    "build/rl1/rl1_vision.so": "a16b0344fb1c3551b662e67cd9e9304c8ade75f5e915cba8586e9628a0803445",
}


def verify():
    config = json.loads((ROOT/CONFIG).read_text())
    for name,expected in {**config["sources"],**HASHES}.items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=expected:
            raise RuntimeError("changed dependency: "+name)
    return config["fixed"],config["vision"]


def weights():
    from rl4.common import POLICY,COUNT
    verify()
    data = json.loads(zlib.decompress((ROOT/BEST).read_bytes()))
    if data["episodes"]!=1920 or data["steps"]!=25451:
        raise ValueError("wrong checkpoint")
    return POLICY(*data["weights"][:COUNT])

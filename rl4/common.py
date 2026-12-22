"""Shared numerical ABI. No emulator or telemetry imports."""
import ctypes as C
import json
from pathlib import Path
from struct import Struct

ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT/"build/rl4"
COUNT = 1538
CAP = 50000
POLICY = C.c_float * COUNT
STATE = C.c_float * (4*COUNT)   # online, target, Adam m and v
VECTOR = C.c_float * 12
JOB = Struct("<iiiiffQ")       # ticket, state index, sync, train, epsilon, random episode rate, seed
RESULT = Struct("<7i2dQ")     # ticket, decisions, swing delay, return, VIs, tiled, random, times, RSS
TRACES = C.c_float * (211*12)
lib = C.CDLL(str(HOME/"dqn.dylib"))
lib.infer.argtypes = [C.c_void_p,C.c_void_p,C.c_void_p]
lib.append.argtypes = [C.c_void_p,C.c_int,C.c_void_p,C.c_int,C.c_int,C.c_int]
lib.append.restype = None
lib.update.argtypes = [C.c_void_p,C.c_void_p,C.c_int,C.c_int,C.c_uint32]
lib.update.restype = C.c_float


def library():
    data = {}
    keys = []
    for boot in ("T1","T2","T3","T4","V1","V2"):
        path = ROOT/"build/rl3/library"/boot
        manifest = json.loads((path/"manifest.json").read_text())
        split = "train" if boot[0]=="T" else "validation"
        if manifest["split"]!=split or manifest["boot"]!=boot:
            raise ValueError("unexpected split")
        data[boot] = path,manifest
        keys.extend((boot,c["key"]) for c in manifest["cases"] if "state" in c)
    if len(keys)!=48 or sum(b.startswith("T") for b,_ in keys)!=32:
        raise ValueError("expected original 32 training and 16 validation cases")
    return data,keys


def receive(sock,buffer):
    view = memoryview(buffer).cast("B")
    while view:
        n = sock.recv_into(view)
        if not n:
            raise EOFError("worker connection closed")
        view = view[n:]


def read_header(sock,fmt):
    buf = bytearray(fmt.size)
    receive(sock,buf)
    return fmt.unpack(buf)

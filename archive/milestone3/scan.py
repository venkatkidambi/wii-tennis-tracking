"""Bounded camera search for RSPE01. Run only under the disposable probe profile."""
import csv
import os
import re
import struct
import sys
from dolphin import event, memory, savestate

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["ROOT"])
import capture

def look(m):
    # Rigid row-major 3x4 with upright v and a forward-looking camera.
    if not (0.65 < m[0] <= 1.001 and 0.65 < m[5] <= 1.001 and 0.65 < m[10] <= 1.001
            and 0.02 < m[9] < 0.8 and -10000 < m[11] < -1):
        return False
    for i in (0, 4, 8):
        for j in range(i, 9, 4):
            if not abs(sum(m[i+k]*m[j+k] for k in range(3)) - (i==j)) < 0.001:
                return False
    return abs(m[3]) < 5000 and abs(m[7]) < 5000

def scan(vi):
    state = savestate.save_to_bytes()
    header = struct.pack("<II?I?I", 0x2000000, 0x40000, False, 0, True, 0x4000000)
    ram = state.index(header + b"RSPE01\0\1") + len(header)
    exram = ram + 0x2040008
    with open(capture.run + f"/scan-{vi}.csv", "w") as out:
        w = csv.writer(out)
        for base, pos, size in ((0x80000000,ram,24<<20),(0x90000000,exram,64<<20)):
            data = memoryview(state)[pos:pos+size]
            for hit in re.finditer(rb"(?=\x3f[\x20-\x80].{18}\x3f[\x20-\x80].{18}\x3f[\x20-\x80])", data, re.S):
                k = hit.start()
                if k%4 or k+48>size: continue
                m = struct.unpack_from(">12f",data,k)
                if look(m):
                    w.writerow(["view",hex(base+k),*m])
            for hit in re.finditer(rb"\xbf\x80\0\0\0\0\0\0", data):
                k=hit.start()-56
                if k%4 or k<0: continue
                p=struct.unpack_from(">16f",data,k)
                if 0.1<p[0]<10 and 0.1<p[5]<10 and all(p[i]==0 for i in [1,3,4,7,8,9,12,13]):
                    w.writerow(["projection",hex(base+k),*p])
            for hit in re.finditer(struct.pack(">ff",640.,456.), data):
                k=hit.start()-8
                if k%4==0 and 0<=k<=size-24 and data[k:k+8]==bytes(8):
                    w.writerow(["viewport",hex(base+k),*struct.unpack_from(">6f",data,k)])
    print("Matrices", vi)

def tick():
    try:
        vi=event.vi_info()[0]
        if vi in (3332,3366,3410): scan(vi)
    except Exception as exc:
        capture.stop(f"SCAN_FAIL {exc!r}")

event.on_frameadvance(tick)

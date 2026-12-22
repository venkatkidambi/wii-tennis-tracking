"""Run with Felk's --script option on an unmodified retail Wii memory layout."""

import os
import sys

from dolphin import event, memory

machine = os.uname().machine
print(f"Embedded Python {sys.version.split()[0]} on {machine}, pid={os.getpid()}")
count = 0
passed = True


def check_frame():
    global count, passed
    count += 1
    if count not in (1, 60, 120):
        return

    # Console boot constants from Core/Boot/Boot_BS2Emu.cpp, independent of title.
    magic = memory.read_u32(0x80000020)
    mem1 = memory.read_u32(0x80000028)
    passed &= (magic, mem1) == (0x0D15EA5E, 24 * 1024 * 1024)
    print(f"Callback {count} boot={magic:#010x} MEM1={mem1:#010x}")
    if count == 120:
        print("FELK_SMOKE_PASS" if passed and machine == "arm64" else "FELK_SMOKE_FAIL")
        os.kill(os.getpid(), 2)


event.on_frameadvance(check_frame)

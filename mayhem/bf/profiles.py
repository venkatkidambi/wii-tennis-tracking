"""Create a new one-person Wii database only inside a newly created isolated profile."""
import binascii
from pathlib import Path
import struct

SAVE = Path("User/Wii/title/00010000/52535045/data/RPSports.dat")
DB = Path("User/Wii/shared2/menu/FaceLib/RFL_DB.dat")


def name(index):
    return ("Fern","Leaf","Moss","Test")[index]


def create(path,index):
    path.mkdir(parents=True,exist_ok=False)
    database = path/DB
    database.parent.mkdir(parents=True)
    data = bytearray(0xbe6c0)
    data[:4] = b"RNOD"
    data[0x1d00:0x1d08] = b"RNHD"+b"\xff"*4
    data[0x1d08:0x1d08+120000] = (bytes(8)+b"\x7f\xff"*2)*10000
    # Single local Mii. Green kit, neutral build, separate names and identifiers.
    avatar = bytearray(74)
    avatar[1] = 8
    avatar[2:10] = name(index).encode("utf-16be")
    avatar[22:24] = bytes((64,64))
    struct.pack_into(">II",avatar,24,0x90000002+index,0xecff82d2)
    avatar[32:54] = bytes.fromhex("1004 8800 3180 08a2 088c 0858 144a b88d 008a 008a 2504")
    data[4:78] = avatar
    struct.pack_into(">H",data,0x1f1de,binascii.crc_hqx(data[:0x1f1de],0))
    assert len(data)==779968 and binascii.crc_hqx(data[:0x1f1e0],0)==0
    with database.open("xb") as f:
        f.write(data)

"""Read-only evaluation. None of these fields reach Cycle or Scene."""
import hashlib
import struct
import re
from mayhem.bf.profiles import SAVE,DB

LABEL = "\nSkill Level: ".encode("utf-16be")


def decode(image):
    rows = []
    for match in re.finditer(LABEL,image):
        start = match.start()
        text = image[start-20:start].decode("utf-16be","replace")
        name = re.search(r"[A-Za-z0-9À-ž .'-]+$",text)
        number = image[match.end():match.end()+14].decode("utf-16be","replace").split("\0")[0]
        if name and number.isdecimal():
            rows.append((name[0].strip(),int(number)))
    return rows


def read_panel(name,opening):
    from dolphin import memory,savestate
    # The game's formatted strings occur twice per player. Read the expected
    # text heap once per transition. A layout change falls back to an in-RAM search.
    for attempt in range(2):
        if attempt:
            rows = decode(savestate.save_to_bytes())
        else:
            rows = decode(b"".join(memory.read_u64(a).to_bytes(8,"big")
                                  for a in range(0x92980000,0x92a80000,8)))
        ours = {v for s,v in rows if s==name}
        opponents = [(s,v) for s,v in rows if s!=name]
        if len(ours)==1 and (not opening or
                            (len(opponents)==4 and opponents[::2]==opponents[1::2] and
                             sum(s==name for s,_ in rows)>=4)):
            return ours.pop(),opponents[::2]
    raise RuntimeError(f"unverified player panel {name} {rows}")


def save_stamp(folder):
    data = (folder/SAVE).read_bytes()
    assert len(data)==131072 and data[:8]==b"RPSP0000"
    if data[96:104]!= (folder/DB).read_bytes()[28:36]:
        raise RuntimeError("selected Mii does not match private profile")
    return hashlib.sha256(data[0xe6:0x156]).hexdigest(),struct.unpack_from(">f",data,0xe6)[0]

"""Store each new incoming state as a lossless compressed delta from its own toss."""
import hashlib
import zlib
from rl2.state import store as save_toss, load as read_toss


def delta(data,base):
    for start in range(0,len(data),65536):
        part = data[start:start+65536]
        a = int.from_bytes(part,"little")
        b = int.from_bytes(base[start:start+len(part)],"little")
        yield (a^b).to_bytes(len(part),"little")


class Store:
    def __call__(self,folder,name,clock,data):
        if name in ("L","R"):
            self.side,self.base = name,data
            return save_toss(folder,name,clock,data)
        if name.split("-")[0][-1]!=self.side:
            raise ValueError("incorrect base")
        with (folder/(name+".dz")).open("xb") as f:
            compressor = zlib.compressobj(1)
            for block in delta(data,self.base):
                f.write(compressor.compress(block))
            f.write(compressor.flush())
        return dict(name=name,clock=clock,size=len(data),base=self.side,
                    sha256=hashlib.sha256(data).hexdigest())


class Load:
    def __call__(self,folder,meta):
        if "base" not in meta:
            clock,self.base = read_toss(folder,meta)
            self.side = meta["name"]
            return clock,self.base
        if self.side!=meta["base"]:
            raise RuntimeError("incorrect toss")
        changes = zlib.decompress((folder/(meta["name"]+".dz")).read_bytes())
        data = b"".join(delta(changes,self.base))
        if len(data)!=meta["size"] or hashlib.sha256(data).hexdigest()!=meta["sha256"]:
            raise ValueError("damaged incoming state")
        return tuple(meta["clock"]),data

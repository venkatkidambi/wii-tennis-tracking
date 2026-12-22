"""Observation digests and rendered-result counts for validation only."""
import struct


def delays(key):
    return (-1,0,4,14,25,41,55,64,73) if key.endswith("-17") else (-1,0)


# Original M7.3 result-screen rule, evaluated on unmarked RGB only.
hi = bytes(i>=200 for i in range(256))
lo = bytes(i<=80 for i in range(256))


def red_pixels(d):
    return (int.from_bytes(d[::3].translate(hi),"big") &
            int.from_bytes(d[1::3].translate(lo),"big") &
            int.from_bytes(d[2::3].translate(lo),"big")).bit_count()


def add(digest,obs):
    digest.update(struct.pack(">4Q12f",obs.frame_id,obs.xfb_ticks,obs.source_vi,obs.delivery_vi,*obs.vector))
    digest.update(obs.source.encode()+b"\0")

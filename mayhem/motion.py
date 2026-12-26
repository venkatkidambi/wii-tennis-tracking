"""Open-loop acceleration samples. Frequency is cycles per 60 VIs, phase is in turns."""
from math import floor, sin, tau

G = 9.80665
REST = (0., 0., G)


def burst(shape, amplitude, frequency, direction, phase, duration):
    """Return a bounded VI sequence. Amplitude is per enabled axis in m/s²."""
    if (shape not in ("sine","triangle","pulse") or not 0 <= amplitude <= 80
            or not 0 < frequency <= 30 or not 0 <= phase < 1
            or type(duration) is not int or not 1 <= duration <= 120
            or len(direction)!=3 or direction=="000" or set(direction)-set("+-0")):
        raise ValueError("invalid burst parameters")
    axes = tuple({"+":1,"-":-1,"0":0}[a] for a in direction)
    out = []
    for i in range(duration):
        p = (phase + i*frequency/60) % 1
        if shape=="sine":
            wave = sin(tau*p)
        elif shape=="triangle":
            wave = 1 - 4*abs((p+.25)%1-.5)
        else:
            wave = 1 if p<.5 else -1
        out.append(tuple(base+axis*amplitude*wave for base,axis in zip(REST,axes)))
    return tuple(out)


def report(accel):
    # Dolphin Dynamics.cpp ConvertAccelData, then non-interleaved report precision.
    raw = tuple(floor(512+104*x/G+.5) for x in accel)
    adc = tuple(max(0,min(1023,x)) for x in raw)
    # In the pinned source DataReport.cpp uses 0xb10 for Z. Its low two bits are zero.
    return (adc[0],adc[1]&~1,adc[2]&~3), sum(a!=b for a,b in zip(raw,adc))

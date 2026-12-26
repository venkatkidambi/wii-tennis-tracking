"""Cardinal acceleration in the default, buttons-up Wii Remote frame."""
from mayhem.motion import G, REST

NAMES = ("UP","LEFT","DOWN","RIGHT")


def directions(a,depth=0.):
    return ((0.,depth,G+a),(a,-depth,G),(0.,depth,G-a),(-a,-depth,G))


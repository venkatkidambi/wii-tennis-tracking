"""Pure timing rules. Only elapsed decisions and the current RL-1 vector enter here."""
from random import Random

FIXED = (0, 12, 24, 36, 48, 60)
HEIGHTS = (23, 27, 32, 40, 50, 58)
DRAWS = 4
SPAN = 90
SEED = 32107


def random_delay(seed):
    return Random(seed).randrange(SPAN)


def act(rule, parameter, age, q):
    if rule in ("fixed", "random"):
        return int(age == parameter)
    if rule == "vision":
        # v increases down the image. Wait through invalid or predicted samples.
        return int(q[11] and q[4] > 0 and 100*q[1] >= parameter)
    raise ValueError(rule)

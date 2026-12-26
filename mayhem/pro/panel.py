"""Handle the three glyphs after Pro players' names in the level panel."""
import os
from pathlib import Path
import sys

if "BF_PROFILE" in os.environ:
    sys.dont_write_bytecode = True
    sys.path.insert(0,str(Path(os.environ["ROOT"])))
from mayhem.bf import scores

# Seen twice per player on the Yoko and Keiko (1200) matchup panel.
# Normalize only directly before the label. Keep BF's duplicate, player
# identity, numeric level and opponent checks intact.
tag = bytes.fromhex("3303 3336 3351")+scores.LABEL
decode = scores.decode


def pro_decode(image):
    return decode(image.replace(tag,scores.LABEL))


if "BF_PROFILE" in os.environ:
    from mayhem.pro import guest
    scores.decode = pro_decode

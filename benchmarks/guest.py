"""M7 B1 guest controller schedule shared by demos and benchmarks."""
import math
from dolphin import controller

menu = [(780, 0, 0), (960, -.39, .51), (1120, -.32, .22), (1300, -.4, .42),
        (1480, 0, -.7), (1750, 0, 0), (2100, 0, -.55), (2250, 0, -.4),
        (2400, 0, -.85), (2550, 0, .45), (2730, 0, .26), (3000, 0, 0)]

def inputs(frame, t):
    if frame < 3000:
        _, x, y = next(entry for entry in menu if frame < entry[0])
        controller.set_wiimote_pointer(0, x, y)
        press = frame % 30 < 6
        controller.set_wiimote_buttons(0, {"A":press, "B":press and (frame<500 or 1470<frame<1650)})
        return
    controller.set_wiimote_pointer(0, 0, 0)
    controller.set_wiimote_buttons(0, {"A":0<=t<6, "B":False})
    d = t-30 if t<118 else (t-118)%30
    if 0 <= d < (13 if t<118 else 12):
        v = 32*math.sin(d*1.2)
        controller.set_wiimote_acceleration(0, v, v, v+8)

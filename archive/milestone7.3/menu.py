"""Unscored, rendered menu inspection only."""
import os,sys
sys.dont_write_bytecode=True
sys.path.insert(0,os.environ["ROOT"])
import capture as c
variant=os.environ["PLAN"]
if variant=="menuGuest":
    c.menu[2:3]=[(1035,-.32,.22),(1120,0,.12)]
def menu(w,h,rgb,*info):
    if c.frame in range(900,3250,75):
        c.png(f"frames/{c.frame}.png",w,h,rgb,memoryview(bytearray(h*(3*w+1))))
def tick(now):
    if c.frame<3000:
        original(now)
        if variant in ("menuAI","menuOther") and 1750<=c.frame<2050:
            c.controller.set_wiimote_pointer(0,*((.20,-.23) if variant=="menuOther" else (-.21,.38)))
            c.controller.set_wiimote_buttons(0,{"A":1840<=c.frame<1846})
    if c.frame==3250:
        c.stop("SESSION_PASS menu")
original=c.step
c.step=tick
c.event.on_framedrawn_with_info(menu)

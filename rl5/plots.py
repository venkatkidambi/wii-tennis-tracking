"""Compact SVG plots made only from numerical logs."""
from math import ceil
from itertools import groupby

INK = "#172e40"
GREY = "#566677"
COLORS = {"front":"#77dbc2","back":"#ffbd76"}
BLUE = "#315bc0"
RED = "#ae2850"


def runs(starts):
    for _,group in groupby(enumerate(starts),lambda p:p[1]-p[0]):
        block = list(group)
        yield block[0][1],block[-1][1]


class Plot:
    def __init__(self,h,title):
        self.lines = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 {h}" width="1100" height="{h}">',
                      '<rect width="100%" height="100%" fill="white"/>',
                      f'<g font-family="system-ui,sans-serif" fill="{INK}" font-size="13">']
        self.text(30,36,title,24)

    def text(self,x,y,text,size=13,color=INK):
        self.lines.append(f'<text x="{x:.1f}" y="{y}" font-size="{size}" fill="{color}">{text}</text>')

    def box(self,x,y,w,h,color,alpha=1):
        self.lines.append(f'<rect x="{x:.1f}" y="{y}" width="{w:.2f}" height="{h}" fill="{color}" opacity="{alpha}"/>')

    def point(self,x,y,color):
        self.lines.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.3" fill="{color}" stroke="white" stroke-width="0.8"/>')

    def curve(self,points,color,dash=False):
        data=" ".join(f"{x:.1f},{y:.1f}" for x,y in points)
        style=' stroke-dasharray="4 3"' if dash else ''
        self.lines.append(f'<polyline points="{data}" fill="none" stroke="{color}" stroke-width="1.8"{style}/>')

    def save(self,path):
        path.write_text("\n".join(self.lines+["</g></svg>\n"]))

    def windows(self,s,start,unit,y,h,alpha):
        for role,ages in s.windows.items():
            for a,b in runs(ages):
                self.box(start+a*unit,y,(b-a+1)*unit,h,COLORS[role],alpha)


def timing(folder,shots):
    p = Plot(167+len(shots)*24,"RL-5    /    Successful swing windows and observed decisions")
    p.box(30,60,18,13,COLORS["front"])
    p.text(56,72,"Front player")
    p.box(184,60,18,13,COLORS["back"])
    p.text(210,72,"Back player")
    for x,(name,color) in zip((357,472,600),[("DQN",INK),("Vision",BLUE),("Fixed",RED)]):
        p.point(x,67,color)
        p.text(x+10,72,name)
    p.text(728,72,"Gray bars span legal delays from reset in VIs.",13,GREY)
    limit=10*ceil(max(s.L for s in shots)/10)
    unit=786/limit
    p.text(30,100,"Case")
    p.text(922,100,"No swing",12)
    p.text(1000,100,"Random",12)
    for t in range(0,limit+1,10):
        p.text(112+(t+.5)*unit,100,str(t),11,GREY)
    for i,s in enumerate(shots):
        y=111+i*24
        if i%8==0:
            p.box(28,y-5,1030,1,"#a9b9c0")
        p.text(30,y+14,s.key,12)
        p.box(118,y,s.L*unit,20,"#ebf0f3")
        p.windows(s,118,unit,y,20,1)
        for j,(m,color) in enumerate(zip(("dqn","vision","fixed"),(INK,BLUE,RED))):
            d=s.delays[m][0]
            p.point(118+(d+.5)*unit if d>=0 else 940,y+4+j*6,color)
        p.text(1010,y+14,f"{sum(s.wins['random'])}/4",12)
    p.text(30,136+len(shots)*24,"Each colored interval contains only measured successful starts. Random shows the number of returns from four seeded draws.",12,GREY)
    p.save(folder/"timing.svg")


def decisions(folder,shots):
    p=Plot(127+len(shots)*161,"RL-5    /    Missed returns on shots with a successful alternative")
    p.text(30,65,"Q(wait)",14,BLUE)
    p.text(126,65,"Q(swing)",14,RED)
    p.text(230,65,"Black line marks the swing. Dashed curves follow the counterfactual wait path.",13)
    p.text(30,91,"Colored bands show front (green) and back (orange) return windows. Red ticks mark invalid kinematics. Horizontal units are VIs from reset.",13,GREY)
    limit=10*ceil(max((s.L for s in shots),default=10)/10)
    unit=860/limit
    scale=max([1]+[abs(v) for s in shots for q in s.q for v in (q.wait,q.swing)])
    factor=36/scale
    for i,s in enumerate(shots):
        y=120+161*i
        d=s.delays["dqn"][0]
        at=s.q[d]
        p.text(29,y+14,s.key,15)
        p.text(29,y+33,"No swing" if d<0 else f"Swing at {d}",12,GREY)
        p.text(29,y+52,f"ΔQ {at.margin:+.3f}",12)
        p.text(29,y+71,at.source,12,GREY)
        p.text(29,y+110,"Image v",12)
        p.text(129,y+8,f"{scale:.1f}",10,GREY)
        p.text(129,y+43,"0",10,GREY)
        p.text(129,y+78,f"−{scale:.1f}",10,GREY)
        p.box(171,y,s.L*unit,125,"#f1f4f5")
        p.windows(s,171,unit,y,125,.55)
        p.box(171,y+40,s.L*unit,1,"#c2cdd3")
        p.box(171,y+83,s.L*unit,1,"#b3c4c9")
        if d>=0:
            p.box(171+(d+.5)*unit,y,1.2,125,INK)
        for t in range(0,s.L,10):
            p.text(168+(t+.5)*unit,y+141,str(t),11,GREY)
        for t,q in enumerate(s.q):
            if not q.x[11]:
                p.box(171+t*unit,y+125,unit,3,RED)
        split = d if d>=0 else s.L-1
        for k,color in enumerate((BLUE,RED,INK)):
            points = [(171+(t+.5)*unit,(y+40-q.wait*factor,y+40-q.swing*factor,y+84+40*q.x[1])[k])
                      for t,q in enumerate(s.q)]
            visible=[t for t,q in enumerate(s.q) if k!=2 or q.x[2]>0]
            for a,b in runs(visible):
                if a<=split:
                    p.curve(points[a:min(split,b)+1],color)
                if b>split:
                    p.curve(points[max(a,split):b+1],color,True)
            if d>=0 and d in visible:
                p.point(*points[split],color)
    p.save(folder/"decisions.svg")

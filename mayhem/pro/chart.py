"""Render skill only at verified save times, with no interpolation between matches."""
import csv
from html import escape
from math import ceil
from pathlib import Path
import sys

from mayhem.bf.profiles import name


def chart(folder):
    with (folder/"progression.csv").open() as stream:
        data = list(csv.DictReader(stream))
    left,top,w,h = 93,126,924,385
    minutes = max(float(r["elapsed_s"]) for r in data)/60
    stride = max(1,ceil(minutes/10))
    end = stride*ceil(minutes/stride)
    high = 200*ceil(max(1001,max(int(r["skill"]) for r in data))/200)
    x = lambda m: round(left+m*w/end,2)
    y = lambda v: round(top+h-v*h/high,2)
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="610" viewBox="0 0 1080 610">',
           '<title>Wii Sports Tennis skill at each saved result</title>',
           '<rect width="1080" height="610" fill="#fbfcfd"/>',
           '<g font-family="Helvetica Neue,Arial,sans-serif">']
    def label(a,b,s,color="#28384b",size=14,weight=400,align="start"):
        svg.append(f'<text x="{a}" y="{b}" fill="{color}" font-size="{size}" font-weight="{weight}" text-anchor="{align}">{escape(str(s))}</text>')
    label(45,47,"Wii Sports Tennis",size=28,weight=700)
    label(45,77,"cycle5   /   Skill and time at last save",size=17)
    label(48,110,"Skill",size=13)
    for v in range(0,high+1,200):
        label(left-12,y(v)+5,f"{v:,}",align="end")
        stroke = "#566577" if v==1000 else "#d9e1ea"
        svg.append(f'<path d="M{left} {y(v)}h{w}" stroke="{stroke}" stroke-dasharray="5 3"/>')
    label(1027,y(1000)+4,"Pro",size=14,weight=600)
    for m in range(0,end+1,stride):
        label(x(m),top+h+25,m,align="middle")
    label(555,577,"Minutes of benchmark time, including menus and saves, excluding downtime",size=16,align="middle")
    for i,color in enumerate(("#087866","#b3411e","#594ac6")):
        who = name(i)
        series = [r for r in data if r["profile"]==who]
        path = f"M{x(0)} {y(0)}"
        for r in series:
            t = float(r["elapsed_s"])
            a,b = x(t/60),y(int(r["skill"]))
            path += f" H{a} V{b}"
        svg.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2.5" stroke-linejoin="round"/>')
        svg.append(f'<circle cx="{a}" cy="{b}" r="5" fill="{color}" stroke="white"/>')
        stamp = f"{int(t)//60}m {int(t)%60:02d}s"
        label(480+i*191,47,who,color,18,700)
        label(480+i*191,76,f'{r["skill"]}   ·   {stamp}',color,16)
    svg.append('</g></svg>')
    (folder/"progression.svg").write_text("\n".join(svg)+"\n")


if __name__=="__main__":
    chart(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent/"results")

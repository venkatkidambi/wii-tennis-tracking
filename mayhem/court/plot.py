"""Draw three top-down snapshots from the vision CSV alone."""
import csv
from math import isfinite
from pathlib import Path

OUT = Path(__file__).resolve().parents[2]/"build/court"
COLORS = dict(ball="#ffda52",front="#6de4c2",back="#8bbcff")


def draw(rows):
    yield """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1020 756" width="1020" height="756">
<title>Ball and friendly Miis on the doubles court, rally C4</title>
<desc>Three snapshots in time order. The friendly baseline is at the bottom. Trails use preceding frames only.</desc>
<style>text{font-family:system-ui,sans-serif;fill:#eaf5f5} .small{font-size:14px;fill:#afc5c9}
.coord{font:15px ui-monospace,Menlo,monospace}</style>
<rect width="1020" height="756" rx="16" fill="#0e1d26"/>
<text x="34" y="43" font-size="25" font-weight="650">Ball and player positions</text>
<text x="34" y="71" class="small">Rally C4   ·   Friendly baseline below   ·   X increases rightward   ·   Z increases toward the friendly side</text>
<path d="M340 100V705 M680 100V705" stroke="#2e444e"/>
<text x="34" y="733" class="small">Small dots show the previous 30 frames. Hollow dots indicate predictions. Missing samples are left blank.</text>"""
    for panel,index in enumerate((121,201,260)):
        r = rows[index]
        yield f'<g transform="translate({170+340*panel},358)">'
        yield f'<text text-anchor="middle" y="-240" font-size="17" font-weight="600">Frame {r["fid"]}</text>'
        yield """<rect x="-92" y="-200" width="184" height="400" fill="#17594f" stroke="#c4dedb" stroke-width="2"/>
<path d="M-69 -200V200 M69 -200V200 M-69 -108H69 M-69 108H69 M0 -108V108" stroke="#a7d0c7" fill="none"/>
<path d="M-104 0H104" stroke="#edf8f4" stroke-width="3"/>
<text class="small" x="-112" y="5" text-anchor="end">Net</text>
<text x="-104" y="273" class="small">Position</text><text x="22" y="273" class="small">X</text><text x="94" y="273" class="small">Z</text>"""
        for line,(key,color) in enumerate(COLORS.items()):
            for i in range(index-30,index+1):
                x,z = (float(rows[i][key+"_"+a]) for a in ("x","z"))
                if not isfinite(x):
                    continue
                fill = "none" if rows[i][key+"_source"]=="predicted" else color
                rad = 7 if i==index else 2
                stroke = "#102430" if i==index and fill!="none" else color
                opacity = 1-(index-i)/38
                yield (f'<circle cx="{92*x:.1f}" cy="{200*z:.1f}" r="{rad}" fill="{fill}" '
                       f'stroke="{stroke}" stroke-width="1.5" opacity="{opacity:.2f}"/>')
            y = 297+22*line
            yield f'<circle cx="-99" cy="{y-5}" r="5" fill="{color}"/><text x="-85" y="{y}">{key.title()}</text>'
            for a,pos in (("x",50),("z",121)):
                value = float(r[key+"_"+a])
                label = f"{value:+.3f}" if isfinite(value) else "—"
                yield f'<text class="coord" text-anchor="end" x="{pos}" y="{y}">{label}</text>'
        yield '</g>'
    yield '</svg>'


if __name__ == "__main__":
    with (OUT/"frames.csv").open() as src:
        rows = {int(r["index"]):r for r in csv.DictReader(src) if r["clip"]=="C4"}
    target = OUT/"court.svg"
    target.write_text("\n".join(draw(rows))+"\n")
    print(target)

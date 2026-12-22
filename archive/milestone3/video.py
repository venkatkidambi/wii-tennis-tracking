"""Offline diagnostic. Draw directly at the exported subpixel UV, with no label input."""
import csv
import math
import subprocess
import sys
import tempfile
from pathlib import Path
from project import table

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "milestone2"))
from check import decode

FPS = 20
ASS = """[Script Info]
ScriptType: v4.00+
PlayResX: 640
PlayResY: 520
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Footer,Menlo,16,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def marker(rgb, u, v):
    # Antialiased ring and central point in original 640x456 pixel coordinates.
    dark, pink = (29, 7, 36), (255, 66, 182)
    for y in range(max(0, int(v)-15), min(456, int(v)+16)):
        for x in range(max(0, int(u)-15), min(640, int(u)+16)):
            d = math.hypot(x-u, y-v)
            edge = min(abs(d-11)-1.6, d-1.6)
            if edge >= 0.5:
                continue
            i = (y*640+x)*3
            alpha = min(1, 0.5-edge)
            inner = min(1, max(0, -0.3-edge))
            for k in range(3):
                ink = dark[k] + inner*(pink[k]-dark[k])
                rgb[i+k] = round(rgb[i+k]*(1-alpha) + ink*alpha)


def timecode(i):
    sec, cs = divmod(i*100//FPS, 100)
    return f"0:{sec//60:02}:{sec%60:02}.{cs:02}"


def frames(roots):
    for j, root in enumerate(roots):
        for r in table(root / "projected.csv"):
            yield chr(65+j), root, r


def render(roots, out):
    rows = list(frames(roots))
    if not rows:
        raise ValueError("No projected frames")
    with tempfile.TemporaryDirectory() as tmp:
        with open(Path(tmp) / "labels.ass", "w") as captions:
            captions.write(ASS)
            for i, (letter, _, r) in enumerate(rows):
                start = f"Dialogue: 0,{timecode(i)},{timecode(i+1)},Footer,,0,0,0,,"
                captions.write(start + r"{\pos(16,464)\b1\c&HCE85FF&}RALLY " + letter +
                               r"{\b0\c&HFFFFFF&}    FRAME " + r["frame_id"] +
                               "    VI " + r["xyz_vi"] + "\n")
                captions.write(start + r"{\an9\pos(624,464)\c&HD8C9BA&}20 FPS    1/3 SPEED" + "\n")
                xyz = "  ".join(f"{float(r[k]):7.2f}" for k in "xyz")
                uv = "  ".join(f"{float(r[k]):6.2f}" for k in "uv") if r["released"] == "1" else "HELD"
                captions.write(start + r"{\pos(16,490)\c&HFFEAA5&}XYZ  " + xyz +
                               r"     {\c&HFFFFFF&}UV  " + uv + "\n")
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pixel_format", "rgb24",
               "-video_size", "640x456", "-framerate", str(FPS), "-i", "pipe:0", "-an",
               "-vf", "pad=640:520:0:0:color=0x101826,ass=labels.ass", "-c:v", "libx264",
               "-threads", "4", "-preset", "fast", "-crf", "13", "-pix_fmt", "yuv420p",
               "-movflags", "+faststart", str(out.resolve())]
        with subprocess.Popen(cmd, cwd=tmp, stdin=subprocess.PIPE) as process:
            for _, root, r in rows:
                pixels = bytearray(decode(root / r["png"], dict(r, width=640, height=456)))
                if r["released"] == r["in_frustum"] == "1":
                    marker(pixels, float(r["u"]), float(r["v"]))
                process.stdin.write(pixels)
            process.stdin.close()
            if process.wait():
                raise RuntimeError("Video encode failed")
    with out.with_suffix(".csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["video_frame", "seconds", "rally", "run", *rows[0][2]])
        for i, (letter, root, row) in enumerate(rows):
            writer.writerow([i, i/FPS, letter, root.name, *row.values()])
    print(out, len(rows), "frames")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        root = Path(sys.argv[1])
        render([root], root / "diagnostic.mp4")
    else:
        render([here / f"rally-{k}" for k in "abc"], here / "diagnostic.mp4")

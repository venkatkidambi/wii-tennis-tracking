"""Optional image-only initialization stress test on the older M7.3 renderer."""
import math
from pathlib import Path
import subprocess
import sys
import zlib

archive = Path("archive/milestone7.3")
sys.path[:0] = ["build/rl1",str(archive)]
import rl1_vision
from common import read, N

# Fixed 20-frame budget beginning five VIs into each toss clip. Ignore manual seeds.
results = {}
for clip in read(archive/"manifest.csv"):
    point = clip["point"]
    run = Path("build/m73")/clip["run"]
    if point.endswith("1"):
        draws = [r for r in read(run/"draws.csv") if r["png"]]
    # Same 60 Hz seek convention as M7.3. Verify frame identity with the archived CRC.
    index = 5+500*int(clip["window"])+int(clip["start"])+5
    cmd = ["ffmpeg","-nostdin","-v","error","-ss",str(index/60-.004),"-threads","2",
           "-i",str(run/"rgb.mkv"),"-frames:v","20","-pix_fmt","rgb24","-f","rawvideo","pipe:1"]
    update = rl1_vision.create()
    results[point] = None
    with subprocess.Popen(cmd,stdout=subprocess.PIPE) as stream:
        for i in range(20):
            rgb = stream.stdout.read(N)
            row = draws[index+i]
            assert len(rgb)==N and f"{zlib.crc32(rgb):08x}"==row["crc32"]
            if results[point] is None:
                fid = int(row["frame_id"])
                source,q = update(rgb,fid,int(row["xfb_ticks"]),3300+int(row["source"]))
                if source=="seed":
                    results[point]=(i+5,fid,q[0]*640,q[1]*456)
        if stream.wait():
            raise RuntimeError(f"decode failed for {point}")

# Open labels only after all predicted coordinates are fixed.
print("point,side,delay_vi,frame_id,error_px")
for boot in "EFGHIJKLMNO":
    for r in read(archive/"results"/boot/"labels.csv"):
        result = results[r["point"]]
        if not result and r["index"]=="0":
            print(f"{r['point']},{r['side']},,,")
        if result and int(r["index"])==result[0]:
            j,fid,u,v = result
            assert int(r["frame_id"])==fid
            err = math.hypot(u-float(r["ref_u"]), v-float(r["ref_v"])) if r["ref_u"] else None
            print(f"{r['point']},{r['side']},{j-5},{fid},{err}")

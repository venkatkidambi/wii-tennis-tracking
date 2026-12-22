"""One offline TAPIR query per rally. No imports from the evaluators or DIC."""
from time import perf_counter as clock
start = clock()
import csv
import hashlib
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import threading

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CACHE = ROOT / "build/m5"
OUT = HERE / "results"
sys.path.insert(0, str(CACHE / "py"))
os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "0"
import torch
from tapnet.torch.tapir_model import TAPIR, FeatureGrids

imported = clock()
SIDE, COUNT = 256, 155
# Same manual pixel center as M4. TAPIR uses distance from the upper left edge.
X, Y = 344, 370
SX, SY = SIDE/640, SIDE/456
INPUTS = {k: ROOT/f"milestone3/rally-{k}/frames" for k in "abc"}
INPUTS["d"] = ROOT/"milestone2/sequence/frames"


def decode(folder, buf):
    paths = sorted(folder.glob("*.png"))
    first = next(i for i,p in enumerate(paths) if int(p.stem.split("-")[0]) == 3259)
    paths = paths[first:]
    if len(paths) != COUNT or any(int(p.stem.split("-")[0]) != i+3259 for i,p in enumerate(paths)):
        raise ValueError("Unexpected image list")
    args = ["ffmpeg", "-v", "error", "-nostdin", "-threads", "1", "-pattern_type", "glob",
            "-i", str(folder/"*.png"), "-vf", f"trim=start_frame={first},scale={SIDE}:{SIDE}:flags=bilinear+accurate_rnd",
            "-threads", "1", "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"]
    with subprocess.Popen(args, stdout=subprocess.PIPE, env=dict(os.environ, LC_ALL="C")) as p:
        if p.stdout.readinto(buf) != len(buf) or p.stdout.read(1) or p.wait():
            raise RuntimeError("Bad RGB stream")
    return paths


def forward(model, rgb, query, reference):
    def normalize(batch):
        return batch.to(device=query.device, dtype=torch.float32).div_(127.5).sub_(1)

    if reference:
        return model(normalize(rgb), query, query_chunk_size=1)
    # Only the spatial encoder is chunked. Keep a single pair of feature grids
    # for the complete temporal pass, without full-clip RGB float intermediates.
    for i in range(0,COUNT,5):
        part = model.get_feature_grids(normalize(rgb[:,i:i+5]), False)
        if not i:
            if list(part.resolutions) != [(SIDE,SIDE)]*2:
                raise ValueError("Expected one refinement at the input resolution")
            low, high = (x.new_empty((1,COUNT,*x.shape[2:])) for x in
                         (part.lowres[0],part.hires[0]))
        low[:,i:i+5].copy_(part.lowres[0])
        high[:,i:i+5].copy_(part.hires[0])
    grids = FeatureGrids((low,low), (high,high), part.resolutions)
    # get_query_features reads only the video's shape when grids are supplied.
    features = model.get_query_features(rgb, False, query, grids)
    steps = model.estimate_trajectories((SIDE,SIDE), False, grids, features, query, 1)
    # At one refinement resolution forward() averages exactly the last iteration.
    return {k:v[-1] for k,v in steps.items()}


def infer(model, rgb, query, reference):
    result = forward(model, rgb, query, reference)
    raw = torch.cat((result["tracks"][0,0], result["occlusion"][0,0,:,None],
                     result["expected_dist"][0,0,:,None]), dim=1).cpu()
    xy, logits = raw[:,:2], raw[:,2:]
    xy.div_(torch.tensor([SX, SY])).sub_(0.5)
    score = (1 - logits.sigmoid()).prod(dim=1)
    if raw.shape != (COUNT,4) or not raw.isfinite().all():
        raise ValueError("Invalid TAPIR result")
    return torch.column_stack((raw, score))


def save(path, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


@torch.inference_mode()
def run(device, repeats, mask=False, reference=False):
    out = OUT/"reference" if reference else OUT
    if platform.machine() != "arm64" or device not in ("cpu","mps") or repeats < 1:
        raise ValueError("Use native ARM64, cpu or mps, and a positive repeat count")
    torch.set_num_threads(6)
    torch.set_num_interop_threads(1)
    torch.manual_seed(0)
    gpu = device == "mps"
    if gpu and not torch.backends.mps.is_available():
        raise RuntimeError("MPS unavailable. Run from a native Terminal with Metal access.")
    sync = torch.mps.synchronize if gpu else lambda: None
    model = TAPIR(pyramid_level=0, extra_convs=False, feature_extractor_chunk_size=5 if reference else 0)
    model.load_state_dict(torch.load(CACHE/"tapir_checkpoint_panning.pt", map_location="cpu",
                                     weights_only=True, mmap=True), strict=True)
    model.eval().to(device)
    query = torch.tensor([[[0., (Y+.5)*SY, (X+.5)*SX]]], device=device)
    sync()
    ready = clock()
    stop = threading.Event()
    peak = 0
    def sample():
        nonlocal peak
        while not stop.is_set():
            peak = max(peak, torch.mps.driver_allocated_memory())
            stop.wait(.01)
    if gpu:
        monitor = threading.Thread(target=sample, daemon=True)
        monitor.start()
    buf = bytearray(COUNT*SIDE*SIDE*3)
    rgb = torch.frombuffer(buf, dtype=torch.uint8).view(1, COUNT, SIDE, SIDE, 3)
    tracks, times = [], []
    for k, folder in INPUTS.items():
        before = clock()
        paths = decode(folder, buf)
        decode_s = clock()-before
        if mask:
            # Separate recovery control. Fixed box chosen on the unmarked toss images.
            rgb[:,15:20,128:172,124:152,:].fill_(128)
        digest = hashlib.sha256(buf).hexdigest()
        baseline = None
        for trial in range(0 if k=="a" else 1, repeats+1):
            sync()
            t = clock()
            pred = infer(model, rgb, query, reference)
            sync()
            elapsed = clock()-t
            if baseline is None:
                baseline = pred
            delta = (pred-baseline).abs()
            changed = int(((pred[:,4]>.5) != (baseline[:,4]>.5)).sum())
            times.append(dict(device=device,rally=k,trial=trial,frames=COUNT,seconds=elapsed,
                              ms_per_frame=elapsed*1000/COUNT,decode_s=decode_s if trial==1 else "",
                              max_repeat_axis_px=delta[:,:2].max().item(),changed_flags=changed,
                              rgb_sha256=digest if trial==1 else ""))
            print(device, k, trial, f"{elapsed:.4f}s", flush=True)
            if trial != 1:  # save the first warm pass, never pick a winner by accuracy
                continue
            for i,(path,(u,v,occ,dist,score)) in enumerate(zip(paths,pred.tolist(),strict=True)):
                status = "seed" if not i else "ok" if score>.5 else "rejected"
                tracks.append(dict(device=device,rally=k,frame_id=i+3259,png=path.name,index=i,
                    status=status,u=X if not i else u if score>.5 else "",
                    v=Y if not i else v if score>.5 else "",raw_u=u,raw_v=v,
                    occlusion_logit=occ,expected_dist_logit=dist,confidence=score))
    if gpu:
        stop.set()
        monitor.join()
    meta = dict(device=device,arch=platform.machine(),macos=platform.mac_ver()[0],
                python=platform.python_version(),torch=torch.__version__,threads=torch.get_num_threads(),
                imports_s=imported-start,setup_s=ready-imported,ready_s=ready-start,
                peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/2**20,
                sampled_driver_mib=peak/2**20 if gpu else "")
    print(meta)
    out.mkdir(parents=True, exist_ok=True)
    key = ("masked-" if mask else "") + device
    save(out/f"{key}.csv", tracks)
    save(out/f"{key}-times.csv", times)
    save(out/f"{key}-resources.csv", [meta])


if __name__ == "__main__":
    if not set(sys.argv[3:]) <= {"--mask","--reference"}:
        raise SystemExit("track.py cpu|mps [repeats [--mask] [--reference]]")
    run(sys.argv[1], int(sys.argv[2]) if len(sys.argv)>2 else 3,
        "--mask" in sys.argv, "--reference" in sys.argv)

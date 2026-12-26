# MM-4.0 · Deterministic Metal evaluation

[Measured results](RESULTS.md) · [Numerical evidence](results/) · [Baseline](../mm3/README.md)

This module builds a separate benchmark app and replays fixed MM-3 controllers. It does no optimization or training. Use the existing ARM64 Mac setup, Python 3.14, the original Ninja build tree with compile_commands.json, bundled Dolphin app, USA Rev 1 disc, and the T1–T4 training library. See [setup](../../README.md) and [RL-3](../../rl3/README.md). Run from the repository root with Sidecar connected as an extended display. Leave the controllers untouched.

## Offline verification

Recompute tables and check the stored runs against MM-3 without launching Dolphin. Set a different population and number of evaluated generations for time estimates. Each generation includes the full population.

```sh
rtk proxy sh scripts/verify-vision.sh
rtk proxy python3.14 -B -m mayhem.mm2.test
rtk proxy python3.14 -B -m mayhem.mm3.test
rtk proxy python3.14 -B -m mayhem.mm4.report mayhem/mm4/results --out build/mm4/recheck --population 32 --generations 50
```

## Rebuild and rerun

If any MM-3 extension is missing, build it with `rtk proxy sh mayhem/mm3/build.sh`. Run the commands in order, one stage at a time. Replace `build/mm4/repro` with a **fresh** directory for subsequent runs. The first build command copies and patches three translation units in the ignored build tree, reuses the existing objects and frameworks, then signs and verifies a separate app. The original app, upstream source and user profiles stay in place.

```sh
rtk proxy python3.14 -B mayhem/mm4/build.py
rtk proxy python3.14 -B -u -m mayhem.mm4.run stock build/mm4/repro/stock --audio
rtk proxy python3.14 -B -u -m mayhem.mm4.run compare build/mm4/repro/compare
rtk proxy python3.14 -B -u -m mayhem.mm4.run mixed build/mm4/repro/mixed2 -n 2 --stagger 4
rtk proxy python3.14 -B -u -m mayhem.mm4.run checkpoints build/mm4/repro/checkpoints1 -n 1
rtk proxy python3.14 -B -m mayhem.mm4.report build/mm4/repro
```

For the fastest completed mixed batch, use three workers with the benchmark build. For an original-build reference, use two. Both use the same observation and decision checks. A mixed run can also be launched on its own.

```sh
rtk proxy python3.14 -B -u -m mayhem.mm4.run mixed build/mm4/repro/mixed3 -n 3 --stagger 4
rtk proxy python3.14 -B -u -m mayhem.mm4.run original build/mm4/repro/original2 -n 2 --stagger 4
rtk proxy python3.14 -B -m mayhem.mm4.report build/mm4/repro
```

To repeat the guarded concurrency sweep, run `rtk proxy python3.14 -B -u -m mayhem.mm4.run sweep build/mm4/repro/scale --reference build/mm4/repro/stock`. It advances through 1, 2, 4, 6, 8, 10 and 12 workers until a warning. A safety stop writes stop.txt and can exit nonzero. Keep its data and let pressure recover. Do not continue to higher counts after a warning. Use the report command again to include completed stages.

The archived original-build reference started with `original build/mm4/original3 -n 3 --stagger 4`. After a pressure stop, only jobs 0, 1 and 2 had finished. The remainder used `original build/mm4/original2 -n 2 --stagger 4 --skip 3`. Use `--skip N` only for a verified contiguous prefix. The report compares completed jobs from interrupted batches but excludes interrupted batches from throughput.

For the paired RGB diagnostic, run `rtk proxy python3.14 -B -u -m mayhem.mm4.run probe build/mm4/repro/probe --stagger 4` and rerun the report. One original and one optimized worker replay T2 and T4 with the MM-2 controller. They each keep a CRC32 and a vision-use flag per field and hash the time and ID stream separately. This stage has no throughput score. The report requires exact controller, visual output and competitive equality across mixed replays, and flags any distinct whole-stream RGB fingerprints separately. The calibration and scale tests additionally require a matching RGB fingerprint.

## What runs

- Each child executes the RL-0 launch settings with a fresh profile, Metal, 1× nearest rendering, single-core deterministic scheduling, uncapped speed, VSync off and no audio output. `--audio` keeps the default backend muted. The display helper assigns numbered, visible Sidecar tiles with constant window dimensions at all counts. It samples visibility repeatedly and refuses a missing Sidecar display.
- `--interval 4` presents one in four swaps to the window. Every emulated field still passes through XFB readback, the RGB callback and the original MM-3 phase logic. `--raw 0` retains the original frame dump path. Mode 1 bypasses idle encoder dispatch for script-only reads. Mode 2 additionally submits the Metal blit early and waits on the original staging fence at consumption. Screenshots and movie encoding are outside this test.
- `stock` uses the original executable, a two-point prefix and a complete T1 triangle match. `compare` runs six pairs of display and readback settings in forward then reverse order on that prefix per audio backend. The scale sweep gives every worker one complete T1 triangle match. `mixed` uses eight matches with two examples per opening and per return waveform. Initial jobs are fixed, then the next idle worker claims one small descriptor by atomic rename. `--static` uses round-robin assignment. `--all` selects all 16 gated match conditions.
- `--stagger 4` starts each process four seconds after the last and releases the decompressed match snapshot after warmup. Each next match loads a verified toss. The short repeated calibration uses a single cached toss. Checkpoint workers retain the existing causal image prefix and snapshot for four successive policies per incoming shot. No frames are saved.
- Only the host launcher samples system counters, about once per second. It requires normal memory pressure and thermal state below serious before starting. Two consecutive warning samples or serious thermal samples stop the stage. Critical conditions stop immediately at sampling time, as do more than 256 MiB of swapouts or 384 MiB of additional swap. The sweep also checks for transient warnings, 64 MiB of swapouts or 128 MiB of swap growth before increasing concurrency. Sampling cannot rule out shorter spikes.

## Evidence

[guest.py](guest.py) wraps the original MM-3 callback and replaces the per-frame file sink with incremental digests. Relative frame IDs, XFB timestamps and CRC32 of every RGB payload feed one SHA-256 digest. Separate digests cover the original full-precision visual outputs and controller triggers, acceleration and button decisions. The MM-3 digest preserves the original rounded numerical hand, animation and trigger fields except absolute IDs, trial and timings. Competitive outcomes include every score change, poll count, game and winner. Only evaluation reads game-state data.

[report.py](report.py) checks completeness and hashes before calculating rates. The archived numerical files include worker events, host samples, plans, guard stops and wall times. Dolphin logs and user profiles remain local. Ticks every 240 VIs bound interpolation for the common active interval. Native counter deltas run from inside the first callback to inside the last, giving one fewer swap and readback than callbacks per trial. The checkpoint report counts only scored VIs and includes prefix reconstruction in reset time. See [results](RESULTS.md) for timing boundaries and limitations.

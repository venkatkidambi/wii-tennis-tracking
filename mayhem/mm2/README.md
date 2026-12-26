# MM-2 · Live doubles

From the repository root on the configured Apple Silicon Mac, build once and launch the native Metal window at normal speed.

```sh
rtk proxy sh mayhem/mm2/build.sh
rtk proxy python3.14 -B -u -m mayhem.mm2.run --terminal
```

The existing USA Rev 1 disc, Felk build and Python 3.14 toolchain are required. The build uses the original RL-1 frozen ball extension and compiles a separate ARM64 adapter against the original MM-1 source. The launcher uses the isolated RL-0 profile setup. No policy weights or learning code run. Menu navigation takes about 55 seconds. Leave the virtual remote alone. Close Dolphin to stop. Omit `--terminal` to print only in the launching terminal.

For a bounded match with the optional independent ball projection audit, run

```sh
rtk proxy python3.14 -B -u -m mayhem.mm2.run --points 10 --audit --terminal
```

The terminal reports actual triggers, tracking sources, returns, misses including faults, canceled bursts, outgoing triggers, processing latency and emulated VIs per second. A VI is one emulated video interval. The normal window is unmodified. No image, video or audio is saved.

## Controls

| Flag | Default | Meaning |
|---|---:|---|
| `--shape` | sine | MM-0 sine, triangle or pulse |
| `--duration` | 24 | 12 or 24 input samples |
| `--front`, `--back` | 4.5, 3.4 | Maximum distance in apparent head heights |
| `--speed` | 70 | Minimum closing speed in image px/s |
| `--growth` | 0.05 | Minimum diameter increase in pixels between two three-frame means |
| `--cooldown` | 28 | Minimum start-to-start spacing in VIs, at least the burst duration |

The [controller](control.py) uses MM-0's exact 20 Hz, 32 m/s² per-axis, positive XYZ, phase-zero commands. It requires seven consecutive measured ball samples, positive downward image velocity, sufficient diameter growth and an approaching paired Mii inside the configured radius. If both qualify, the smaller fraction of its radius wins. Both players share a single Wii Remote. The selected role explains the trigger, while the game selects the actual hitter.

Cooldown spans both roles. If the selected player disappears or restarts, or the ball is missing, predicted or reinitialized, the active burst stops and neutral input resumes. A reliable single region can sustain an existing command. A fresh start requires paired regions. A continuing approach can retrigger after cooldown. No hitter, bounce, reward, oracle delay or reference coordinates enter this decision.

The live script handles menu navigation, point advancement, service and match reset separately. The game phase distinguishes these from live play. The script waits for the opponent to serve before attempting its own toss. It uses the original 13-sample serve 27 VIs after tossing. A match reset restores one opening state held in RAM, so later matches can repeat earlier play. Hitter and bounce reads are confined to the referee. The optional projection audit runs after decisions and cannot arm or suppress a swing.

## Vision

[Scene](scene.py) receives a borrowed packed RGB24 buffer, frame ID, XFB ticks and source VI. It runs both trackers synchronously on the same 640×456 image. The existing handoff validates an exact one-VI delay to input submission. Duplicate or skipped frames fail closed. No queue or desktop capture is involved.

The [initializer](auto.cpp) clusters green jersey pixels and tests the extent, color and geometry of head pixels above them. It requires exactly two plausible candidates at distinct depths for three consistent images. The smaller apparent head is assigned front. A prolonged loss of either role allows a new pair after 30 frames of MM-1 recovery attempts. The frozen ball finder initializes separately.

Positions use pixels with x right and y down. For each pose, `scale` is relative to its own seed and `height` is the corresponding head-height estimate in pixels. The relative vector is player midpoint minus ball center. Its norm is `distance`, divided by head height for `proximity`. The ratio of head height to ball diameter is `height_ratio`. Positive `closing` is the reduction in pixel distance over the last three intervals divided by elapsed XFB seconds. Missing data use NaN. The history resets on partial poses, reinitialization, verified predictions and abstention. Camera motion affects all image-space rates.

## Reproduce the checks

```sh
rtk proxy python3.14 -B -m mayhem.mm2.test
rtk proxy python3.14 -B -m mayhem.mm2.replay
rtk proxy python3.14 -B -u -m mayhem.mm2.run --bench build/mm2/repeat
rtk proxy python3.14 -B -m mayhem.mm2.report build/mm2/repeat
```

Replay requires the local M7 PNGs and reference CSV. It writes frame-indexed numbers to `build/mm2/frames.csv` before loading MM-1 manual annotations and M7 projected labels for scoring. `build/mm2/accuracy.csv` summarizes the run.

The benchmark requires the existing RL-3 T1–T4 and V1–V2 libraries and native worker tiler. Choose a new output directory. The uncapped guests are visible and retain the tiler's original worker titles. Only compact numerical logs are retained. The existing reset path replays a bounded RGB prefix in RAM and verifies the original observations. Each case has four matched restores. The original baseline delays and outcomes are compared offline against the RL-3 table. No held-out checkpoints are read. Use `--split development` or `--split validation` for individual groups. To reproduce the initial development control without the growth guard, add `--split development --growth -100`. Timing, process IDs and absolute swap IDs may vary.

[Measurements and limitations](RESULTS.md) · [Numerical evidence](results/)


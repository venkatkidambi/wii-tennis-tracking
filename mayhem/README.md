# MM-0 · Virtual Wii Remote motion

These are open-loop experiments for Wii Sports USA Rev 1 on the existing native Metal build. Nothing in the controller reads the ball, a player, a tracker estimate, a reward or a learned policy. [Results](RESULTS.md) · [Command summaries](results/summary.csv) · [Numerical evidence](results/)

## Reproduce

Use the configured Mac, a graphical session, the existing Dolphin build and disc, Python 3.14, and the original `build/rl3/library/T1` through `T4` states. The standard [setup](../README.md) provides the existing RL-1 native stream and RL-4 worker libraries. No extra installs are needed.

From the project root, check the motion generator and reanalyze the shipped logs without Dolphin.

```sh
rtk proxy python3 -B -m mayhem.test
rtk proxy python3 -B -m mayhem.report --out build/mayhem/tables
rtk proxy cmp mayhem/results/summary.csv build/mayhem/tables/summary.csv
```

To rerun the experiment use an unused output directory. Each stage refuses to overwrite its evidence. The original worker titles say “RL-4 Worker”. Keep those windows visible on the main screen.

```sh
rtk proxy python3 -B -u -m mayhem.run all --out build/mayhem/repeat01
rtk proxy python3 -B -m mayhem.report build/mayhem/repeat01 --out build/mayhem/repeat01/tables
rtk proxy cmp mayhem/results/summary.csv build/mayhem/repeat01/tables/summary.csv
```

For an individual stage replace `all` with `strength`, `shape`, `spacing`, `comparison`, `rates` or `duration`. Default concurrency is four. `--workers 1` to `--workers 4` selects the number. The offline audit requires all six stages. The script also accepts one custom command for the four calibration states.

```sh
rtk proxy python3 -B -u -m mayhem.run custom --burst pulse,0,32,10,+++,0,12 --out build/mayhem/custom01
rtk proxy gzip -dc build/mayhem/custom01/custom.jsonl.gz
```

## Input and timing

The [burst generator](motion.py) returns acceleration tuples. The CLI fields are shape, start delay in emulated video intervals (VIs), amplitude, nominal frequency, signed XYZ axes, phase in turns and duration in VIs. Each enabled axis has the indicated amplitude. A diagonal therefore has more total acceleration than one axis. For example `+-0` drives X and inverted Y while retaining gravity on Z.

For sample k, p = (phase + k × frequency / 60) mod 1. The controller adds amplitude × direction × wave(p) to (0, 0, 9.80665) m/s².

| Shape | Scalar |
|---|---|
| `sine` | sin(2πp) |
| `triangle` | 1 − 4 abs(((p + 0.25) mod 1) − 0.5) |
| `pulse` | +1 for the first half-cycle, −1 for the second |

Bounds are 0–80 m/s² per enabled axis, frequency above 0 through 30 cycles per 60 VIs, phase in [0, 1), duration 1–120 VIs and delay 0–209 VIs. Nominal Hz uses 60 VIs/s. NTSC runs slightly slower. At 30 Hz a zero-phase sine or triangle samples its zero crossings. Motion ends in neutral. The unchanged referee can end a trial before a burst starts or finishes.

[The plan](plan.py) selects training-state keys only. [The worker](run.py) reuses the RL-4 pool lifecycle, visibility checks, sockets and RL-0 shell launch configuration. It substitutes a numerical motion job for the original policy message. [The input adapter](game.py) retains the original savestate, controller poll and VI checks. Fixed controls call the actual RL-2 SWING action. Pairs use two copies of its 12 samples with neutral between. Tracking still runs during the existing deterministic reset and step sequence. Its outputs never choose a command.

## Measurement checks

- `rtk proxy python3 -B -u -m mayhem.run probe` compares neutral motion with five shifted fixed commands in one visible guest. It writes numerical field changes in the printed isolated run directory. Candidate slot occupancy alone also detects walking. [The evaluator](guest.py) checks eight player slots, validates each object's type and back-pointer and reads the motion code instead.
- `rtk proxy python3 -B -u -m mayhem.run adc` locates signed acceleration copies in a transient in-memory snapshot with three unequal plateaus, then tests a changing 42-sample waveform and lags 0–5. No memory dump is saved.
- `*.jsonl.gz` stores one row per trial, with the VI origin, command, actual length, report checks, motion-code changes, hitter and up to three contact/flight samples. Timing is relative to the first decision VI. The digest covers per-VI acceleration codes, player fields, phase and ball state. Compare rows by key and command since worker completion order varies.
- `trials.csv` expands individual results and animation intervals. An interval with a missing end is still active at the terminal VI. `summary.csv` groups identical commands per stage, counting deliberate repeats once. Pooled rows summarize the matched comparison. Onsets are relative to reset. Subtract the command delay for input-to-onset lag.

Only numerical evidence is retained. There are no images, movies, copied game states, learning updates or policy inference in this module.

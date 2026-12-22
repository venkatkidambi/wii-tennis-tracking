# RL-3 · Timing baselines

[Measured results](RESULTS.md) · [Per-shot table](results/trajectories.csv) · [Reproducible summary](results/summary.txt)

## Offline replay

From the repository root on the configured Mac, run

```sh
rtk proxy python3 -B rl3/report.py
rtk proxy python3 -B rl3/report.py --csv build/rl3/replay.csv
rtk proxy cmp build/rl3/replay.csv rl3/results/trajectories.csv
```

The first command needs only the repository and standard Python. It verifies boot membership, distinct state hashes and shot identities, the selected training parameters, controller decisions on every recorded neutral history, actual trial reward lookups, exhaustive negative oracles and repeat digests. It checks the source hashes against the pre-evaluation seal. This rechecks recorded trials. Live reproduction requires the local snapshots and the original native build.

## Live evaluation

The new library is alongside RL-2 in `build/rl3/library`. Each directory contains two compressed tosses, the incoming states and a manifest. Boot IDs start with T, V or H for training, validation or final held-out. Both service sides and every branch from a toss stay in that same group. The original RL-2 data are outside these splits.

```sh
rtk proxy sh rl1/build.sh
rtk proxy sh rl3/run.sh evaluate train 1 2 3 4
rtk proxy sh rl3/run.sh evaluate validation 1 2
rtk proxy sh rl3/run.sh evaluate held 1 2
```

This uses the existing USA Rev 1 disc path, ARM64 Dolphin, isolated RL-0 batch profiles, Metal, nearest filtering and RL-1 extension. Run in a macOS graphics session. Every boot prints a new `build/rl0/run.XXXXXXXX` path. Pass the eight evaluation paths to `rl3/report.py` in the order above, with optional `--csv path`. Validation and held-out use the already sealed `build/rl3/frozen.json`. Each run checks state size and SHA-256 before loading and reconstructs the last hidden RL-1 vector before exposing the first observation.

## Building a different library

Fresh boots vary. To repeat the acquisition procedure, use an unused root, leave the original states in place and record each new run directory. The four training evaluations must finish before sealing. Supply their actual directories in place of T1_RUN through T4_RUN.

```sh
export RL3_HOME="$PWD/build/rl3/fresh"
rtk proxy sh rl3/run.sh capture train 1 2 3 4
rtk proxy sh rl3/run.sh evaluate train 1 2 3 4
rtk proxy python3 -B rl3/report.py --freeze T1_RUN T2_RUN T3_RUN T4_RUN
rtk proxy sh rl3/run.sh capture validation 1 2
rtk proxy sh rl3/run.sh evaluate validation 1 2
rtk proxy sh rl3/run.sh capture held 1 2
rtk proxy sh rl3/run.sh evaluate held 1 2
unset RL3_HOME
```

If a toss is unavailable or there are fewer than four distinct incoming shots on a side, retain every captured case and use another whole boot in the same split to meet its target. Include any extra training evaluations in the freeze. The capture command refuses to overwrite a boot. A new freeze refuses to overwrite an existing one. Only load trusted local states in the same emulator build.

## Experiment design

* [Capture](capture.py) uses the existing guest route, a first service toss at VI 3308 and a second 1,280 VIs later after a scripted opening serve. A right toss must have X = +30 and a left toss X = −20 at Z = 123. Each side explores an ordered list of serve delays until four different opponent returns reach live play. The first two XYZ samples across the opponent's inbound direction change identify a shot. A separate check rejects duplicate shot identities across the final library.
* Four rotating Z gates (−44, +40, −12, +12) vary how much reaction time is available. Every qualifying state is saved at the following field boundary. A point already over by the first decision cannot be an incoming episode. Capture uses no swing oracle or controller results. Checkpoint metadata and XYZ stay private.
* [The adapter](environment.py) handles either source toss and a relative prefix bound of 240 VIs. It inherits RL-2's incoming reset, neutral poll, clock checks, one-swing limit, early termination, 210-VI cap and unchanged sparse referee. A fresh RL-1 tracker processes the causal prefix on every restore. One key's prefix is cached at a time.
* [Controllers](controllers.py) receive only the causal RL-1 vector and elapsed wait count. Fixed timing swings after a constant number of waits. Vision swings on the first valid measured sample with positive vertical image velocity and normalized image height v at or above the threshold. An invalid or predicted sample causes a wait. The vision rule does not use elapsed time. Random timing uses four separately seeded uniform integer draws in 0–89 per shot, regardless of trajectory duration. A planned start after termination counts as no swing. Seeds depend only on split and ordinal, never on shot geometry or outcomes.
* Training compares fixed waits of 0, 12, 24, 36, 48 and 60 VIs and vision thresholds of 23, 27, 32, 40, 50 and 58 percent. Each family selects the largest count of training successes, breaking ties by smaller parameter. The [freeze](report.py) hashes the training state identities and controller, capture, evaluation and environment sources. No validation or held-out outcomes enter selection.
* [Evaluation](evaluate.py) exploits the one-swing contract. Before firing, every policy follows the identical neutral path. Rules run one observation at a time and stop deciding at their first trigger. Each distinct action schedule then runs from a fresh reset, with the action recomputed online and checked on every decision. Identical schedules share one physical episode. A no-trigger rule shares the neutral episode. These rules never receive terminal time, future vectors, episode key, game memory, referee output, oracle data or another policy's decisions.
* Only after all controller results for a shot are recorded does the timing oracle use measured outcomes. A single successful start proves the maximum reward is +1. If necessary, it tries additional starts at six-VI intervals, then every remaining integer before the no-swing terminal. A negative requires all legal delays to fail. One schedule per shot is replayed after intervening actions. The oracle witness is one proven return, with no claim that it is the earliest or unique timing.

## Files and units

The archived boot folders contain `manifest.json`, compressed `vectors.csv` for the pre-action histories, `episodes.csv` for physical trials and `scores.csv` for individual controller decisions. Validation and held-out runs also carry the parameter seal. No raw images, guest profiles, disc or savestates are checked in. The vector logs contain only past and current frames at each decision. The digest includes the reset and every subsequent RL-1 vector, tracker source, frame ID, source and delivery VI and XFB tick, including intermediate swing fields.

In the per-shot table, delays are waits from reset in VIs. A delay of −1 means no swing before termination. Blank witness means an exhaustive failure. Random draws, delays and terminal reasons are listed in seed order. Success counts for random run from 0 to 4, the others from 0 to 1. Overall success weights shots equally. Conditional success restricts the denominator to returnable shots, which also equals success divided by the binary oracle rate. The absolute gap is reported in percentage points.

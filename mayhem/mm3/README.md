# MM-3 · Racket hands and competitive results

[Measured results](RESULTS.md) · [Numerical evidence](results/) · [MM-2 controller](../mm2/README.md) · [MM-0 input experiments](../RESULTS.md)

## Reproduce

Use the configured ARM64 Mac, existing Felk Metal build, Python 3.14 headers, USA Rev 1 disc, RL-4 tiling library and the original T1–T4 library under `build/rl3/library/`. See [setup](../../README.md) and [checkpoint preparation](../../rl3/README.md). The offline checks need the local Milestone 7 clips. Run from the project root.

```sh
rtk proxy sh scripts/verify-vision.sh
rtk proxy sh mayhem/mm3/build.sh
rtk proxy python3.14 -B -m mayhem.mm2.test
rtk proxy python3.14 -B -m mayhem.mm3.test
rtk proxy python3.14 -B -m mayhem.mm3.replay
```

Run the following commands sequentially from a graphical session. Each stage starts four isolated, tiled, uncapped Dolphin workers with no recording. The MM-3 build adapts the existing Cocoa timer to use the second display if connected. It falls back to the main screen when disconnected. Pass `--primary` for original RL-4 main-screen tiling. Use a fresh output directory per stage. Leave the remote untouched.

```sh
rtk proxy python3.14 -B -u -m mayhem.mm3.run checkpoints build/mm3/repro/checkpoints
rtk proxy python3.14 -B -u -m mayhem.mm3.run duration build/mm3/repro/duration
rtk proxy python3.14 -B -u -m mayhem.mm3.run matches build/mm3/repro/matches
rtk proxy python3.14 -B -u -m mayhem.mm3.run matches build/mm3/repro/periodic --schedule periodic
rtk proxy python3.14 -B -m mayhem.mm3.verify build/mm3/repro/checkpoints build/mm3/repro/duration
rtk proxy python3.14 -B -m mayhem.mm3.report build/mm3/repro/checkpoints build/mm3/repro/duration build/mm3/repro/matches build/mm3/repro/periodic
```

To repeat every condition in-process add `--rounds 2` to its launcher. Analysis asserts equality before excluding repeats. For a separately named checkpoint folder pass `--original PATH` when analyzing duration controls. The optional score discovery can be checked directly on the saved probe. To repeat it, run `rtk proxy python3.14 -B -u -m mayhem.mm3.run probe build/mm3/repro/probe` and substitute the new folder below.

```sh
rtk proxy python3.14 -B -m mayhem.mm3.outcomes mayhem/mm3/results/probe mayhem/mm3/results/matches mayhem/mm3/results/periodic
```

## Perception

[View](vision.py) extends the existing RGB-only Scene. It takes a borrowed 640×456 RGB24 image, frame ID, XFB clock and source VI. The return value stays identical to MM-2. Read `view.hands` for front and back measurements. Create a new View on reset. No controller consumes the hand measurements.

[Native registration](hands.cpp) uses two independent hand states and a reused 160×160 scratch region. The torso anchor is the shirt center, reconstructed from the paired offset on a head-only frame. The radius is 1.55 apparent head heights, capped at 79 px. Green components propose candidates. For a merged shirt and glove, a smaller green lobe by a dark handle can also propose a center.

Each candidate uses an immutable elliptical glove template, resampling at 0.022 head heights per sample, a 7×7 translation search and up to six iterations of the frozen three-parameter ZNCC Gauss–Newton solver. The residual scale is bounded to 0.67–1.36. Acceptance needs correlation, low residual, dark grip evidence, nearby blue pixels or stronger handle support, and a clear lead over alternatives. Previous motion is a weak preference. After rejection the search starts again in the entire torso region with a higher confidence threshold. No hand coordinate comes from prediction alone. The near-round grip remained localizable across racket angles without rotation adaptation.

Let H be each player's estimated head height and z = (grip − torso) / H, with x right and y down. Speed is the norm of z(t) − z(t−2) divided by the actual XFB time difference in seconds. Excursion is the largest distance from current z to any of the previous eight positions. Both require three consecutive observations. A gap or new player anchor clears the window. An apparent swing requires speed ≥8 H/s and excursion ≥0.40 H with 24 VIs between events for that player. A near-ball event additionally requires a measured ball center within 1.9 H of the hand somewhere in that same trailing window. These are image-plane activity measures. The racket tip, physical force and depth are unobserved.

## Design and scoring

- The checkpoint stage uses all eight incoming shots from each T boot. Immediate commands start at the first decision. The fixed return uses the original 12 samples. MM-0 sine, triangle and pulse use 32 m/s² per enabled axis, nominal 20 Hz, +++ direction, phase zero and 24 samples. The duration stage adds two consecutive fixed returns and the 12-sample bursts. Trials stop at the existing RL-2 verdict. A short trial can truncate the command.
- Gated arms use [the original Control](../mm2/control.py) with its default timing, aborts and shared 28-VI cooldown. `mm2` is the original sine controller. `near_fixed`, `near_triangle` and `near_pulse` substitute the return waveform. The chosen teammate describes the trigger. The game selects the hitter.
- Each match starts at a verified R toss snapshot from T1–T4, with arm order rotated across workers. All use the same scripted navigation and 13-sample serve. Phase gates separate service, live play and result screens. Periodic controls repeat a complete command every 45 VIs starting on the first live field available after service. The gated arms use RGB alone to choose returns. A safety limit fails the run at 90,000 VIs. A failed run is never scored as a loss.
- [Match scoring](matches.py) observes the transition from phase 9 to 10. The low bytes at `0x92140fdf` and `0x92140fe3` hold point counts, including advantage. Losing advantage decrements the leader to restore 3–3. The completed-game byte at `0x92140ff3` advances once on a game win. Phase 7 separates games and phase 12 ends a first-to-two match. The [offline check](outcomes.py) reconstructs tennis scoring from scratch, requires the recorded point-winner byte at `0x9214100b` to agree (0 for the friendly team), and checks both games and the match. Last hitter and bounce count form a separate, fallible cross-check. Score, animation and ball memory never enter the policy or tracker.
- The [logger](common.py) samples the two MM-0 animation tables at delivery. [Analysis](report.py) aligns an image at delivery VI minus three, the existing rendering calibration. Within each point and role it pairs each visual event at most once to a paired 11/12 onset in a −6 to +24 VI window, and near-ball events to 8/9 contact onsets within ±12 VIs. These windows accommodate animation timing and visual motion lag. An already-active first sample counts as a left-censored interval. The `full` columns require an observed transition and a complete comparison window. For points of at least 120 VIs the negative control rotates visual event times by 60 VIs within the same point and player.

## Output

Local `motions*.csv.gz` contain numerical observations for scored VIs only. Each row identifies the worker-local trial, zero-based point, source VI, frame ID, trigger, compute times and both roles. NaN denotes missing evidence. Match rates use phase 9 only, including any serve follow-through. The first velocity or event can inherit causal history from preparation. `trials*.jsonl` contain verdicts, match counters and input counts. No pixels are written.

Tables include per-role and pooled motion, point and trial breakdowns, wall time and latency. In pooled rows a second of court play contributes two player-seconds. Rate denominators include abstention time. Speed and excursion use only valid samples. `paired.csv` compares the same role and VI over the first 40 available checkpoint images. `contrasts.csv` gives equal weight to each checkpoint with any paired sample. Its gained/lost counts include all checkpoints. SHA-256 in `details.csv` covers the logged numerical streams at CSV precision excluding absolute frame ID, trial number and timing. The verifier checks archived MM-0 animation changes and MM-2 trigger VIs and roles offline.

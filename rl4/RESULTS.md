# RL-4 · CPU DQN results

**The selected policy returned 13 of 16 validation shots (81.25%) at training episode 1,920.** A fresh one-worker boot reloaded `best.ckpt` and reproduced the decision count, swing delay, reward and duration on every validation case. The final policy returned 12/16 (75%). Selection used the earliest maximum across 13 evaluations on the same 16 cases from two validation boots. This score measures validation performance. Held-out generalization remains unknown.

[Run and resume](README.md) · [Validation and training metrics](results/curve.csv) · [Worker benchmark](results/benchmark.csv) · [Episode log, gzip](results/episodes.csv.gz)

![Rolling training returns, greedy validation and Huber loss](results/learning.svg)

## Learning

The run used seed 42073. Each of the 32 training cases was played 144 times with independent episode seeds. All terminal outcomes counted. The 4,608 training trials yielded **2,457 returns (53.32%)** under exploration, including 1,649 episodes assigned a uniform swing delay. The first 384 trials yielded 130 returns and the last 384 yielded 267. The last 100 yielded 73. The rolling rate fluctuates with short runs on each trajectory.

| Training episodes | Block success | Greedy validation | Huber EMA |
|---:|---:|---:|---:|
| 0 | — | 0/16 | — |
| 384 | 33.85% | 10/16 | 0.01423 |
| 768 | 39.32% | 11/16 | 0.01323 |
| 1,152 | 40.89% | 11/16 | 0.01185 |
| 1,536 | 42.71% | 12/16 | 0.01103 |
| **1,920** | **44.27%** | **13/16** | **0.01075** |
| 2,304 | 52.34% | 12/16 | 0.00915 |
| 2,688 | 52.34% | 13/16 | 0.00738 |
| 3,072 | 59.38% | 13/16 | 0.00544 |
| 3,456 | 66.15% | 10/16 | 0.00604 |
| 3,840 | 67.97% | 12/16 | 0.00394 |
| 4,224 | 71.09% | 13/16 | 0.00233 |
| 4,608 | 69.53% | 12/16 | 0.00287 |

All four 13/16 checkpoints missed the same three shots. At the selected checkpoint the misses were `V1R-20` at delay 29, `V2R-20` at 3 and `V2L-19` at 0. The final policy also missed `V1L-15`. It waited to termination on that case and `V2R-20`. No oracle analysis was performed, so the returnability of these misses is unresolved. The selected policy scored 7/8 on V1 and 6/8 on V2, with 6/8 right and 7/8 left. Lower loss did not consistently predict better greedy performance. Each validation outcome changes the score by 6.25 percentage points.

## Worker selection

The ARM64 executable, RL-1 extension and two new libraries were checked with `file`. The DQN links only libc++ and libSystem. Dolphin uses Metal for graphics. The initial pilot exposed that the RL-0 batch launcher hides its main window. RL-4 overrides the render destination in memory. A new one-worker smoke test ran seeds 7109, 23, 7109. Both seed-7109 runs swung at delay 76, lasted 140 VIs and returned −1, with the same SHA-256 over the complete observation trace. Seed 23 swung at delay 37 and lasted 84 VIs.

| Active workers | Episodes | Wall s | Episodes/s | Episode VI/s | Sum of active peak RSS, MiB |
|---:|---:|---:|---:|---:|---:|
| 1 | 12 | 7.62 | 1.576 | 144.4 | 936 |
| 2 | 24 | 9.06 | 2.650 | 242.9 | 1,874 |
| 3 | 36 | 10.53 | 3.420 | 313.5 | 2,810 |
| **4** | **48** | **11.65** | **4.119** | **377.6** | **3,757** |

Four workers delivered **2.61×** single-worker throughput. All four were booted and primed before timing. Inactive guests waited on a socket. Each active worker ran the same rotated schedule of 12 trials and 1,100 episode VIs on one warm training case. The probe used fixed initial actor weights, 75% uniform-delay episodes, ε = 0.03 and a disposable central learner with one update per four transitions. Training used twice this update rate, periodic weight transfer and the full case mix. Only the winning worker count was carried forward. This short capacity test excludes guest startup and cold trajectory changes.

Each game occupied a 1,280 × 622 tile on the 2,560 × 1,440 display, with a worker number and stock Terminal progress below. Window metadata and in-process visibility checks were used without recording pixels.

## Throughput and storage

- **1,483.9 seconds** from worker launch through final validation, including boot, cold prefixes, resets and 208 validation trials. This gave 3.105 training episodes/s or 3.245 scored episodes/s including validation. The 408,434 post-reset VIs correspond to 275.2 VI/s. Warm-up VIs are excluded from that count. Median training reset took 267.9 ms and median worker episode time including reset was 948.5 ms. The subsequent resume test and fresh-boot verification are separate.
- Training inserted 149,324 decision transitions and performed 74,163 Adam updates, 148 target copies and 1,150 actor weight transfers including validation. The central RAM ring occupied 5.15 MiB. The learner peaked at 34.8 MiB RSS with the final reconstruction check. Worker peaks were 1,217.3, 1,324.6, 1,261.5 and 1,316.2 MiB. The sum of process peaks was 5.03 GiB. This is an upper bound on simultaneous summed RSS and can count shared pages more than once. GPU allocations were not measured separately.
- The two checkpoint files use 166,563 bytes combined. The full local training directory including CSV and progress log uses 702,588 logical bytes. Measured allocated disk usage was 860 KiB for `build/rl4` including binaries, 252 KiB for the portable results and 6,380 KiB across all 11 isolated RL-0 profiles. Total generated storage was about **7.32 MiB**. Each profile's existing sparse SD placeholder has a 128 MiB logical length. No game, build tree, savestate, image stream, video or replay array was copied to the results.
- We chose 12 complete balanced rounds to stay under 5,000 even counting the auxiliary trials. The total was **4,992** including 4,608 training, 208 periodic validation, 1 initial visibility pilot, 3 smoke trials, 4 priming runs, 120 benchmark trials, 32 neutral reconstruction passes and 16 fresh validation replays.

## Integrity and limitations

The numerical checks covered the terminal and bootstrapped Huber loss, both hidden layers, Adam, target synchronization, replay wrap, warm-up and the next optimizer update after checkpoint reload. The log audit verified the full training schedule, separate keys, unique training seeds and unchanged update counts and policy versions throughout validation. The latest checkpoint was reloaded and all 32 training prefixes reconstructed. Fingerprints matched, then the entire 50,000-entry ring, write cursor, network, target, Adam moments and RNG matched the live learner exactly.

The existing emulator, acquisition, frozen tracker and live integration match `vision-v1.0`. No prior implementation was edited. Policy selection used only RL-3 validation scores. Concurrent delivery order makes fresh training runs variable. Rebuilding replay depends on the same deterministic emulator, visual history and original savestates.

| Local checkpoint under `build/rl4/training` | Training episode | SHA-256 |
|---|---:|---|
| `best.ckpt` | 1,920 | `acf5a6b2cae50bb3edc6a47e3bfbf2ce161008bf29b218edb0d3b6c4f301d5d2` |
| `latest.ckpt` | 4,608 | `735a12232d2602a5b4f38575ac0322b95f087455c8eae672d97fd83de4fd212f` |

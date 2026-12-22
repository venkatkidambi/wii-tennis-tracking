# RL-3 results · 2026-12-21

[Commands and protocol](README.md) · [Per-trajectory results](results/trajectories.csv) · [Recomputed metrics](results/summary.txt) · [Frozen parameters and hashes](results/H1/frozen.json)

## Results

**On the held-out split, the vision rule returned 13 of 16 shots, or 13 of 15 the timing oracle could return.** It returned seven of eight on H1 and six of eight on H2. Fixed timing returned six of 16. The observed difference was 43.75 percentage points.

| Split | Policy | Overall | Returnable only / oracle-relative | Gap to oracle |
|---|---|---:|---:|---:|
| Train | Random | 39/128 (30.47%) | 39/112 (34.82%) | 57.03 pp |
| Train | Fixed | 12/32 (37.50%) | 12/28 (42.86%) | 50.00 pp |
| Train | Vision | 24/32 (75.00%) | 24/28 (85.71%) | 12.50 pp |
| Train | Oracle | 28/32 (87.50%) | 28/28 (100%) | 0 |
| Validation | Random | 21/64 (32.81%) | 21/60 (35.00%) | 60.94 pp |
| Validation | Fixed | 7/16 (43.75%) | 7/15 (46.67%) | 50.00 pp |
| Validation | Vision | 15/16 (93.75%) | 15/15 (100%) | 0 |
| Validation | Oracle | 15/16 (93.75%) | 15/15 (100%) | 0 |
| Held-out | Random | 22/64 (34.38%) | 22/60 (36.67%) | 59.38 pp |
| Held-out | Fixed | 6/16 (37.50%) | 6/15 (40.00%) | 56.25 pp |
| Held-out | Vision | 13/16 (81.25%) | 13/15 (86.67%) | 12.50 pp |
| Held-out | Oracle | 15/16 (93.75%) | 15/15 (100%) | 0 |
| All | Random | 82/256 (32.03%) | 82/232 (35.34%) | 58.59 pp |
| All | Fixed | 25/64 (39.06%) | 25/58 (43.10%) | 51.56 pp |
| All | Vision | 52/64 (81.25%) | 52/58 (89.66%) | 9.38 pp |
| All | Oracle | 58/64 (90.62%) | 58/58 (100%) | 0 |

Random rates use four independently seeded draws per shot. The two deterministic controllers have one score per shot. Conditional success divides returns by attempts on oracle-returnable shots. It equals the fraction of oracle success achieved. The oracle gap uses the overall rates. The pooled result includes the same training shots used to choose parameters. Use the final held-out split for the generalization comparison.

## Data and selection

Eight new native Metal source boots produced 64 checkpoints and 16 supporting toss snapshots. Each boot contributed four distinct shots per side. Training used T1–T4, validation V1–V2 and final evaluation H1–H2. Each split is balanced by side and by the four capture gates. The 2.2 GiB of compressed snapshots stay locally under `build/rl3/library`. The original RL-2 library remains separate and unchanged.

The library includes nine serve timings and incoming balls moving in both lateral directions. At capture, X ranged from −85.17 to +57.13 and Y from 4.28 to 39.97 in game units. Approach speed along Z at the gate ranged from 1.81 to 3.30 units per VI. The manifests retain all 97 source attempts. Nineteen repeated an opponent shot, and fourteen had no live crossing. All 64 saved shot identities and all 80 snapshot hashes were distinct.

During development I initially required both tosses to have absolute X = 30. The second toss is at X = −20. I checked it against the earlier M7.3 records, corrected the acquisition guard and restored T1 and T2's saved left tosses to finish those branches. Their original right-hand sources stayed intact.

| Family | Candidates in order | Training successes out of 32 | Selection |
|---|---|---|---|
| Fixed wait in VIs | 0, 12, 24, 36, 48, 60 | 9, 11, 9, 9, 9, 12 | 60 VIs |
| Minimum normalized v in percent | 23, 27, 32, 40, 50, 58 | 20, 20, 11, 0, 1, 24 | 58% |

The selected vision rule waits for valid kinematics, positive vertical image velocity and v ≥ 0.58. It does not consult frame IDs, shot metadata or future frames. The fixed wait is about one emulated second. The freeze file SHA-256 is `0ded93a015cb36a3f99e57269e3a9b86736b36b8b59c1d754844dd26d9059b36`. All four evaluation boots used this identical file. The freeze command rejected validation and held-out inputs in negative tests. No controller or reward changes followed the freeze.

## Oracle and failure analysis

The binary oracle established 58 successes and six exhaustive failures. Across all 64 shots we tested 627 distinct starts, including 560 chosen by controllers and 67 additional oracle probes. A full grid would have required 4,863 starts. The following six had no winning delay across all 84 legal starts combined.

| Case | T1R-20 | T2R-20 | T4R-19 | T4L-20 | V2R-20 | H2R-20 |
|---|---:|---:|---:|---:|---:|---:|
| Failed delays tested | 7 | 2 | 35 | 20 | 10 | 10 |

On held-out right serves the vision rule achieved 7/7 returnable shots. On left serves it achieved 6/8. Both avoidable failures involved contact followed by a fault. H1L-24 fired after 55 waits and had a successful alternative at 41. H2L-16 fired at 78, with successful alternatives at 28 and 60. The latter is the one held-out case where fixed timing succeeded and vision failed. A single height threshold can miss the right timing even with valid motion estimates. The data do not isolate tracker error from the rule's timing error. No post-evaluation adjustment was made.

## Runtime and checks

| Split | Physical episodes | Episodes/s | VI/s | Median reset ms | Peak process MiB |
|---|---:|---:|---:|---:|---:|
| Train | 506 | 0.884 | 72.91 | 274.70 | 1,361.2 |
| Validation | 124 | 0.661 | 65.20 | 348.14 | 1,205.8 |
| Held-out | 125 | 0.659 | 64.80 | 357.59 | 1,162.4 |
| All | 755 | 0.795 | 69.76 | 298.58 | 1,361.2 |

The rates divide physical episode or VI counts by summed reset and play time across processes. They include prefix reconstruction, image tracking, controller decisions and hashing, and exclude guest startup. Cold resets are more frequent per episode in the smaller validation and held-out grids. Whole-process peak RSS includes Dolphin. Up to four evaluations ran concurrently on the M3 Pro. Including guest startup, the four validation and held-out processes completed 249 physical episodes in 125.458 seconds, or 1.985 episodes/s combined. [Session times](results/sessions.csv) are scripting log timestamps converted to seconds within the hour.

All 755 resets reproduced the first observation digest for their checkpoint. All 64 repeat trials matched the complete vector and metadata digest, terminal length, reason and reward. The offline check reproduced the 704 controller decisions and their rewards from the neutral vector histories and physical episodes. It also rejected a test copy missing one legal timing on an unreturnable case.

The native ARM64 executable, Python vision extension and frozen hashes checked out. The archived RL-0, RL-1 and RL-2 reports reproduced, and the RL-1 native and Python tests passed. RL-3 inherited the RL-2 game-state referee and single fixed return waveform without changes. The reported accuracy uses that existing referee. This experiment did not independently annotate every new point.

## Limitations

There are only two independent held-out boots. Four shots per service side share a toss, and the matches use the same guest route and game revision. The 16 held-out observations are correlated. Four random draws per shot estimate one specific timing distribution. They do not establish a universal random-policy rate. The oracle tests what is possible from these states with this one waveform. It does not recover complete timing windows for shots with a proven return. No model was trained.

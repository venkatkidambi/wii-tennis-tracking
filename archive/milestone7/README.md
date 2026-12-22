# Milestone 7 · Stress test and final CPU tracker

[Run the tracker](#run-on-this-mac) · [Summary](results/summary.csv) · [All frame decisions](results/frames.csv) · [Conditions](results/breakdown.csv) · [Recovery intervals](results/gaps.csv) · [Timing](results/timing.csv)

**Use scale-adaptive DIC with visually verified motion for short gaps.** The [launcher](run.sh) returns the unchanged DIC measurement whenever it accepts. On a rejection it emits the constant-velocity estimate only if the frozen color, shape, proximity and history checks agree. Otherwise it leaves the coordinates blank. The algorithm has no lookahead. All four comparison modes remain available in [tracker.cpp](tracker.cpp).

The selected method added 40 correct updates with zero false additions. It improved success by 1.09 percentage points. **Reliable long-term reacquisition remains unsolved.** Terminal losses account for 1,126 of 3,664 scored images. DIC also accepted 33 wrong positions, all in one point. Short-gap verification cannot fix either problem.

## Held-out results

The comparison covers 16 new gameplay windows in four isolated boots. Each starts from one manual seed. Of 3,692 captured images retained for replay, 16 seeds and 12 images with the ball held and absent from the rendered scene are excluded from position scoring. All remaining references were in the frustum. Counts are pooled over frames, so long points carry more weight. The same points were used to select the strategy. They are not a second independent test of the chosen winner.

A success requires an output within **3 original-image pixels** of projected UV. Acceptance counts any emitted position. False positives here mean accepted positions over 3 px from UV. Blank estimates are abstentions and count as failures without being false positives. Mean, RMS and interpolated P95 include every accepted position, including large errors. Held-ball emissions are reported separately.

| Strategy | Success | Acceptance | Abstain | False positives | Mean px | RMS px | P95 px |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DIC | 2,389 (65.20%) | 2,422 (66.10%) | 1,242 | 33 | 1.024 | 4.180 | 1.321 |
| M6 blended | 2,429 (66.29%) | 2,462 (67.19%) | 1,202 | 33 | 1.023 | 4.148 | 1.324 |
| Ungated motion | 2,444 (66.70%) | 3,664 (100%) | 0 | 1,220 | 364.555 | 778.431 | 2,074.701 |
| **Verified motion** | **2,429 (66.29%)** | **2,462 (67.19%)** | **1,202** | **33** | **1.022** | **4.148** | **1.326** |

### What changed on the 1,242 DIC rejections

| Output policy | Added | Correct | Wrong | Mean / RMS / P95 on additions, px |
| --- | ---: | ---: | ---: | ---: |
| Blend | 40 | 40 | 0 | 0.994 / 1.041 / 1.351 |
| Ungated | 1,242 | 55 | 1,187 | 1,073.470 / 1,337.004 / 2,465.836 |
| Verified motion | 40 | 40 | 0 | 0.945 / 0.991 / 1.326 |

All strategies share exactly 2,422 DIC measurements. For the selected method the other 40 outputs are **predictions** supported by current image evidence. They are labeled separately and never update DIC. The visual gate is identical to M6. Using motion directly skips the final centroid adjustment. It gave the same decisions as blending and lower mean, RMS and P95 errors on those additions.

The ungated comparator uses the last DIC velocity for every subsequent miss, even after terminal loss. Coordinates remain unclipped to expose drift. It also emitted positions on **12/12 absent-ball images**, versus zero for the other methods. An additional diagnostic limited the same ungated estimates to the first two misses. That cap retained all 55 correct additions but still added 21 false positives, for 54 overall. Relative to verified motion, it bought 15 more correct frames at the cost of 21 more wrong outputs. The visual check therefore matters even over short gaps.

### Recovery delay

Use the same maximal DIC rejection runs for every strategy. Start at the first scorable miss and count elapsed source frames to the next correct output, including that miss as delay zero. No correct output before clip end is right-censored. Means and medians below cover only the 36 resolved starts out of 48. Intervals can share a later loss. A correct extrapolation counts as an output recovery even if DIC stays lost.

| Strategy | Immediate | Mean frames | Median | Still unresolved |
| --- | ---: | ---: | ---: | ---: |
| DIC | 0 | 1.67 | 2 | 12 |
| Blend | 22 | 0.56 | 0 | 12 |
| Ungated | 35 | 0.08 | 0 | 12 |
| Verified | 22 | 0.56 | 0 | 12 |

## Stress conditions and limitations

[Point inventory](results/points.csv) · [Wrong measurements](results/wrong-measurements.csv) · [Per-frame reference and events](results/labels.csv)

* The guest served from the right in nine windows and left in seven. Verified success was 1,439/2,095 (68.69%) on the right and 990/1,569 (63.10%) on the left. The two extended rallies, B1 and B3, included four and five racket contacts. Verified success was 300/305 on B1 and 79/437 on B3. B3 was still in play at the capture limit. These figures reflect very different loss histories.
* The recordings include faster and slower serves, near-net volleys, deep returns, 35 low bounces and five back-wall impacts. Post-run kinematic event tags identify 37 racket contacts including 16 serves. They are inferred from the calibrated trajectory, not guest event codes. A depth reversal inside 190 game units before point end marks a return. No bounce since the preceding strike marks a volley. A low vertical minimum below 4 after service marks a bounce. A reversal at absolute depth ≥190 marks a wall. Each event window includes the marked frame and two neighbors on each side.
* Verified successes near serves were 67/80, near non-volley returns 47/90, volleys 4/15, bounces 111/175 and walls 18/25. Windows include cases already lost at impact. A low score in a window does not establish that contact caused the loss.
* The same translucent Server label crosses the toss at indices 8–10. DIC passed 16/48 and verification passed 48/48. **32 of the 40 gains came from this repeated overlay.** Only eight additions came in flight. Excluding those three toss images per clip, success went from 65.62% to 65.85%. The first two result-arrow images of the 15 completed points gave 4/30 successes and 26 abstentions. There were no recovery gains there. These are manually reviewed interference windows, with varying degrees of occlusion. They are distinct from the completely absent held-ball intervals.
* B3 and B4 included a missed toss, a brief hold and a second toss. They retained the original seed. No second initialization was allowed. Terminal loss occurred in B3, B4, C4, D1 and D4. The underlying M4 tracker enters its terminal state after eight misses. Its status and timing remain visible in the output.
* All 33 accepted outliers were in D4, across source IDs 6681–6717. In [frame 6697](clips/D4/006697-81955933488.png) the accepted center was near the far player's arm at (384.24,104.40), while the ball was at (388.61,79.91). DIC confidence was 0.675 and the error was 24.88 px. Maximum accepted DIC error reached 55.40 px. This failure persists in every strategy because fallback runs only after rejection. Confidence describes the DIC fit, not a calibrated probability or a score for the prediction.

## Native performance

Apple M3 Pro, ARM64, Apple Clang 21, C++17, one CPU thread per tracker. Four separate processes received identical RGB bytes. Each timing is the median of 15 updates from the same incoming state. State advances once. Times exclude decoding, pipe I/O, CSV, benchmark sorting and evaluation. Process RSS is the largest observed macOS high-water mark across clips. It excludes the decoder and the Python replay driver.

| Native mode | Mean / P95 µs, all updates | Mean / P95 µs, active DIC | Peak RSS MiB | Fixed work bytes |
| --- | ---: | ---: | ---: | ---: |
| dic | 22.44 / 36.46 | 32.35 / 38.43 | 2.234 | 30,620 |
| blend | 22.39 / 36.46 | 32.28 / 37.63 | 2.219 | 35,704 |
| motion | 22.32 / 36.46 | 32.17 / 36.80 | 2.203 | 30,620 |
| verified | 22.32 / 36.46 | 32.17 / 37.54 | 2.203 | 35,704 |

Each process also has a reusable 875,520-byte RGB buffer. Fixed work sizes count the tracker, state and optional detector/history objects. They exclude transient stack scratch. Small cross-process RSS and time differences are within run variability. On 3,676 updates including the held-ball period, 1,126 were already terminal. Use the 2,550 active registrations to estimate typical computation. Mean time on active rejections was 42.81 µs for DIC and 43.10 µs for verification. The decision adds no frame of buffering.

## Run on this Mac

From the project root, run the finalized tracker on the four-contact B1 clip. The raw contract is **640×456 RGB24, consecutive rows, no header**. Frame zero must contain the manually selected ball. Change the two integer seed coordinates for a different input.

```sh
rtk proxy sh milestone7/build.sh
rtk proxy sh -c 'ffmpeg -v error -threads 1 -pattern_type glob -i "milestone7/clips/B1/*.png" -threads 1 -pix_fmt rgb24 -f rawvideo pipe:1 | ./milestone7/run.sh 344 370 > build/m7/B1.csv'
```

The [launcher](run.sh) selects `verified` with one update per image. The direct invocation is `build/m7/tracker verified 344 370 1` on the same byte stream. The other mode names are `dic`, `blend` and `motion`. Output is CSV on stdout. Stderr reports frame count, process peak RSS in bytes, RGB buffer bytes and work bytes. The `source` column separates `seed`, `measured`, `blended`, `ungated`, `verified` and `abstain`. Read `source` alongside `dic_status`. M4's own `recovered` is a measured registration. Only the comparison runs include the blend and ungated labels.

### Rebuild the benchmark

```sh
rtk proxy shasum -a 256 -c milestone7/frozen.sha256
rtk proxy sh milestone7/build.sh
rtk proxy python3 -IB milestone7/replay.py 15
rtk proxy python3 -IB milestone7/labels.py
rtk proxy python3 -IB milestone7/score.py
rtk proxy python3 -IB milestone7/verify.py
```

Replay and scoring regenerate M7 result tables. The optional last regression command uses the existing M4 and M6 binaries. These matched every M7 baseline and blend status and position across the 16 clips. A separate one-pass AddressSanitizer and UndefinedBehaviorSanitizer replay reproduced all 14,768 non-timing prediction rows.

[Protocol](protocol.md) and [hashes](frozen.sha256) were frozen before the first held-out recording. [Replay](replay.py) knows only the clip folders, frame names, seeds and native modes. Input data came directly from unmarked lossless PNGs. Each tracker got the same byte stream. [Image-only outputs](results/tracks.csv) were saved and hashed before the [label builder](labels.py) accessed telemetry. Only the [scorer](score.py) compares positions to emulator UV.

The label builder verifies the prediction digest, frame names and IDs, per-frame RGB CRC, full decoded stream SHA-256, XFB ticks, unique source callback, one-VI delivery lag, two-VI source-to-state lag, matching camera copies and raw viewport. It reuses the M3 projection with the same integer-centered pixel convention. All 3,692 retained frames passed. M3's earlier independent manual comparison had 0.426 px mean discrepancy. This is inherited calibration, not a fresh manual accuracy study on these points.

### Recording provenance

The [batch runner](record.sh) used the existing M2 Metal build, a new disposable profile per boot and the original Wii Sports USA revision 1 image. It sent scripted controller inputs, routed rendering to the hidden batch window and read rendered XFB frames directly. No desktop capture, emulator source edits, additional dependency, neural model or user interaction was required. The [external recording script](acquire.py) sampled XYZ and camera data separately from image replay. Pilot runs were excluded. Matrix mismatches during non-gameplay transitions were logged for exclusion. None occurred in the retained windows.

These commands launch fresh matches. Run individually. Captures are large, and game outcomes and point boundaries can vary between boots.

```sh
rtk proxy ./milestone7/record.sh 0 record
rtk proxy ./milestone7/record.sh 1 record
rtk proxy ./milestone7/record.sh 2 record
rtk proxy ./milestone7/record.sh 3 record
```

Each prints a new directory under `build/m7`. Original study inputs are already retained in [clips](clips) and [telemetry](telemetry). The 2.6 GiB selected PNG set was cloned locally with APFS copy-on-write. The full recording directories, including unselected replays, are under the ignored build folder. The study used these image-only release offsets relative to each scheduled point.

| Boot | Plan | Trial | Starts |
| --- | ---: | --- | --- |
| A | 0 | record-0.nQANGLct | 5 5 5 5 |
| B | 1 | record-1.u9jXyVg4 | 5 5 40 42 |
| C | 2 | record-2.3qp85rzx | 5 5 5 41 |
| D | 3 | record-3.Ovz8rSmS | 5 5 5 5 |

[prepare.py](prepare.py) takes a new session letter, its capture path and four manually inspected release offsets. It creates the per-session manifest and clones the selected images. For example, the archived B preparation used `rtk proxy python3 -IB milestone7/prepare.py B build/m7/record-1.u9jXyVg4 5 5 40 42`. Existing manifests are protected against overwriting. For fresh data use a separate copy of the M7 scripts in a sibling folder with empty clip and result directories. Copy the four capture CSVs into its `telemetry/<trial-directory-name>/` after replay. Use its own script paths for preparation and scoring.

At B3, B4 and C4 a previous replay was still visible at the scheduled start. Original PNG inspection established the later release times. All 16 release images showed the ball centered around (344,370). The endpoint is five images after the first red result label, capped at the capture boundary. Boundaries and occlusions were checked visually. The clip stops before replay footage. B3, which had no ending label in the recorded window, runs to its last recorded frame. No tracker outputs were used to choose clips.

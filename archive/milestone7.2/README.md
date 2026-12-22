# Milestone 7.2 · Ball identity and reacquisition

**Combined returned 3,551 correct positions out of 3,664 targets (96.92%), with 113 abstentions and zero accepted errors above 3 px.** It addressed all five original failure episodes. One later nine-frame gap remained at the end of D4. All 16 sequences are development data. A fresh held-out test is still needed.

[Image-only predictions](results/tracks.csv) · [Scored frames](results/frames.csv) · [Coverage and errors](results/summary.csv) · [Points](results/points.csv) · [Error cases](results/wrong.csv) · [Source counts](results/sources.csv) · [Visual evidence](results/evidence.png)

## Comparison

The baseline is M7's selected verified-motion policy. All four use the original manual seed and M7's short-gap prediction check. Each tracker processed the same 3,692 RGB images. Exclude 16 seeds and 12 held images from position scoring. No method emitted a position on a held image. Success counts returned positions within 3 px inclusive of projected UV. Coverage counts all positions. Errors include every accepted position in original 640×456 pixels.

| Method | Correct | Success | Coverage | Blank | Wrong DIC | Terminal losses | Mean / RMS / P95 px |
|---|---:|---:|---:|---:|---:|---:|---|
| Baseline | 2,429 | 66.29% | 67.19% | 1,202 | 33 | 5 | 1.022 / 4.148 / 1.326 |
| Identity only | 2,555 | 69.73% | 69.73% | 1,109 | 0 | 5 | 0.593 / 0.700 / 1.265 |
| Reacquisition only | 3,516 | 95.96% | 96.89% | 114 | 34 | 1 | 0.862 / 3.474 / 1.288 |
| **Combined** | **3,551** | **96.92%** | **96.92%** | **113** | **0** | **1** | **0.563 / 0.673 / 1.247** |

All wrong outputs were DIC fits. Reacquisition alone retained the 33 errors on D4 and added a 9.01 px error on D1 at 3496. Combined corrected 29 of the original errors and abstained on four. It also abstained on three previously correct frames. Its worst accepted error was 2.71 px.

A terminal loss is a suffix of at least eight consecutive updates without a committed DIC or confirmed RGB position. Counting eight final scorable frames without a correct output gives the same totals. Reacquisition keeps searching past eight misses. Identity alone postponed the D4 terminal gap to the last 65 frames.

## Recovery

[Original five episodes](results/five.csv) · [All sustained gaps](results/episodes.csv) · [Delays](results/recovery.csv)

| Original loss | First scorable miss | Combined response | Delay |
|---|---:|---|---:|
| B3 second toss | 5581 | Global reset at 5583 | 2 |
| B4 second toss | 6681 | Global reset at 6683 | 2 |
| C4 serve | 6674 | Global reset at 6681 after head occlusion | 7 |
| D1 return | 3468 | Expanded local reset at 3470 | 2 |
| D4 hand switch | 6718 | Already tracking at the original rejection run | 0 |

At D4 6681, the initial identity failure, the geometry check vetoed the hand. A verified prediction missed by 0.52 px, followed by a correct DIC fit at 6682. This prevented the original loss. Reacquisition alone first returned a correct position after that rejection run at 6722.

A sustained gap begins with the first of at least three DIC misses. It ends on a confirmed RGB reset, a DIC return or clip end. A reset frame counts as a DIC miss. Consecutive confirmed RGB updates belong to that reset. Count from the first scorable miss at delay zero, excluding unresolved episodes from delay averages. Methods encounter different gaps.

| Method | Correct returns / gaps | Mean / median delay, frames | Correct RGB resets | Mean / median reset delay |
|---|---:|---:|---:|---:|
| Baseline | 2 / 11 | 3 / 3 | — | — |
| Identity | 3 / 12 | 3 / 3 | — | — |
| Reacquisition | 19 / 24 | 3.32 / 3 | 16 / 16 | 3.38 / 2 |
| Combined | 20 / 25 | 3.00 / 2.5 | 16 / 16 | 3.00 / 2 |

Combined made eight local and eight global resets. All 15 with subsequent footage returned to correct DIC measurements, with median delay four frames from the first target miss. D3 ended on the reset frame. During the B4 face overlap the RGB detector supplied 12 further positions before DIC resumed. Overall the 3,551 positions comprised 3,468 DIC fits, 52 visually verified motion predictions and 31 confirmed RGB positions including resets.

**Remaining failures.** A3, B4, C4 and D1 each ended with six unanswered frames during result graphics. D4 lost contrast against the bright sideline at 6871 and the result arrow followed at 6874. A lone candidate at 6872 never obtained three-frame support. The tracker abstained through 6879. Small single-color balls, overlapping objects, scene cuts and changes in rendering or lighting remain risks. The color tests were developed on this game's two-tone ball. Zero observed false positives here does not establish reliability on unseen rallies.

## Implementation and cost

The [native tracker](tracker.cpp) reuses the unchanged M4 registration and M6 gate. The [RGB verifier and finder](appearance.h) keep the original seed color contrasts and DIC template. A tentative fit must pass independent RGB cap, circular fill, surrounding contrast, centroid and motion checks before its state is committed. The original short-gap gate can emit a verified prediction without changing DIC state.

- **Tracking** starts after initialization or a committed observation. A rejected fit triggers an immediate local search in the acquisition modes.
- **Uncertain** covers one or two consecutive misses. Local half-widths expand through 44, 64 and 84 px around the last observation, in addition to M4's native search.
- **Searching** begins after three misses. A final local DIC attempt precedes full-frame search on the fourth miss. Global scans repeat until confirmation. The two modes without reacquisition retain M4's eight-miss cutoff.

The finder groups warm pixels across narrow white seams, tests circular support at radii from 1.8 to 10.5 px near each component's diameter and links up to 24 candidates. It requires three consecutive observations with coherent motion and size. It abstains on competing confirmed tracks or candidate overflow. A reset updates position, velocity and scale only. The implementation uses fixed arrays, one reusable RGB buffer and no per-frame heap allocation in the tracking kernel.

[Per-state and per-operation timings](results/timing.csv) · [Per-process resources](results/resources.csv)

Apple M3 Pro, native ARM64, one CPU thread per tracker. Entries are mean / P95 microseconds by **incoming** state. Overall timing includes 3,676 updates per method, including holds. Each cost is the median of 11 calls using identical incoming state. Decoding, I/O, profiling, state restoration for repetitions and sorting are excluded.

| Method | Tracking | Uncertain | Searching | Overall | Peak RSS MiB |
|---|---:|---:|---:|---:|---:|
| Baseline | 31.77 / 37.13 | 45.69 / 54.43 | 1.86 / 0.04 | 22.59 / 37.21 | 2.28 |
| Identity | 32.35 / 37.54 | 45.57 / 55.12 | 2.12 / 0.04 | 23.86 / 37.67 | 2.28 |
| Reacquisition | 32.14 / 37.13 | 63.67 / 94.82 | 406.47 / 494.29 | 38.74 / 48.14 | 2.52 |
| Combined | 32.68 / 37.58 | 63.77 / 95.41 | 398.02 / 484.67 | 38.68 / 48.25 | 2.53 |

Most baseline and identity searching updates had already stopped work, explaining their tiny P95. Combined executed 46 full-frame scans at 427.56 / 485.26 µs. Maximum sampled resident memory was 2.53 MiB in each combined state. Fixed persistent work storage was 335,608 bytes with reacquisition and 36,300 without, plus 875,520 RGB bytes. RSS includes the native process and excludes decoding and the replay driver. Timings are kernel measurements on this Mac.

## Run from the project root

```sh
rtk proxy shasum -a 256 -c milestone7.2/frozen.sha256
rtk proxy sh milestone7.2/build.sh
rtk proxy sh -c 'ffmpeg -v error -threads 1 -pattern_type glob -i "milestone7/clips/D4/*.png" -threads 1 -pix_fmt rgb24 -f rawvideo pipe:1 | milestone7.2/run.sh 344 370 > build/m72/D4.csv'
```

The launcher selects combined with one update per frame. The direct CLI is `build/m72/tracker MODE SEED_U SEED_V 1` with modes `baseline`, `identity`, `reacquire`, `combined`. Supply consecutive headerless 640×456 RGB24 images and a manual first-image center. Use `source` for the final decision. `dic_status` describes the tentative registration and `check` records the independent verdict. Blank coordinates mean abstention.

### Reproduce the comparison

```sh
rtk proxy python3 -IB milestone7.2/replay.py 11
rtk proxy python3 -IB milestone7.2/score.py
rtk proxy python3 -IB milestone7.2/evidence.py
rtk proxy /usr/bin/clang++ -arch arm64 -std=c++17 -O2 -g -fsanitize=address,undefined -fno-omit-frame-pointer -fno-sanitize-recover=all milestone7.2/tracker.cpp -o build/m72/check
rtk proxy python3 -IB milestone7.2/replay.py 1 build/m72/checked build/m72/check
rtk proxy python3 -IB milestone7.2/verify.py build/m72/checked
```

These regenerate only M7.2 results and build outputs. [Protocol](protocol.md) and [code hashes](frozen.sha256) were frozen before scoring. [Replay](replay.py) uses manual seeds and unmarked pixels and hashes predictions before [evaluation](score.py) reads M7's projection labels. Stream hashes matched M7. Calibration uncertainty is inherited from M3. Image-only pilot inspection informed the final color and motion checks. No emulator values enter initialization, verification, prediction or recovery.

All 3,692 baseline rows matched the original M7 decisions and positions. One-pass release and sanitizer runs reproduced all 14,768 rows excluding timing and resident memory. [Synthetic tests](verify.py) check global confirmation at three radii, ambiguity and stationary distractors.

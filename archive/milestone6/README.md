# Milestone 6 · Image-only recovery after DIC rejection

[Frame results](results/frames.csv) · [All rejections](results/rejections.csv) · [Accuracy](results/accuracy.csv) · [Recovery intervals](results/intervals.csv) · [Timing](results/timing.csv) · [Native source](recovery.cpp)

**Keep recovery opt-in.** It filled 12 of 15 rejected frames on A–C and 2 of 4 on the held-out E. All 14 scored additions were within 3 px. The gain on E came entirely from the repeated serve label. Its two later misses remained unresolved. The detector improves measured coverage but the additional centers are less precise. This small test cannot establish a low false-recovery rate on novel flights.

## Results in original 640×456 pixels

The same manually selected seed at (344,370) on 3259 is excluded. Each rally has 154 updates. A failure is a rejection or an accepted center **more than 3 px** from synchronized UV. A false recovery is an accepted detector center over that threshold. Mean, RMS and interpolated P95 use accepted estimates, including any outliers. Both methods use the same evaluation frames. Error statistics cover different numbers of accepted centers.

| Data | Method | Accepted | Coverage | Rejected | Accepted over 3 px | Failure | Mean | RMS | P95 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A–C | Original | 447/462 | 96.75% | 15 | 0 | 3.25% | 0.409 | 0.471 | 0.746 |
| A–C | With recovery | 459/462 | 99.35% | 3 | 0 | 0.65% | 0.432 | 0.510 | 0.810 |
| E held out | Original | 150/154 | 97.40% | 4 | 0 | 2.60% | 0.383 | 0.448 | 0.757 |
| E held out | With recovery | 152/154 | 98.70% | 2 | 0 | 1.30% | 0.392 | 0.461 | 0.793 |
| D | Original | 149/154 | 96.75% | 5 | — | — | — | — | — |
| D | With recovery | 151/154 | 98.05% | 3 | — | — | — | — | — |

D has no synchronized camera table, so its two additions are unverified. The image-only output includes D. It contributes to neither the scored denominators nor the false-recovery count.

| Rejected frames only | Correct additions | False additions | Still rejected | Mean px | RMS px | P95 px | Max px |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A–C | 12 | 0 | 3 | 1.279 | 1.300 | 1.620 | 1.645 |
| E | 2 | 0 | 2 | 1.063 | 1.063 | 1.066 | 1.066 |

**Rejection and wrong acceptance are distinct.** The combined system copied every accepted DIC result, including M4's own `recovered` status. No accepted DIC estimate exceeded 3 px on the scored clips. The fallback cannot catch a confidently wrong DIC match because it never runs on accepted frames. Its own gates are binary. The confidence in the frame table belongs to DIC, including when DIC rejected the frame. No probability is assigned to color matches.

### Timing of recovery and failure cases

The interval metric counts frames from the first DIC rejection until the next correct output. A successful same-frame fallback has zero delay. DIC's own internal reacquisition time is unchanged.

* On A–C the mean delay fell from 1.50 to 0.30 frames across ten intervals. Seven intervals were filled immediately and completely. The remaining three lasted one frame each.
* On E the two delays went from 2 and 2 frames to 0 and 2. Frames 3267–3268 were filled during the translucent Server overlay. At 3348–3349 the second-bounce arrow overlapped the tiny ball. No suitable component survived on 3348 and the history guard blocked 3349.
* Six of twelve additions on A–C also came from 3267–3268. Excluding that repeated pair, recovery succeeded on 6/9 rejected updates on A–C, all in A, and 0/2 on E. A3391 had adjacent yellow trim. A3411 and C3346 had point-result arrows. These three remained blank.
* A post-run [motion audit](results/motion-audit.csv) reconstructs the constant-velocity prediction from M4's logged centers at five-decimal precision. On all 14 scored fills this estimate was closer than the blended output, averaging 0.761 versus 1.249 px. Blind extrapolation across all 19 scored misses would have exceeded 3 px at A3411 (5.485 px). The gate abstained there and also withheld four predictions that would have passed. The evidence supports a rejection check more strongly than a centroid correction. This diagnostic was computed after freezing the tracker and did not change any parameters.

## Implementation and isolation

[recovery.cpp](recovery.cpp) compiles the original [C++17 source](../milestone4/dic.cpp) into a separate executable, renaming only its command-line entry point for inclusion. DIC keeps its template, motion, scale, thresholds and miss counter. Recovery never writes to that state. This is short-gap output recovery with no reseeding, interpolation from future frames or search after sustained loss.

1. Require two consecutive DIC observations before a gap. On rejection only, extrapolate the last accepted DIC velocity for one or two steps. The second step also needs a successful first detection. Use the manual template radius of 6.5 px scaled by the last accepted DIC scale.
2. Search only around the prediction, with a half-width of `ceil(2r+1)` and no cropping across image boundaries. The maximum inspected area is 39×39. Find eight-connected saturated yellow components using RGB thresholds in the source. The thresholds and component limits came from inspection of unmarked A, C and D images around image-only DIC predictions. No UV or XYZ is involved.
3. Reject clipped components, fewer than five pixels, area outside 20–80% of the expected disk, implausible dimensions, sparse components and elongated stripes. Require the centroid within 0.8 radii of the prediction. On a second miss limit the change in centroid residual to 0.6 radii. Require a unique qualifying component.
4. The bright patch covers only a part of the ball. Emit the midpoint of the centroid and prediction when supported. Otherwise abstain. There is no motion-only output.

[Replay](replay.py) decodes unmarked PNGs once per clip using the installed FFmpeg and pipes the same RGB24 bytes into the unmodified M4 executable and the M6 executable. The native trackers receive pixels, a seed and repeat count. The driver verifies equality of DIC status and coordinates on every frame. It writes [raw tracks](results/tracks.csv) and their hashes and exits. Only [score.py](score.py) reads projection files. It verifies digests, M4 agreement, frame order, names, IDs and XFB ticks. UV is independent of the tracker and retains the uncertainty described in [Milestone 3](../milestone3/README.md).

### Held-out data

[Rally E](rally-e) is the separately recorded +32 swing trial `build/m3/record.gzqcrJE9` from an earlier isolated M3 recording session. It was available locally and unused by the M4 and M5 benchmarks. No new game launch or GUI was needed. The [source and replay hashes](frozen.sha256) were recorded before inspecting E's images. Its seed was checked on the unmarked release image. Reference files were brought into M6 only after predictions were saved. The original capture checks verified all 180 PNGs and the two-field alignment. The regenerated projection matched the archived table byte for byte. Post-run XYZ differs from A and C on 119 frames and B and D on 117 frames. E has a different flight but shares the serve view, and is a single holdout.

## Computational cost

Native Apple M3 Pro, Apple Clang 21, C++17, ARM64, single-threaded tracking. No model, GPU or extra tracking library. The implementation adds 5,084 bytes of fixed detector and history storage. [Peak process RSS](results/resources.csv) rose from 2.188 to 2.203 MiB. Each process has one 875,520-byte RGB frame. There are no per-update heap allocations in the detector.

| Data | Standalone M4 µs | Paired DIC µs | Combined µs | Paired increase | Fallback on rejection, mean / P95 µs |
| --- | ---: | ---: | ---: | ---: | ---: |
| A–C | 31.325 | 31.190 | 31.227 | 0.037 µs (0.12%) | 0.717 / 1.292 |
| E | 30.800 | 30.757 | 30.785 | 0.028 µs (0.09%) | 0.615 / 1.278 |

Each frame used the median of 15 timed updates from the same incoming state. The state advances once. Paired timers cover DIC and the complete update within the same process. The second segment includes bookkeeping and short-circuited rejection checks. Sorting, decode, pipe I/O, CSV and scoring are excluded. The average increment is close to timer resolution. Independent process timings fluctuate more than the paired difference. Treat these as approximate warm costs. A separate single-pass run and AddressSanitizer plus UndefinedBehaviorSanitizer run matched all 775 non-timing rows, including seeds.

## Reproduce

Run from the repository root. These steps leave the original tracker and TAPIR intact. The replay and score commands regenerate only M6 results. The pre-existing M4 binary is required and can be built with `rtk proxy sh milestone4/build.sh` if absent.

```sh
rtk proxy shasum -a 256 -c milestone6/frozen.sha256
rtk proxy shasum -a 256 -c milestone6/rally-e.sha256
rtk proxy sh milestone6/build.sh
rtk proxy python3 -IB milestone6/replay.py 15
rtk proxy python3 -IB milestone6/score.py
```

For a single-pass check without overwriting results, run `rtk proxy python3 -IB milestone6/replay.py 1 abcde build/m6/single`. To verify the held-out capture timing, run `rtk proxy python3 -IB milestone2/check.py milestone6/rally-e`. The original public baseline remains available through the [Milestone 4 commands](../milestone4/README.md).


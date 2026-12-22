# Milestone 7.3 · Independent validation of frozen M7.2

**11,104 correct positions on 11,554 scored updates (96.11%).** Combined returned 11,136 positions, missed the 3 px tolerance 32 times and abstained 418 times. Two sequences ended with at least eight consecutive misses. The development result of zero accepted errors did not carry over.

[Per-sequence table](results/sequences.md) · [Per-sequence CSV](results/sequences.csv) · [All frame decisions and references](results/frames.csv) · [Confidence intervals](results/intervals.csv) · [Failure crops](results/failures.png) · [Wrong positions](results/wrong.csv)

## Held-out design

The original [M7.2 source hashes](../milestone7.2/frozen.sha256) and [existing ARM64 executable](tracker.sha256) were checked before acquisition and again at replay. No parameters or tracker code changed. The [protocol](protocol.md), [input plans](plans.csv) and [acquisition hashes](design.sha256) preceded the first scored boot. Menu-only tests stopped before serving.

- Eleven new Dolphin processes with separate empty profiles produced four scheduled points each. All 44 windows were retained. There were 23 right and 21 left serves, 12 extended rallies and four windows capped before a result graphic. No full decoded clip duplicated another or an M7 development clip. Early tosses, repeated matches and point transitions are correlated.
- E–L are 32 single-view points against Matt and Miyu using three guest avatars, with and without a CPU teammate. M–O are 12 split-screen points with Guest A, B or C opposite the server alongside Miyu. The scheduled controller also drives the opposing guest slot. This varies the matchup and camera layout together. It does not establish performance against a broad range of CPU skill levels.
- The calibrated trajectory yielded 137 inferred racket contacts including serves, 23 volleys, 120 low bounces and nine back-wall reversals. Extended requires four or more contacts and at least three net crossings. Event tags are kinematic proxies. The [condition breakdown](results/subsets.csv) includes two neighbors on each side of an impact.
- The game was Wii Sports USA revision 1 in the existing M2 batch Metal build. The tracker received intact 640×456 RGB24 images including both halves when split. It got one image-selected seed per point. The left viewpoint defines the reference in split-screen. No region mask or camera hints entered tracking.

## Results and uncertainty

| Metric | Estimate | Boot-level 95% interval |
|---|---:|---:|
| Success | 96.11% | 94.99–96.98% |
| Acceptance | 96.38% | 95.39–97.16% |
| Wrong among accepted | 0.287% | 0.036–0.607% |
| Terminal loss | 2 / 44 (4.55%) | 0–11.36% |
| Mean error | 0.591 px | 0.515–0.694 |
| RMS error | 0.759 px | 0.623–0.907 |
| P95 error | 1.429 px | 1.210–1.758 |
| Correct return after sustained rejection | 65 / 89 (73.03%) | 67.47–77.89% |
| Mean return delay, resolved only | 3.06 frames | 2.76–3.39 |
| Mean confirmed RGB restart delay | 3.04 frames | 2.71–3.38 |

The primary M7.2-compatible score includes result graphics. Every accepted position contributes to the pixel errors, including outliers. Success requires a returned estimate within 3 px of projected UV inclusive. The [bootstrap](intervals.py) resamples 11 entire boots with replacement 5,000 times, preserving all frames, repeated points and episodes within each boot. Intervals use the 2.5th and 97.5th percentiles of pooled estimates. With only 11 boots they describe variation under this mix of conditions. They omit systematic projection and manual annotation uncertainty.

### Recovery and losses

[Episode details](results/episodes.csv) · [All RGB resets](results/resets.csv) · [Output sources](results/sources.csv)

A sustained episode has at least three DIC misses. A confirmed RGB reset ends the episode and counts as a DIC miss on that image. Delay is zero-based from the first scorable miss. The 65 correct returns comprised 56 RGB resets and nine DIC returns. Median delay was two frames. The other 24 episodes ended at the clip boundary, including 21 confined to result graphics. Unresolved episodes have no assigned delay.

All **57 scorable RGB restarts** were within tolerance, 39 local and 18 global. One followed a shorter interruption of an already confirmed RGB trajectory. Another two restarts lacked verified reference coordinates and are excluded. Median delay was two frames, range one to ten. The next DIC fit was correct in all 53 scorable resets with a subsequent fit before another restart or clip end. A 100% bootstrap interval for reset correctness is degenerate because no scored reset failed. The observed run cannot bound the unseen failure risk from that interval.

Both terminal definitions agreed. F1 abstained from 3659 through 3666 and N2 from 4764 through 4776. The ball reached the bottom of the image or disappeared behind the near court boundary before the result graphic. The pre-graphic tails were two and seven frames respectively. Neither alone meets the eight-frame terminal rule.

### Accepted errors

- **Single view** yielded 8,635 correct of 8,943 targets (96.56%). The two errors were a verified prediction on G4 at 7126 (3.78 px) and a DIC fit on K4 at 7246 (3.11 px).
- **Split-screen** yielded 2,469 correct of 2,611 (94.56%). All 30 accepted errors came from M3, N3 and O3. For these right-side tosses my fixed manual query (250, 370) was 2.68 px left of the projected release center. The early estimates have a similar offset. The [post-hoc seed check](results/seed-audit.csv) suggests sensitivity to initial placement. No corrected query was tested. The largest split-screen error was 3.35 px. These counts include repeated marginal threshold crossings.
- Of 32 accepted errors, 31 were DIC fits and one was verified motion. None came from confirmed RGB updates. The maximum error over all outputs was 3.78 px.

### Visibility and reference integrity

[Visibility codes](visibility.csv) apply to the crops in display order on [sheet 1](results/review-1.png), [sheet 2](results/review-2.png), [sheet 3](results/review-3.png) and [sheet 4](results/review-4.png). I reviewed deterministic source samples centered on post-hoc UV without prediction overlays. This is a targeted review, heavily sampling overlays. It cannot estimate the proportion of all frames containing occlusion.

| Observation | Correct / sampled | Interpretation |
|---|---:|---|
| V | 173 / 177 | Ball readily visible |
| P | 56 / 79 | Partly obscured, including translucent labels and racket overlap |
| O | 1 / 37 | Heavily obscured by foreground or overlay |
| U | 6 / 10 | Visibility unclear |
| X | — | One sampled image without verified UV |

The 11,251 unreviewed scored frames have no visibility claim. A frustum hit alone cannot establish visibility. The first visually checked point-ending graphic marks a conservative out-of-play interval, distinct from occlusion. On these 237 images the tracker returned 46 correct positions and abstained 191 times. **Before the result graphic success was 97.71%** (11,058 / 11,317, boot interval 96.86–98.37%). This boundary can lag the physical end of play.

All 11,636 retained images passed RGB CRC, XFB tick and consecutive VI checks. Exclusions were 44 manual seeds, 11 stationary held-ball images on G2 and H4 with no outputs, and 27 nonseed images where camera copies disagreed during transitions (G2 one, G4 22, H4 four). The 15 emitted positions on the latter remain ungraded. Excluding the three affected points entirely gave 96.30% success. The [reference join](reference.py) uses M2's one-VI delivery and two-VI state offsets, M3's existing transform and the logged 640×456 or left 320×456 viewport. The [25 independent split-screen marks](results/split-check.csv) gave 0.744 px mean and 1.646 px maximum discrepancy. No position or timing correction was fitted. Errors near 3 px should be interpreted with that uncertainty in mind.

## Native CPU performance

[Serial timings](results/serial.csv) · [Latency intervals](results/latency-intervals.csv) · [Per-point, per-state timings](results/serial-points.csv) · [First-pass timings under concurrent load](results/timing.csv)

| Incoming state | Updates | Mean µs | P95 µs | 95% interval for mean µs |
|---|---:|---:|---:|---:|
| Tracking | 11,051 | 32.98 | 37.50 | 32.50–33.59 |
| Uncertain | 372 | 64.59 | 96.33 | 62.09–67.02 |
| Searching | 169 | 414.29 | 489.78 | 399.46–424.93 |
| All | 11,592 | 39.56 | 54.38 | 37.41–42.44 |

Apple M3 Pro, native ARM64 C++17, one CPU thread per tracker. The first pass overlapped other captures and replays. The [serial replay](retime.py) ran one sequence at a time after acquisition. It matched all decisions, coordinates, status fields and decoded input hashes exactly. These figures use M7.2's median of 11 repeated updates from the same incoming state. They include holds and camera exclusions and exclude decoding, pipe I/O, timing setup, sorting and resident memory sampling. Background work and CPU scheduling can affect time. The supplemental intervals reflect differences across boot workloads on this machine.

Peak serial tracker RSS was **2.55 MiB**, also the maximum sampled in each state. The first pass peaked at 2.56 MiB. Both exclude FFmpeg, the replay driver and Dolphin. The fixed tracker occupies 335,608 bytes plus one 875,520-byte RGB buffer. There were 160 full-frame searches averaging 434.49 µs.

## Reproduce on this Mac

The [manifest](manifest.csv) maps each point to an isolated session in `build/m73/`. Keep those directories. They contain lossless RGB H.264 streams (8.01 GiB total), M7 telemetry tables, input logs and disposable user profiles. Video time is a storage index. Labels use the recorded XFB ticks. Frames have logical PNG names inherited from the capture hook, but the corresponding pixels are stored in `rgb.mkv`. [Capture checksums](recordings.sha256) cover the streams, source logs and image surveys.

From the project root, these commands replay the existing data and regenerate M7.3 output. Timing fields vary. The tracker binary remains unchanged.

```sh
rtk proxy shasum -a 256 -c milestone7.3/design.sha256
rtk proxy shasum -a 256 -c milestone7.3/tracker.sha256
rtk proxy shasum -a 256 -c milestone7.3/recordings.sha256
rtk proxy python3 -B milestone7.3/replay.py
rtk proxy python3 -B milestone7.3/reference.py
rtk proxy python3 -B milestone7.3/evidence.py
rtk proxy python3 -B milestone7.3/evaluate.py
rtk proxy python3 -B milestone7.3/retime.py
rtk proxy python3 -B milestone7.3/intervals.py
rtk proxy python3 -B milestone7.3/report.py
rtk proxy python3 -B milestone7.3/diagnose.py
```

[Replay](replay.py) invokes `build/m72/tracker combined SEED_X SEED_Y 11` for each point and seals its image-only results per boot. The tables under `results/E/` through `results/O/` retain those first-pass hashes, raw predictions, memory-derived labels and conditions separately. The video contains the first five pre-roll images and four consecutive blocks of 500 frames. The zero-based video index is `5 + 500 * window + offset`. Use inclusive start and stop from the manifest.

The original capture command was `rtk proxy sh milestone7.3/batch.sh E F G H I J K L M N O`. It starts up to three independent Metal batch processes at once and creates new directories. This requires the same game and build and additional disk space. It does not replace the archived runs. Outcomes can vary. For a new run, `rtk proxy python3 -B milestone7.3/survey.py RUN_DIRECTORY_NAME` inspects the raw pixels, proposes result boundaries and saves inspection frames in that session. Manually check release offsets, result cues and seeds from RGB before using a separate manifest and results directory. In this experiment G2 started at offset 35 and H4 at 34 because of earlier replays. All other starts were 5. Independent visibility codes are specific to these images.

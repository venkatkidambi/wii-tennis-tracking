# MM-4.0 measurements

[Commands](README.md) · [Rates and counters](results/throughput.csv) · [Safety stops](results/stops.csv) · [Costs](results/estimates.csv)

**Use three guarded workers for mixed matches with headroom.** Enable early Metal submission, stride 4, no audio output, 4 s launch offsets, process reuse and the asynchronous queue. The fastest completed mixed run delivered 583.9 VI/s including worker imbalance, 27.3% above the two-worker run. Use two when the host is busy or a previous run has warned. Both configurations preserve full-rate input and observations. The pressure threshold depends on other memory use.

## Scaling a fixed match

On the 12-core CPU, 18-core GPU, 18 GB M3 Pro, each visible Sidecar worker replayed the same 9,067-VI T1 triangle match. It has 13 points, 3 games and unusually short rallies. The concurrent column measures only the interval with every worker active. Batch rates run from first active callback to last result, including imbalance. Cold rates include launch and exit. CPU and GPU here use the concurrent interval. CPU is shown as whole-machine busy percentage and the equivalent number of cores consumed by the Dolphin processes. GPU includes other applications and Sidecar.

| Workers | Concurrent VI/s | Batch VI/s | Cold VI/s | Points/min | Matches/h | Host CPU | Dolphin cores | GPU | Peak footprint |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 243.8 | 243.8 | 192.7 | 21.0 | 96.8 | 21.7% | 0.97 | 53.1% | 1,111 MiB |
| 2 | 476.2 | 387.7 | 312.2 | 33.3 | 153.9 | 35.0% | 2.15 | 71.4% | 2,194 MiB |
| 4 | 765.6 | 647.6 | 524.9 | 55.7 | 257.1 | 47.8% | 4.26 | 96.9% | 4,351 MiB |

The 4-worker peak lasted only 37.9 seconds of overlap. Six workers reached macOS pressure level 2 at startup and stopped after 9.0 s. Counts 8, 10 and 12 were skipped under the requested stopping rule. Retesting four on mixed matches stopped after 16.0 s at 4,458 MiB. A 4 s stagger and releasing the restored snapshot allowed two matches to finish, then pressure reached 2 during reassignment at 147.2 s, after a 4,706 MiB peak. Both trials are excluded from throughput. All three stops had nominal thermal state, zero new swapouts and zero swap growth. Other applications, compressed memory and available headroom can change this limit.

## Display, readback and audio

The unmodified executable completed T1 in 41.474 s (218.6 VI/s). Its original MM-3 callback with the audit sink saw 9,067 deliveries, 6,263 vision calls, 8,657 verified controller polls and 27 return triggers. The optimized single-worker scale trial took 37.189 s (243.8 VI/s, +11.5%). The scale trial omitted the per-live-field animation audit, so that comparison includes a logging difference. The stock row of throughput.csv also includes the preceding 1,136-VI prefix.

[Paired short tests](results/tuning.csv) used the same audit settings, two passes per cell on that fixed two-point prefix. Rates pool both durations. Settings ran forward then backward within each audio block. Performance varied across passes.

| Presentation stride | Readback | Muted VI/s | No output VI/s |
|---:|---|---:|---:|
| 1 | Original | 147.7 | 159.1 |
| 4 | Original | 199.2 | 184.3 |
| 4 | Skip idle encoding | 192.5 | 195.3 |
| 4 | Skip idle encoding and submit early | 243.5 | 245.5 |
| 8 | Skip idle encoding | 195.9 | 187.1 |
| 12 | Skip idle encoding | 193.1 | 199.9 |

With audio output disabled, stride 4 reduced time inside Present from 1.64 ms to 0.025 ms per swap, but the staging wait rose from 0.812 ms to 1.826 ms. Early submission brought the stride-4 encoder-bypass wait from 1.757 ms to 0.577 ms. RGB packing still took 0.157 ms per callback. The winning cell made 568 window presentations for 2,270 measured readbacks, spanning 2,272 delivered callbacks. The audio difference in this cell was below 1%, smaller than run variation. Output was disabled to avoid device work. Strides 8 and 12 were tested only without early submission. No emulated field was skipped.

## Determinism

The 24 two-point replays matched the unmodified control in RGB stream fingerprints, vision digests and trigger/input digests. All seven complete scale replays matched the full control, including point counters, game boundaries, polls and winner. The archived MM-3 reference contains numerical rows at CSV precision and score transitions. MM-4 added full-precision observation and input digests, plus RGB fingerprints. Absolute presentation IDs and host timings are excluded from equality. Per-image CRC32 followed by a stream digest checks repeatability without retaining pixels.

## Sustained mixed workload

The [job list](results/jobs.csv) covers four opening states and four gated controllers, twice each. Every complete batch contains 151,251 emulated fields, 127,329 visual updates during service and play, 101,503 live-field samples, 147,654 verified polls and 754 return triggers. MM-3's scripted transitions continue to receive callbacks. Scores cover 123 points, 21 games and 8 matches, including three losses. All eight matches agreed between the optimized two- and three-worker runs and with the saved MM-3 numerical and competitive evidence. The two complete jobs from the interrupted four-worker run independently matched as well.

| Optimized workers | Active s | Wall s | Batch VI/s | Cold VI/s | Concurrent VI/s | Points/min | Matches/h | Host CPU | Dolphin cores | GPU | Peak MiB |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 329.64 | 339.38 | 458.8 | 445.7 | 463.7 | 22.39 | 87.37 | 36.7% | 2.20 | 71.9% | 2,539 |
| 3 | 259.05 | 270.31 | 583.9 | 559.6 | 624.6 | 28.49 | 111.18 | 45.4% | 3.28 | 84.7% | 3,735 |

The three-worker overlap lasted 209.0 s. Consecutive quarter rates were 616, 655, 640 and 588 VI/s. Timing varies with the workload, including state restores in the last quarter. Both runs had nominal thermals and normal pressure throughout. Swap already in use was about 1.68 GiB. Neither run added swap or recorded a swapout. The peak footprint is a sampled sum across worker processes. System performance counters include unrelated load. This test covers multiple resets per process in one uninterrupted batch. Multi-hour stability remains untested.

[Scheduling](results/scheduling.csv) used a shared queue with the longest known jobs assigned first. The three-worker trial reached its first active callback after 10.36 s, then averaged 0.57 s per match restore including the first. One process ran two matches and the other two ran three each. From the first restore request to the final result took 259.70 s. Assigning the measured job durations round-robin at the same initial offsets models 281.75 s. The 22.06 s difference is an estimate. A different assignment can change contention and the measured durations. The equivalent two-worker values were 330.13 s and 339.70 s. These costs include timing, stream digests and the MM-3 animation audit.

The original executable also reached pressure level 2 after 251.3 seconds with three workers. It peaked at 3,718 MiB with nominal thermals, zero swap growth and no swapouts. The first three complete matches remained usable for equivalence. That stage provides no complete three-worker original-build throughput result. The final five reference jobs used two workers. Their workload is shorter and excludes the three longest matches. Use [equivalence.csv](results/equivalence.csv) to see the sources for each comparison.

### Original-build comparison

All eight original-build matches agreed with both optimized batches on the full observation digest, trigger and input digest, polls, MM-3 trace, every point, game and match result. **Whole-stream RGB repeatability was imperfect.** Five of eight original runs matched the optimized RGB/ID/time fingerprint. Three differed (T2 MM-2, T2 fixed and T4 MM-2). Both optimized batches agreed on all eight.

The [paired diagnostic](results/probe.csv) replayed T2 and T4 MM-2 in one original and one optimized process, in the same order. All 36,560 individual image CRCs and both timeline digests matched, including the 31,199 vision updates. Each original replay now matched the optimized fingerprint and differed from its own earlier original run. This rules out a discrepancy unique to the patch for those two cases. The earlier aggregate digests cannot locate the difference or distinguish timing from pixels. T2 fixed has no per-field diagnostic. Do not assume universal pixel identity.

## Incoming checkpoints

**Use one worker for checkpoint batches under the tested memory conditions.** The two-worker run stopped at 46 s with pressure level 2 and a peak of 3,564 MiB. Its 76 completed trials passed the reference checks. There was no swap growth, swapout or thermal warning. The incoming-shot environment retains a causal RGB prefix for replay. This workload reached pressure with fewer workers than the full matches.

The [single-worker batch](results/checkpoints.csv) completed all 32 T1–T4 training shots with four gated return policies each. All 128 verdicts, triggers, terminal reasons, contacts, hitters, durations in VIs and MM-3 numerical digests matched over 7,727 scored VIs. The batch took 108.21 s from first reset through final verdict (119.14 s with launch and exit), 1.183 trials/s active and 1.074/s cold. Mean reset cost was 1.470 s for a new shot including prefix reconstruction and 0.264 s when repeating the same shot. Play averaged 0.280 s. Peak footprint reached 1,927 MiB. Host CPU averaged 25.5%, Dolphin 1.01 cores and GPU 52.3%. Pressure and thermals stayed normal with no new swap.

## Planning NSGA-II time

No search or training ran. For illustration, take **32 candidates × 50 evaluated populations including initialization**, with one evaluation per candidate per population. Multiply by the number of tests per candidate and by the measured aggregate seconds per test. Divide by 3,600 for hours. These are separate workload choices. Do not add the point, game and match costs for the same match.

| Unit from the mixed workload | Pool seconds/unit | 1,600 units |
|---|---:|---:|
| Point, averaged through completed matches | 2.106 | 0.94 h |
| Game, averaged through completed matches | 12.336 | 5.48 h |
| Match | 32.381 | 14.39 h |
| First point from a fresh toss | 0.803 | 0.36 h |
| First game from a fresh toss | 14.012 | 6.23 h |

The separate checkpoint pool averaged 0.8454 s per policy and shot, grouping four policies per restored source. Evaluating all 32 shots per candidate would take about **12.02 h** for 51,200 trials on one worker. Grouping more candidates on the same shot might reduce the share of prefix reconstruction. That larger group size was not tested.

The first three rows divide batch time by the total completed units, including service, transitions and the final worker tail. The last two estimate an ideally occupied pool from measured three-worker restore requests through the first point or game-winning score change (mean 2.409 s and 42.036 s per worker, divided by three). The workers continued playing. Actual early exits and queue imbalance could cost more. The two-worker historical run lacks direct point timestamps and uses interpolation between 240-VI markers for these prefixes.

At four matches per candidate the same sample implies 57.57 h. The two-worker fallback takes about 18.31 h per 1,600 matches. Match duration dominates uncertainty. This subset averaged 18,906 VIs compared with 23,747 across all 16 archived gated MM-3 conditions. Scaling the latter at 583.9 VI/s gives 18.08 h per 1,600 matches. The estimate excludes population selection, generation barriers, fresh process launches, restarts after guard stops and changes in rally duration caused by a new controller.

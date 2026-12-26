# MM-2 · Live results and comparison

The controller returned **41 of 43** incoming balls in ten live points. The matched validation result was **14 of 16**, one fewer than the existing vision heuristic. The evidence supports a working aggressive front-player option. It does not establish a return-rate advantage over the heuristic.

[Launch and reproduction](README.md) · [Development table](results/paired/T-summary.csv) · [Validation table](results/paired/V-summary.csv) · [Individual trials](results/paired/)

## Live deployment

The [terminal transcript](results/live.txt) covers a bounded ten-point session at normal speed with the optional projection audit. The script navigated the menus and served the first five points. It left the subsequent service to the opponents. All return bursts came from the image-only rule. The referee counted a live landing or an opposing reply as a valid return. A point-ending event after contact counts as a fault.

| Segment | Returns | Other observations |
|---|---:|---|
| Guest serving, points 1–5 | 31 / 32 | One fault, two outgoing starts |
| Opponent serving, points 6–10 | 10 / 11 | One miss with no swing, one outgoing start |
| Total | 41 / 43 | 38 front-triggered and 8 back-triggered bursts |

The fourth point alone contributed 20 valid returns and one fault. On point nine a front burst was followed by a back burst on the same incoming ball. Of 46 starts, three occurred while the ball was outgoing. Tracking interruptions canceled 26 bursts before all 24 samples had been sent. These counts include cancellations after contact. The contact outcome alone cannot tell us if a canceled burst would have improved with the remaining samples.

The stream completed 10,022 consecutive VIs with 9,774 checked polls. A-button transitions are exempt from the neutral-button poll check. Throughput was 59.94 VI/s. Across 8,383 setup and rally frames, mean processing time from the vision call through input submission was 0.430 ms and the maximum was 4.63 ms. Mean source-to-input time was 17.56 ms including the one-field handoff. These timings exclude display scanout and subsequent game physics. Both players had an output on 97.2% of setup and rally images. Ball availability across that interval was 70.3%, including pre-toss waits.

In live play alone (phase 9), 5,744 of 6,494 in-view references had a ball estimate (88.5%). Mean accepted error was 0.374 px with zero errors above 5 px. The other 750 references had no estimate. Opponent serves often start with a small or absent ball. The independent M3 camera projection uses the calibrated memory VI two fields before the image source VI. No projected coordinates enter the tracker. There is no independently calibrated live player reference. Player center accuracy comes from the archived annotations below.

These results describe a single guest match. Repeated returns in long rallies are correlated. This session cannot establish an expected win rate or superiority over another controller. The live controller runs throughout phase 9, whereas checkpoint episodes begin with an incoming ball partway through its flight.

## Matched checkpoint comparison

Each method ran from the same resets with both trackers active on every image. The original fixed rule starts the 12-VI waveform at +60. The existing vision rule uses that waveform once, when valid downward motion reaches 58% of image height. The other two methods use identical proximity and cooldown logic with different waveforms. The existing sparse referee stops at a valid return, fault, miss or timeout. All short and previously unsuccessful cases are included.

| Controller | T1–T4 returns | V1–V2 returns | Total | Contacts front / back | Faults | Outgoing starts / all starts |
|---|---:|---:|---:|---:|---:|---:|
| Fixed delay and swing | 12/32 | 7/16 | 19/48 | 0 / 26 | 7 | 0 / 40 |
| Vision heuristic and fixed swing | 24/32 | 15/16 | 39/48 | 0 / 42 | 3 | 0 / 43 |
| Proximity and fixed swing | 22/32 | 13/16 | 35/48 | 33 / 6 | 4 | 2 / 58 |
| Proximity and MM-0 sine | 25/32 | 14/16 | 39/48 | 39 / 5 | 5 | 2 / 49 |

The first two methods can start only once. The aggressive controller made contact on 44 cases and never triggered on the remaining four. On development data the aggressive controller and heuristic both succeeded on 21 cases, only the aggressive controller succeeded on four, only the heuristic on three and neither on four. On validation both returned 14. V1R-20 was a back-triggered fault at +22 while the heuristic returned at +31. V2R-20 ended in ten VIs and neither controller returned it. Development and validation are existing benchmarks, with only two validation boots. No fresh generalization claim follows from pooling them.

**False starts** count triggers when the teammate side already had the last hit. The first development pass without the growth check had 10 such starts among 41 and 25 returns. The final rule requires the last three diameters to average at least 0.05 px larger than the first three of seven consecutive measurements. This reduced outgoing starts to 2/34 in development with 25 returns. Settings stayed fixed through validation, where there were 0/15 outgoing starts. The [initial run](results/without-growth/) used a shorter reference history, so some early shots lack projection checks. The final comparison retained prefix references across the restore.

Across all 49 aggressive starts, all had measured positions within 5 px of the projected ball. Two additional incoming starts had no contact within 33 VIs (24 samples plus nine VIs of allowance). That diagnostic window cannot establish which burst caused a contact. Five development cases had multiple starts. Eighteen bursts were canceled on visual interruption across both splits. Stopping on loss can truncate an otherwise useful command.

The original fixed and heuristic start delays and outcomes matched the archived records for all 48 cases. A second development run reproduced trigger timing, roles, contacts, tracking counts and outcomes on all 128 trials. The 192-trial final suite ran in 101.73 s including boots, prefix reconstruction and restores, or 1.89 trials/s. In uncapped gameplay the aggressive configuration averaged 131 VI/s per worker on T and 175 on V, with mean tracking plus decision time of 0.316 and 0.257 ms respectively. Concurrency dropped from four workers toward two during validation, so rates are load-dependent. The separate CPU-only replay of 3,692 frames averaged 0.203 ms for both trackers and relative features, P95 0.297 ms.

## Automatic initialization and localization

The same scene code processed the 16 original M7 rallies from four boots. It saw no manual seeds and read only ordered RGB and identifiers. Both friendly players and the ball initialized at zero-based index 2 in every clip. Against the previous MM-1 manual starts at index 14, mean midpoint errors were 0.685 px front and 0.686 px back across all 32 checks. These early comparisons test initialization independently of the later sparse annotations.

| Quantity | Scored / eligible | Mean error | RMS | P95 |
|---|---:|---:|---:|---:|
| Ball, px | 3,539 / 3,664 | 0.505 | 0.592 | 1.041 |
| Player midpoint, px | 158 / 160 | 0.775 | 0.902 | 1.885 |
| Head, px | 158 / 160 | 0.860 | 0.988 | 1.802 |
| Torso, px | 158 / 160 | 1.434 | 1.639 | 2.710 |
| Apparent head height, % | 158 / 160 | 6.64 | 8.58 | 18.49 |
| Player minus ball vector, px | 147 / 160 | 0.904 | 1.057 | 2.101 |
| Proximity, head heights | 147 / 160 | 0.323 | 0.464 | 0.850 |

[Accuracy data](results/accuracy.csv) use M7 target frames for the ball and independent MM-1 landmark annotations for the two Miis. The player midpoint is halfway between head and shirt. All 158 emitted annotated midpoints were within 5 px and closer to the intended player than the teammate. Short switches between labels cannot be ruled out. The two omissions were one per role. Both roles had an output on 97.29% of all 3,692 images including startup. Relative quantities also abstain on verified ball predictions. The four-sample closing rate was checked with a known-speed synthetic input and a history interruption. Sparse player annotations do not establish per-frame velocity accuracy.

Player identification assumes the configured green shirts, dark hair and measurable depth difference. Camera pans, dives and zoom affect image-space speed and apparent size. A shrinking ball can still move closer to a player in projection, and short-term scale noise can mimic growth. The same virtual remote may trigger either teammate. A role named in the terminal identifies which measurement triggered the motion. The game chooses the hitter.

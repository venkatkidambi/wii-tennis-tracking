# MM-3 measurements

[Protocol and commands](README.md) · [Tables](results/)

**The input schedule changed the result.** Periodic pulse won four of four openings, versus zero for periodic fixed. Under the MM-2 proximity rule, triangle won four of four and the other three methods each won three. The largest visible motions did not reliably identify the winning method.

## Independent landmark and speed checks

On 3,692 archived 640×456 images from all 16 M7 clips, the front and back hands were localized on 2,489 (67.4%) and 2,437 (66.0%) images respectively. Three consecutive samples supported velocity on 2,063 (55.9%) and 1,996 (54.1%). The visual rule registered 30 front and 44 back events. No frame with two accepted estimates placed them within 3 px of each other. That check cannot exclude identity mistakes.

I marked the center of the green glove holding the racket directly on the original RGB images, without registration outputs. The [first 30 images](labels.csv) informed refinement of the merged-shirt check. I marked [14 more images](checks.csv) separately after freezing the tracker, before inspecting their predictions. Both sets are from the same development archive. Errors in pixels are conditional on an estimate.

| Set | Role | Measured / marked | Mean | RMS | P95 |
|---|---|---:|---:|---:|---:|
| Development | Front | 19/24 | 1.21 | 1.32 | 2.65 |
| Development | Back | 19/24 | 0.92 | 1.04 | 2.06 |
| Additional | Front | 9/13 | 1.50 | 1.62 | 2.49 |
| Additional | Back | 12/14 | 0.97 | 1.07 | 1.78 |

All 59 accepted centers were within 3 px. All 13 uncertain or hidden examples were rejected. The shortfall was mostly grip/shirt overlap and animation changes. Blank marks indicate a single observer could not confidently label the grip. They do not establish complete occlusion.

For six short paths from A1, A3 and D4 I also marked [hand, shirt center and head height](motion_marks.csv) two frames apart. On [14 of 19 intervals](results/landmarks/velocity.csv), absolute speed error averaged 1.35 H/s, RMS 1.85 and maximum 4.30. H denotes apparent head height. The A1 serve reached 45.60 H/s versus 49.89 manually, then missed two intervals above 20 H/s. One-pixel annotation noise over 33 ms is material. Several landmarks overlap the position sets. These small checks support visible displacement measurement with appreciable speed uncertainty and missing fast motions.

## Incoming shots

All methods faced the same 32 T1–T4 checkpoints, both service sides, including short and unreturnable cases. [Outcomes](results/checkpoints/outcomes.csv) are the original valid-return verdict. [Motion](results/checkpoints/motion.csv) pools both teammates. P95 speed uses H/s and P95 excursion uses H. Event frequencies are per player-second of scored play.

| Timing | Command | Returns | Contacts | Grip coverage | P95 speed | P95 excursion | Swing Hz | Near Hz |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| None | Neutral | 0 | 0 | 49.8% | 1.34 | 0.10 | 0 | 0 |
| Immediate | Fixed | 9 | 11 | 62.8% | 7.16 | 0.50 | 0.249 | 0.125 |
| Immediate | Sine | 22 | 27 | 65.2% | 10.14 | 0.70 | 0.572 | 0.232 |
| Immediate | Triangle | 22 | 27 | 64.8% | 10.57 | 0.69 | 0.591 | 0.233 |
| Immediate | Pulse | 22 | 26 | 65.7% | 9.80 | 0.61 | 0.515 | 0.195 |
| Proximity | Fixed | 22 | 24 | 63.7% | 8.18 | 0.50 | 0.406 | 0.270 |
| Proximity | Sine (MM-2) | 25 | 29 | 59.1% | 9.80 | 0.58 | 0.439 | 0.314 |
| Proximity | Triangle | 26 | 29 | 58.8% | 9.29 | 0.52 | 0.423 | 0.282 |
| Proximity | Pulse | 24 | 28 | 57.1% | 9.65 | 0.56 | 0.455 | 0.267 |

The [paired comparison](results/checkpoints/contrasts.csv) uses the first 40 VIs, truncating both at the earlier verdict. Immediate sine, triangle and pulse increased mean speed by 2.21, 2.17 and 1.99 H/s versus fixed. All four boot means were positive for each shape. Excursion increased by 0.127, 0.124 and 0.111 H. This comparison has joint measurements for 34–36% of player-frames and 30 of 32 cases. The AI can react differently after the first input and trial lengths differ.

Under the same proximity rule the corresponding changes were −0.013, −0.041 and +0.122 H/s. Each range of boot means included both signs. Excursion changed by +0.013, +0.010 and +0.013 H. About 37% of player-frames contributed, across 29 cases. Relative to proximity fixed, sine gained five returns and lost two, triangle gained five and lost one, pulse gained three and lost one. The matched evidence for a large extra visible effect under proximity control is weak.

The four immediate active arms showed 61, 61, 61 and 62 player swing-animation intervals despite 18, 32, 33 and 29 visual events. The four gated arms all showed 58 intervals. Neither remote frequency nor visible event counts directly measure the number of recognized commands. No neutral trial showed a swing event or a paired swing animation.

### Duration control

[Equal-duration results](results/duration/contrasts.csv) use the same 32 starts and pairing rule. Matching planned sample counts does not equalize physical acceleration or guarantee the entire command ran.

| Samples | Fixed returns | Sine | Triangle | Pulse | Δ speed vs fixed, sine / triangle / pulse (H/s) |
|---|---:|---:|---:|---:|---:|
| 12 | 9 | 18 | 18 | 10 | +0.84 / +0.84 / +0.36 |
| 24 | 19 | 22 | 22 | 22 | +0.26 / +0.17 / +1.10 |

Two consecutive fixed commands raised the return count by ten without changing waveform family. The 24-sample controls each gained four returns and lost one versus double fixed. The 12-sample sine and triangle each gained nine without losing a fixed success. All four boot means were positive for 12-sample speed differences. The 24-sample differences varied in sign between boots and only about 30% of player-frames were jointly measurable. The apparent advantage of the long bursts over one fixed command therefore depends substantially on how long input is applied.

## Complete matches

The same four R openings were replayed for every arm. Each cell gives the friendly team's wins over the total played. P95 speed and excursion, coverage, visual swings and near-ball event rates are pooled over both players, with time measured in-game. The opening column gives wins (W) or losses (L) from T1 through T4. [Individual outcomes](results/matches/details.csv) and [point durations](results/matches/points.csv) allow inspection of repeat deuce and long rallies.

| Timing | Command | Points | Games | Matches | Openings | Grip % | P95 H/s | P95 H | Swing Hz | Near Hz |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|
| Proximity | Fixed | 49/100 | 6/11 | 3/4 | WLWW | 57.0 | 6.47 | 0.45 | 0.200 | 0.106 |
| Proximity | Sine (MM-2) | 34/59 | 6/11 | 3/4 | WWWL | 56.5 | 6.50 | 0.46 | 0.240 | 0.084 |
| Proximity | Triangle | 35/58 | 8/12 | 4/4 | WWWW | 55.3 | 6.32 | 0.44 | 0.216 | 0.091 |
| Proximity | Pulse | 27/56 | 6/11 | 3/4 | WWLW | 54.1 | 6.58 | 0.45 | 0.227 | 0.106 |
| 45 VI | Fixed | 5/38 | 0/8 | 0/4 | LLLL | 69.5 | 7.16 | 0.48 | 0.354 | 0.070 |
| 45 VI | Sine | 25/63 | 3/10 | 1/4 | WLLL | 57.8 | 21.06 | 1.12 | 0.873 | 0.084 |
| 45 VI | Triangle | 29/66 | 5/11 | 2/4 | WWLL | 59.0 | 33.38 | 1.17 | 0.926 | 0.068 |
| 45 VI | Pulse | 36/65 | 8/12 | 4/4 | WWWW | 56.1 | 15.36 | 0.99 | 0.860 | 0.089 |

With [45-VI repetition](results/periodic/details.csv), all three long bursts produced more visible motion than fixed. The fraction of **all** player-frames with measured speed ≥8 H/s rose from 1.81% to 4.35%, 4.51% and 3.80% respectively, even counting missing estimates in the denominator. Velocity coverage fell from 57.9% to 39.8–41.8%. A fast tail can include changes in registration and body pose, and these live images have no manual labels. There is no independent calibration of physical racket speed.

Under proximity control the same fast-frame fractions were 1.41%, 1.53%, 1.50% and 1.50%. Triangle won all four matches with the lowest P95 speed. Relative to proximity fixed it flipped only T2. Periodic pulse flipped all four versus periodic fixed, despite less visible motion than periodic triangle. The long-burst effect includes different duty cycles. Full matches did not include double fixed as a separate arm.

Rally length matters. The longest proximity pulse point lasted 17,001 scored VIs, about 284 seconds. Pooled proximity visual rates for fixed, sine, triangle and pulse were 0.200, 0.240, 0.216 and 0.227 events per player-second. Giving each point equal weight changes them to 0.191, 0.198, 0.205 and 0.192. Every proximity match lost the second game. Service order, opponent behavior and the particular opening are substantial constraints on interpretation.

### Outcome validation

Four [discovery probes](results/probe/) gave 50 points with no discrepancy between observable point changes and the last-hitter/bounce rule. The probe retained changing bytes only. Only two probes retained the separate winner and completed-game fields. The first exploratory proximity run then exposed a return from advantage to deuce. It was stopped and excluded. The evaluator was corrected and the entire comparison restarted.

In the final 32 matches, the score transitions, winner byte, game count and reconstructed outcomes agreed for **505 points, 86 games and 32 matches**, including 26 cancellations of advantage. Four of 273 proximity points disagreed with the secondary bounce rule. Each was a friendly last hitter with two bounces and an opposing score. They were T1 sine point 9, T3 triangle point 7, T4 triangle point 5 and T4 fixed point 28. No specific fault mechanism is established. All 232 periodic points passed both checks. The same four distinct state hashes were verified across all eight methods.

### How well do the visual events measure animation?

[Proximity matches](results/matches/motion.csv) contributed 269,258 scored frames. Combined grip coverage was 55.5%, with speed available for 49.8% of player-frames. Of 2,002 visual events, 1,750 (87.4%) paired with a swing animation on the same player. The corresponding 11/12 animation total was 3,994. Among 1,996 visual events in points lasting at least 120 VIs, 1,744 paired at the calibrated alignment and 127 after a circular shift by 60 VIs. The shift tests timing specificity under repeated play. A single shift cannot establish a formal null distribution.

| Role | Grip coverage | Valid speed | Visual swings paired | Complete animation intervals detected | Near events paired | Contacts detected |
|---|---:|---:|---:|---:|---:|---:|
| Front | 57.2% | 52.9% | 1,546/1,577 | 1,507/1,796 | 393/801 | 393/845 |
| Back | 53.7% | 46.7% | 204/425 | 185/1,784 | 30/82 | 30/834 |

The back player is a major blind spot. Only 38.7% of samples in complete back swing windows had speed estimates compared with 59.0% for the front. Joint speed and excursion thresholds were reached in 185 back windows and 1,508 front windows. This places much of the shortfall before the refractory rule. Hand visibility, torso estimation and projected movement all matter. The small label set cannot apportion the errors among them.

For near-ball events, 423 of 883 paired with a same-player 8/9 contact interval, covering 423 of 1,679 contacts. The long-point control yielded 423 aligned versus four shifted pairs. A projected near-ball swing can be a miss or the other teammate can hit. Only actual score transitions count as competitive outcomes.

### Frequent input breaks the onset proxy

In the [periodic controls](results/periodic/motion.csv), codes 11/12 were present for 91.1% of aligned player-frames with fixed and 98.7–98.9% with long bursts. Proximity occupancy was only 33.1–34.8%. The occupancy denominator excludes the first three images per segment that lack a corresponding telemetry row. Adjacent commands can merge into one long interval.

Only 113 of 1,886 periodic visual events paired to distinct onsets. On longer points the shifted control matched **more** events than the true alignment (338 vs 108). Although 1,858 of 1,886 events fell within an active interval, that is expected for almost continuous occupancy. Thus the periodic visual frequency describes repeated image motion. It cannot be treated as a validated count of recognized swings. Near-ball events paired to 59 of 336 contacts (59/180 visual events).

## Repeatability and cost

The original vision checksums and MM-2 tests passed. On A1 all baseline MM-2 outputs, poses and relative measurements matched with hand tracking enabled. Two full archived replays matched exactly on the 7,384 player rows after excluding timing. The SHA-256 of the CSV including its header after removing columns 6 and 7 is `7051499cbfddff9ea1ee885f8b2bcfae2d1895f6754e4f5f19bdde119277d4e2`.

The 296 primary checkpoint trials included eight fixed/MM-2 repeats. Every repeated numerical trace at logged precision, trigger, contact, return verdict and duration matched. Against prior experiments, all 352 comparable unique outcomes, 34,752 player-frame animation masks and 78 MM-2 trigger times/roles (including repeats) matched. The two proximity variants for triangle and pulse have no prior reference. Complete matches share hash-checked starting bytes across arms. They were not run twice per arm, so this does not establish full-match determinism.

Four visible native ARM64 Metal workers ran concurrently in each emulator batch. Times below are mean / P95 wall-clock microseconds per RGB image. The hands column includes both registrations and causal motion features. Total perception includes the ball and both Mii poses, excluding rendering, controller calls and logging. Image counts and latencies exclude deliberate repeats. Wall seconds include process startup, resets, non-playing phases, deliberate repeats and shutdown.

| Batch | Images | Hands µs | Total perception µs | Wall s | Throughput |
|---|---:|---:|---:|---:|---:|
| Archive, one process | 3,692 | 130 / 175 | 352 / 490 | — | — |
| Main checkpoints | 17,262 | 181 / 288 | 504 / 784 | 104.2 | 2.84 trials/s |
| Duration | 7,656 | 178 / 276 | 497 / 808 | 67.0 | 1.91 trials/s |
| Proximity matches | 269,258 | 227 / 339 | 655 / 878 | 933.5 | 407 VI/s aggregate |
| Periodic matches | 69,007 | 179 / 325 | 574 / 920 | 423.1 | 385 VI/s aggregate |

The main checkpoint and proximity batches used the built-in display. Duration and periodic used Sidecar. Per-worker active checkpoint throughput, summing emulated VIs and dividing by summed trial time, was 131.9 versus 126.6 VI/s respectively. Commands and power conditions differed. The comparison cannot isolate a Sidecar effect. During the proximity matches a temporary system slowdown reduced one measured point-to-point interval to 35 VI/s before recovering to about 115. Timing includes this interruption. The cause was not established. No emulated-frame skips passed the continuity checks. The source VI for an image is one earlier than its input submission VI.

## Recommendation

Use **per-player P95 torso-relative speed together with P95 short-window excursion** on the same observation windows. Also show the fraction of jointly valid samples and per-player time coverage. Use point-balanced estimates as a sensitivity check against long volleys. Keep front swing events per player-second and near-ball activity as secondary diagnostics. Withhold a combined event objective until the back player’s hand is observable more reliably. Ranking by raw event counts rewards longer play, and ranking by peaks alone can reward tracking noise or visibility loss.

Keep competitive outcomes separate. Record matched point, game and match wins with the same scripted service and openings. Use animation codes and score counters only offline for evaluation. Four development openings give little independent evidence of a ranking, and frames, points and games within a match are correlated. These results apply to this game revision, guest route, outfits, rendering mode and camera. Fresh opponents and openings are needed to assess generalization.

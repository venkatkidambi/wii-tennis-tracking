# RL-2 validation · 2026-12-21

Native ARM64 M3 Pro, Felk's Dolphin with Metal, embedded Python 3.14.4 and unchanged RL-1 vision. See the [commands and API](README.md) and [per-episode results](results/).

## Library and protocol

Four independent game boots generated eight source attempts. Training uses A and B, held-out evaluation uses C and D. Both serve schedules from a boot always stay together. No policies were trained. The referee and sweep procedure were fixed before held-out scoring. [Manifest](results/manifest.json) includes all attempts. B-20 had no qualifying incoming crossing within the scan and could not form an episode. Eleven distinct snapshots including the four tosses occupy 314 MiB locally.

The suffix is the wait **before serving** during generation. Sweep delays count waits from the **incoming decision**, with zero for swinging immediately. For each checkpoint the no-swing control determined length L. Every integer start from 0 through L−1 was tried once. Each VI is approximately 16.68 ms. Counts below exclude controls and repeat trials.

| Split | Key | First VI | L | +1 | Miss | Failed contact | Successful starts, inclusive |
|---|---|---:|---:|---:|---:|---:|---|
| Train | A-17 | 3461 | 85 | 26 | 37 | 22 | 5–20, 58–67 |
| Train | A-20 | 3438 | 10 | 0 | 10 | 0 | None |
| Train | B-17 | 3457 | 78 | 31 | 34 | 13 | 0–18, 52–63 |
| Held | C-17 | 3464 | 102 | 37 | 38 | 27 | 14–37, 77–89 |
| Held | C-20 | 3440 | 10 | 0 | 10 | 0 | None |
| Held | D-17 | 3458 | 79 | 24 | 43 | 12 | 10–19, 50–63 |
| Held | D-20 | 3436 | 4 | 0 | 4 | 0 | None |

**Four of seven checkpoints were returnable.** [Train](results/train/summary.txt) had 57/173 successful starts (32.9%) and [held](results/held/summary.txt) had 61/195 (31.3%). The pooled 118/368 (32.1%) describes the grid, which weights longer trajectories more. The seven no-swing controls all failed.

The early windows corresponded to 69 front-player contacts (`0x91C21880`, Z 5.64–68.07, 5–10 VIs after issue) and the late windows to 49 back-player contacts (`0x91C3C600`, Z 123.11–163.78, 7–12 VIs after issue). The high C-17 lob first bounced after 44 VIs without input, compared with 29–32 for the other returnable shots. The three wide −20 cases started at X below −70 and ended after only 4–10 VIs. They were unreturnable from these saves with this waveform. Starting earlier or changing the input could give a different outcome.

## Evidence for the referee

Read-only probes around the validated ball at `0x9213AC30` found three useful u32 fields for this revision. The value at `0x9213AC14` changes with racket ownership. `0x9213AC04` counts bounces or collisions and resets on contact. `0x92140D50` switches from 9 in live play to 10 at a point-ending event. These are empirical interpretations. [Judge](judge.py) compares identities dynamically. It never needs fixed player IDs, positions, velocities, pixels or vision estimates.

* The [development probe](results/probe.csv.gz) continued seven A-17 schedules for 175 VIs after reset. The two successful returns at delays 14 and 64 were confirmed at ages 62 and 145. Opponent reversals followed at 86 and 162. Each of five failures showed the result graphic two VIs after the game phase changed. The no-swing back-wall reversal never switched ownership. A B-17 swing at delay 72 changed hitter and reversed Z at age 77, then phase 10 at age 78 and a graphic at 80 confirmed a failed contact.
* [Sweep verification](report.py) independently checks for the M7.3 result cue, at least 75 RGB pixels with R ≥ 200, G ≤ 80 and B ≤ 80. A result in the four quarantined post-terminal frames indicates failure here. Without that cue, a positive requires a near-side Z reversal before the wall and then a far-side low Y minimum or opposing reversal. This check uses the episode boundary to place the cue window. A separate replay of the actual referee checks each logged reward, action sample, reason, frame ID and VI.
* The graphic first appeared at terminal +2 VIs on **257/257 unique failures** including controls. All 118 unique successes had the required motion with no immediate graphic. There were zero disagreements on 375 distinct schedules, including 199 held-out schedules. The comparison measures agreement with a proxy. Timings from the same shot are correlated.
* The [open-loop test](results/extended.txt) replayed 42 schedules in a different process for a fixed 210 VIs after reset, without calling the referee. All 42 matched observation hashes through their original terminal. An independent test using only the first opponent reversal before a wall or the first point graphic agreed on 40/42. Eight successes had opponent replies and 32 failures had a result first. Two positives had a graphic first. The raw differences remain in the report.

### Visual adjudication

The five linked stills remain local. Their [SHA-256 checksums](results/calls/SHA256SUMS) identify the original evidence.

The two exceptions had a far-side landing followed by a result 41 or 39 VIs later. Reviewed independently of the referee, the game's own **2nd Bounce** marker on the far side confirms that both were successful returns with no reply. The original reply test conflated a missed reply with a failed return. No reward rule or sweep label was changed. This was a post-hoc check of those two cases and three controls. All 2,321 numerical rows from the additional B-17 and A-20 capture matched the earlier open-loop evidence.

| Direct Metal callback at cue +12 | On-screen result | Return reward |
|---|---|---:|
| [B-17 immediate swing](results/calls/B-17_0_91.png) | Far side, 2nd Bounce | +1 |
| [B-17 delay 14](results/calls/B-17_14_112.png) | Far side, 2nd Bounce | +1 |
| [B-17 wait](results/calls/B-17_-1_92.png) | Near side, 2nd Bounce | −1 |
| [B-17 delay 64](results/calls/B-17_64_154.png) | Outgoing shot, Out | −1 |
| [A-20 wait](results/calls/A-20_-1_24.png) | Incoming shot, Out. No return | −1 |

## Reset, replay and performance

[Combined results](results/summary.txt) cover 404 episodes including 29 deliberate repeats. All 404 resets had the same first-observation digest within a key. All 29 repeats matched the original observation stream hash, full numeric event trace, terminal VI, reward and reason. The SHA-256 stream includes frame ID, XFB tick, source and delivery VI, the 12 float32 components and tracker output type at every VI, including intermediate swing samples. Episode counters and wall time are excluded. This tests observation replay and does not assert bit-identical RGB.

* 36,926 active VIs passed continuity and action checks. Episodes lasted 4–169 VIs. The terminal VI cut 62 swings short. All nonterminal rewards were zero. Every success used the live-landing branch. No natural timeout or immediate opponent volley occurred. Synthetic checks exercise the early reply and uncommanded-contact branches.
* The first experimental cross-boot restore rejected a stale discarded timestamp. The fix is confined to [the RL-2 adapter](stream.py). Both sweeps then passed without retries, with alignment waits of 0–98 VIs and an offset of +1 for hidden prefix IDs. The cached prefix held 126–154 images (105–129 MiB).
* The guard test rejected invalid actions, a second swing and steps outside play. It checked a full 12-VI pulse, a forced three-VI timeout for −1, then a clean reset and +1 at VI 3523. The demo returned −1 after 85 VIs with no swing and +1 after 62 VIs with delay 14. Both RL-0 reports, RL-1 native tests and archived report, and frozen source checks passed.

| Wall time metric | Train | Held | Pooled |
|---|---:|---:|---:|
| Successful resets | 189/189 | 215/215 | 404/404 |
| Mean first reset per key, ms | 1,976.77 | 1,920.85 | 1,944.81 |
| Mean cached reset, ms | 270.59 | 267.83 | 269.12 |
| All reset median / P95, ms | 251.00 / 464.43 | 245.96 / 486.49 | 247.84 / 485.23 |
| Episodes/s with resets | 0.975 | 0.899 | 0.933 |
| Episodes/s with cached resets | 0.997 | 0.918 | 0.954 |
| Active VI/s | 118.12 | 118.10 | 118.11 |
| Peak process RSS, MiB | 1,270.09 | 1,194.80 | 1,270.09 |

Timing includes the referee, RL-1, per-VI hashing and in-memory event collection. The first reset per key includes decompression, verification and reconstruction. The pooled rates divide total counts by total wall time. P95 uses nearest rank. Throughput excludes guest startup, four extra evidence frames per trial and CSV writes. Including these, the [scripting log spans](results/session.csv) total 505.028 s, or 0.800 episodes/s. Peak RSS includes Dolphin and the harness. It does not isolate GPU memory.

## Scope

The seven shots share one guest route, service side, game revision and two serve schedules. The held split tests separate boots. Adjacent delays are strongly correlated and these results provide limited evidence for different courts, opponents, camera changes, volleys or unusual point endings. The RGB cue identifies a result screen, without reading the score or winner. The reference is an empirical cross-check of a legal return. Expanding the distribution requires new boots and validation, especially for winning shots with no opponent reply.

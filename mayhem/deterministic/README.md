# Deterministic swing experiments

These are optional, isolated experiments. The default BF controller, frozen vision, emulator build and earlier careers are unchanged. No training, random actions, image dumps or keyboard automation. Only the existing MM-2 RGB scene reaches [Response](motion.py). The point clock selects the menu, serve and rally routines. The referee reads ball possession, animation flags, point counters and skill only to evaluate them.

## Live progression

The **fifth-approach rotation** earned the most skill per wall minute in this test. I would keep it as an experimental option alongside standard diagonal. Its advantage hasn't been established on matched long rallies. All four controllers kept the existing DIC fast serve and MM-2 trigger.

Each row is one sequential batch of three new profiles playing two matches apiece at uncapped speed. Each started against Matt (49) and Miyu (63). Gameplay draws and later opponents differed. The first two rows are the original live comparison. The last two are exploratory.

| Return policy | Skill per Mii/min | Wall seconds | Final Fern / Leaf / Moss | Matches | Games | Points | 2–0 matches | 4–0 games | Live median / P95 s |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| Standard diagonal | 59.6 | 206.5 | 217 / 199 / 199 | 6/6 | 12/17 | 63/103 | 1 | 4 | 2.37 / 34.58 |
| Rotate from approach five | **91.6** | 123.3 | 195 / 175 / 195 | 6/6 | 12/15 | 59/95 | 3 | 1 | 2.65 / 11.96 |
| 10 m/s recentering | 49.1 | 200.4 | 208 / 186 / 98 | 5/6 | 10/14 | 58/101 | 3 | 1 | 2.55 / 16.38 |
| Rapid first, then diagonal | 64.0 | 158.3 | 150 / 151 / 206 | 4/6 | 10/18 | 54/103 | 0 | 3 | 2.49 / 25.31 |

* **Rate versus consistency.** Rotation gained 565 skill versus 615 for standard, in 40% less time. The apparent speedup was 54% using whole-batch wall time, 25% using pooled individual time to final score. Standard had one 99-second rally. Rotation's longest lasted 22 seconds. Its switch fired in only six of 95 points, winning two. Leaf won both matches 2–0 without ever reaching the switch. The different draws and slowest worker matter. These early-skill, single-batch results cannot isolate the effect of rotation or establish sustained high-skill performance.
* **Serve and receive.** [All 248 DIC serves](results/live-points.csv) were fast (7.47239–7.47296 units/field), with 63 unreturned. The best observed reception score was 23/39 at 10 m/s versus 15/39 for standard. But that setting won just 35/62 on our serve and had a 154-second rally. The hybrid won only 7/31 receiving points. See [full counters](results/live.csv).
* **Practical limit.** Nine of 64 games finished 4–0 in our favor. Zero of 24 matches were perfect. The next useful test is to replay identical long-rally starts for the two diagonal variants, especially those that actually reach the switch. Changes to serving or an unconditional rollout of the rotation are not supported by this evidence.

## Design

* **Hybrid.** Start each point with 0–5 X-flipped Rapid approaches, then use the original native diagonal. Count the first visual gate of a point as approach one. A new approach begins after more than 60 fields since the previous qualifying field. A gate interruption sends neutral immediately and restarts pulse phase. An approach can cover several gates. It is not a recognized swing or a counted opponent hit.
* **Serve.** Keep the original toss and the original DIC Apex as the reference. Test dispatch targets 29–33 fields after the A press with an image forecast requirement. Cross those five targets with the 13-sample original waveform, X inversion, Y inversion, eight active samples and five neutral samples, and 75% amplitude. Use both service sides on T1 and T2. Observe until the opponent hits or the score changes. A winning point without an intervening opponent touch counts as unreturned. No launch by 51 fields after dispatch is recorded separately. Fast means the original three-interval displacement exceeds 6 game units per field.
* **Native swing.** Screen a 4 × 3 grid of initial XY signs (++ / −+ / −− / +−) and hold duration (1–3 emulated fields per direction), then vary one parameter at a time from ++, one field, Z=0, distance 1 m, speed and return speed 40 m/s, angle 90°. Test Z=±0.5 with the 3D target normalized, angles 45°/135° and return speeds 10/25 m/s. Both signs reverse together, including Z. The two distinct non-reference settings with the most valid openings advance, breaking ties by receptions, fewer faults, then design order. Native speed is a Dolphin parameter. The original Rapid uses direct 32 m/s² pulses per axis. Native neutral releases the target and the simulator can keep moving for several polls.
* **Rally changes.** Preserve standard diagonal until approach three. Then mirror X, reverse initial phase, or rotate the starting sign pair around the four diagonals on successive approaches. Also test that rotation starting at approach five. Pulses continue on every eligible field.

The 12 opening starts are a subset of 27 development starts from Fern, Leaf, T1 and T2. Full-point results rank settings by (wins − losses) / live emulated minutes. A point still alive at 18,000 fields contributes time and zero net points. Three native or hybrid families each advance their best alternative plus the unchanged diagonal. The highest ranked challenger among them with at least the reference win count and no timeouts gets the live comparison. This choice precedes the separate-boot comparison on Moss, T3 and T4. These historical sources were used by earlier projects. Their separation applies to this selection only. T2R-20 was already scored at restore and is excluded throughout. Keep other short, no-trigger and unsuccessful cases.

For live progression, run the same three isolated profile identities from zero under each condition. Skill is the displayed level verified against each private save. The primary rate is total skill gain divided by three times cohort wall minutes, including startup, stagger, menus, saves and waiting for the last worker. Point durations are live play only. A 4–0 game means four straight points, while a perfect match takes eight points in two games.

## Reproduce

Run from the repository root on the configured ARM64 Mac with connected Sidecar, the existing MM-4 Metal build, private game, BF reception states and T1–T4 local toss libraries. Use fresh output directories. No additional packages. The controller tests use synthetic vision gates.

```sh
rtk proxy python3.14 -B -m mayhem.deterministic.test
out=build/det-repeat
for stage in screen serve dev check; do
  workers=3
  if [ "$stage" = serve ]; then workers=2; fi
  rtk proxy python3.14 -B -u -m mayhem.deterministic.run "$stage" "$out/$stage" -n "$workers" || break
  rtk proxy python3.14 -B -m mayhem.deterministic.analysis "$stage" "$out/$stage" || break
done
rtk proxy python3.14 -B -m mayhem.deterministic.evidence "$out"
```

The analyzer checks the stored selections on rerun. Raw checkpoint logs remain under the chosen output parent. After an interrupted stage, use a new destination and append `--resume OLD_DIR` to the launcher, then give both directories to the stage analyzer. The evidence exporter expects a single completed directory per stage.

### Fresh careers

The original diagonal is `d0x1`. The development selection is `cycle5`. Use unique new directories directly under `build/bf`. Each command starts three visible workers and Terminal, creating private Fern, Leaf and Moss saves. Run the cohorts sequentially under the same power and display conditions. The launcher refuses to overwrite a career. Each profile plays its rematch from its own saved skill.

```sh
rtk proxy shasum -a 256 -c mayhem/deterministic/results/controller.sha256
rtk proxy python3.14 -B -u -m mayhem.deterministic.run match build/bf/standard-repeat -n 3 --arm d0x1 --matches 2
rtk proxy python3.14 -B -u -m mayhem.deterministic.run match build/bf/rotation-repeat -n 3 --arm cycle5 --matches 2
rtk proxy python3.14 -B -m mayhem.deterministic.league_report build/bf/standard-repeat build/bf/rotation-repeat
```

The summary scripts write compact CSVs in `mayhem/deterministic/results`. If you need to retain the exact first-run summaries, copy that directory before a new timed run. Raw results are never overwritten. The archived Rapid comparisons come from `mayhem/bf/results/native/{main,resumed,final}`. The fresh diagonal runs check for identical launch, first gate, commands through opening, animation events, outgoing samples, counters, duration, result and score relative to those archives. Native swing target polls are checked separately from direct acceleration reports. Saturation can make raw native sensor reports differ from linear target conversions.

## Controlled results

All [748 trials](results/workers.csv) finished with normal guard readings. The first 216 were [opening shots](results/screen.csv), 104 were [serve trials](results/serve.csv) and 428 were [full points](results/points.csv). The standard diagonal reproduced every logged comparison field on all 53 original point starts. The five hybrids reproduced Rapid's opening results, commands, animation events and outgoing samples on all 45 incoming starts. Command counts and animation onsets are distinct. A successful opening can still lead to a lost point.

| Policy | Dev wins / 27 | Check wins / 26 | Check reception wins / 6 | Check median / P95 seconds | Check net points/min |
|---|---:|---:|---:|---:|---:|
| Standard diagonal | 15 | 16 | 4 | 2.22 / 14.35 | 3.28 |
| Rotate from approach five | 16 | 14 | 4 | 2.22 / 14.51 | 1.19 |
| Rapid first approach, then diagonal | 18 | 20 | 4 | 4.01 / 21.72 | 5.39 |
| Diagonal with 10 m/s return speed | 17 | 20 | 5 | 2.91 / 39.77 | 5.21 |
| Archived X-flipped Rapid | 17 | 17 + 1 timeout | 2 | 3.78 / 80.56 | 1.02 |

[Development](results/dev.csv) favored rotation by net points/min but only four points reached the switch. One loss turned into a win. In the [separate comparison](results/check.csv) only three reached it, and two wins became losses. Against standard diagonal, the hybrid gained seven wins and surrendered three. Slower recentering gained five and surrendered one. The latter gained at least one net point on each of the three sources. See [paired outcomes by source](results/paired.csv). Three sources are too few for a precise generalization estimate. On all 14 opponent serves combined, slower recentering returned 13 opening balls and won nine points, versus eight and five for standard diagonal. This pooled comparison includes development trials.

In the [serve sweep](results/tosses.csv), 68/104 were fast (7.4724–7.4726 game units/field), 24 were slower, and 12 had no launch in the observation window. All 92 launched serves drew an opponent touch. The original and shorter follow-through both delivered 20/20 fast across offsets +29 through +33, with identical matched positions at launch, three intervals later, bounce and opponent reply. X inversion gave 8/20 fast, Y inversion 0/20 and softened acceleration 16/20. The four unmodified DIC references were fast. These are repeated interventions on four saved tosses. No serve change was promoted.

Raw checkpoint runs are stored locally in `build/det/{screen,serve,dev,check}`. The CSVs include [opening data](results/openings.csv) and per-trial timing, outcomes and command counts. The development comparison selected `cycle5` before checking the other sources. Additional live comparisons of the two 20/26 settings are exploratory.

### Exploratory live comparisons

After the separate-boot comparison, repeat the same live protocol for both 20/26 arms. For the complete live tables, run the standard and rotation commands above first, then use the same paths below.

```sh
rtk proxy python3.14 -B -u -m mayhem.deterministic.run match build/bf/recenter-repeat -n 3 --arm r10 --matches 2
rtk proxy python3.14 -B -u -m mayhem.deterministic.run match build/bf/hybrid-repeat -n 3 --arm h1 --matches 2
rtk proxy python3.14 -B -m mayhem.deterministic.league_report build/bf/standard-repeat build/bf/rotation-repeat build/bf/recenter-repeat build/bf/hybrid-repeat
rtk proxy python3.14 -B -m mayhem.deterministic.audit build/bf/standard-repeat build/bf/rotation-repeat build/bf/recenter-repeat build/bf/hybrid-repeat
```

The primary wall rate includes the time earlier finishers wait for the slowest Mii. [Timing sensitivity](results/timing.csv) also reports a pooled rate through each Mii's final score, using the sum of elapsed times since group launch, and a rate restricted to active matches. The latter excludes boot, rematch navigation and final saving. VI/s uses active elapsed time and includes point transitions. `late_fields` includes the whole duration of points reaching at least five visual approaches. Profile rates in [profiles.csv](results/profiles.csv) share a batch denominator.

The four local output folders are `build/bf/det-standard`, `build/bf/det-rotation`, `build/bf/det-recenter` and `build/bf/det-hybrid`. Each has its own condition and source hashes, per-profile save, scoreboard, numerical results and host log. [Match-level results](results/matches.csv) record the displayed skill, saved float, opponent levels and game outcomes in order (1 = win). [Point-level data](results/live-points.csv) contain the visual approach count, command counts, result, live duration and serve measurement. Fresh boots can produce different trajectories before any change in controller output.

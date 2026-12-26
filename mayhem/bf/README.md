# MM-BF vision-triggered swings

[Rapid](rapid.py) is the default. Each active emulated field reverses the acceleration on X, Y and Z together. The two samples are (32, 32, 41.80665) and (−32, −32, −22.19335) m/s² including gravity. At approximately 60 fields/s that is 30 complete cycles/s. This is the maximum reversal cadence of the field-level interface. It does not set a physical racket speed.

The unchanged [MM-2 selector](../mm2/control.py) uses only RGB-derived ball and Mii observations. An approaching ball must satisfy the existing validity, growth, velocity and proximity thresholds. The radii remain 4.5 front and 3.4 back in head-height units. Losing eligibility immediately returns the remote to rest and resets pulse phase.

## Frozen direction and timing experiment

See [the matched trials](SWEEP.md) for the independent development measurements, selection rule, live results and commands. `play` retains Rapid. The separate `selected` launch checks the archived setting and the same frozen trackers, DIC serve, proximity gate and 30 Hz motion before starting a new profile or resuming one.

The [native swing experiment](NATIVE.md) compares that X-flipped setting with Dolphin's Swing inputs on the same saved points, including an emulated-time adaptation of the overlapping WASD macro.

## Rally length and player role

[Rally](rally.py) keeps the DIC serve and the same visual selector. It counts the first eligible approach immediately. It counts another after at least 60 consecutive ineligible fields, about one second. This groups brief dropouts and the ball moving between the two Miis. Swings can still restart during this interval. A new point resets the count. It estimates incoming opportunities from the images, so missed tracks, split approaches and fast exchanges can affect the count.

| Visual approach | Front selected | Back selected |
|---|---|---|
| 1–5 | Rapid | Rapid |
| 6–10 | Scatter | Rapid |
| 11–15 | Scatter with 0–1 field delay | Rapid |
| 16+ | Scatter with 0–2 field delay | Rapid |

The delay is sampled once per approach when the front Mii is first selected. A gate closure or handoff cancels a pending delay. Active pulses stay at 30 Hz and 32 m/s² per axis. Both players share one remote, so selection identifies the player the controller aims to reach. The game determines who makes contact. The [observer](rally_live.py) logs the game's incoming count independently for comparison after each point.

Run one fresh match per profile, or increase the last number to resume. The optional single-worker test sets the initial count for isolated development shots to simulate approaches 1, 6, 11 and 16. Live games always start each point at zero.

```sh
rtk proxy python3.14 -B -m mayhem.bf.test
rtk proxy python3.14 -B -u -m mayhem.bf.run rally build/bf/rally-final 1
rtk proxy python3.14 -B -u -m mayhem.bf.run rally-shots build/bf/comparison/rally-shots
rtk proxy python3.14 -B -m mayhem.bf.report build/bf/comparison --league build/bf/rally-final --out build/bf/rally-report
```

The [pilot](results/rally-league/rallies.csv) used `QUIET = 36` and overcounted on four points, including all three long rallies. One development shot had two activations separated by exactly 36 quiet fields. The final version uses 60. The [pilot sweep](results/rally-shots.csv) returned 28/32 at every stage, with four exact repeats and no clipping. Replaying all 132 logged gate sequences through the revised counter reproduced the recorded action modes, waits and first four controller reports. The live trial used separate fresh profiles. The pilot folder `build/bf/rally-league` retains its own policy fingerprint.

In the [revised run](results/rally-final/rallies.csv), visual and observed incoming totals agreed on 52/57 points. Each discrepancy was one approach. No front variation was observed in the first five incoming opportunities. Fern entered the timing stage early on one point. The `premature_timing` column counts fields in that stage, including commands without a delay. Nine points reached Scatter. The Miis won all four points that reached the timing stage and lost the other five that reached Scatter. These groups were determined by rally length, so they cannot isolate the effect of delaying a swing.

## Random direction at full cadence

[Scatter](scatter.py) runs Rapid's gate and pulse clock. On the first eligible field it draws one of eight starting sign combinations for X, Y and Z. It reverses every axis on every subsequent eligible field, even if the selected Mii changes. The next draw occurs only after the gate closes and reopens. Strength stays at 32 m/s² per axis relative to rest, with a 30 Hz square wave, immediate onset and the same DIC fast serve. This randomizes the remote input direction. The game determines the resulting ball trajectory.

For a fresh run, use a new league folder. Increase the cumulative target to continue the same three saves. The optional single-worker replay compares two seeds per shot with Rapid on the same starts as Wild.

```sh
rtk proxy python3.14 -B -u -m mayhem.bf.run scatter build/bf/scatter-league 1
rtk proxy python3.14 -B -u -m mayhem.bf.run scatter-shots build/bf/comparison/scatter-shots
rtk proxy python3.14 -B -m mayhem.bf.report build/bf/comparison --league build/bf/scatter-league --out build/bf/scatter-report
```

On [32 development shots](results/scatter-shots.csv), Scatter returned 55/64 across two seeds, versus Rapid at 28/32 and Wild at 50/64. First-command timing and Mii selection matched Rapid in all comparisons, including mutual abstentions. Four repeated seeds reproduced the same logged results. Of the 54 pairs with two successful returns, eight reversed the lateral direction. Median absolute change in outgoing heading was 1.60°. The input directions vary more than the resulting shots.

## Randomized high-frequency returns

[Wild](wild.py) uses the same vision gate and fast serve. A new approach starts immediately or one field later with equal probability. While eligible, each burst lasts 2–6 fields. Each axis independently draws a sign and a peak acceleration of 32–38 m/s² above rest. The burst draws a pulse, sine or triangle waveform, 27–30 Hz and an initial phase of 0.19–0.31 turns. Starting near an extremum keeps a 30 Hz sine from vanishing when sampled at 60 fields/s. Direction changes between bursts can reduce the actual reversal rate. The game can also ignore inputs during an animation. When the gate closes, the controller cancels pending commands and returns to rest.

Run one match per Mii on separate saves. Increase the cumulative target to resume. Each point starts a local random stream seeded by the saved match ordinal, worker slot and point ordinal. The run journal records the seed base. The first point uses that base plus one. No emulator coordinates or opponent responses determine random choices.

```sh
rtk proxy python3.14 -B -u -m mayhem.bf.run wild build/bf/wild-league 1
```

For a matched comparison, use an unused directory for `wild-shots`. One worker tests Rapid and two Wild seeds on each of 32 training starts. Four extra repeats check identical outcomes, commands and post-contact positions in the numerical logs. The report counts each unique run once. Heading is the angle of the first post-contact XZ displacement relative to the direction toward the far court, positive toward +X.

```sh
rtk proxy python3.14 -B -u -m mayhem.bf.run wild-shots build/bf/comparison/wild-shots
rtk proxy python3.14 -B -m mayhem.bf.report build/bf/comparison --league build/bf/wild-league --out build/bf/comparison
```

In [matched development shots](results/wild-shots.csv), Rapid returned 28/32 and Wild returned 50/64 across two seeds. The lateral direction reversed in 11/48 comparisons where both returned successfully. All four repeated seeds reproduced the logged values. Neither controller clipped the input range.

## Live comparison

| Three fresh matches per mode | [Rapid](results/fast-league/summary.csv) | [Scatter](results/scatter-league/summary.csv) | [Wild](results/wild-league/summary.csv) | [Rally pilot](results/rally-league/summary.csv) | [Rally revised](results/rally-final/summary.csv) |
|---|---:|---:|---:|---:|---:|
| Wins | 3/3 | 3/3 | 3/3 | 3/3 | 1/3 |
| Fast serves | 30/30 | 31/31 | 30/30 | 35/35 | 32/32 |
| Service points won | 24/30 | 20/31 | 24/30 | 24/35 | 20/32 |
| Legal incoming balls returned | 255/275 | 149/166 | 49/69 | 101/124 | 190/218 |
| Mean / median service rally, seconds | 20.05 / 2.67 | 10.61 / 2.55 | 3.84 / 2.12 | 7.72 / 2.25 | 13.79 / 2.22 |
| Longest service rally, seconds | 164.75 | 74.96 | 24.01 | 93.31 | 88.02 |
| Combined skill gained per wall minute | 173 | 188 | 280 | 177 | 132 |

For each mode use `(point_vi - live_vi) / 59.94` from `live-serves.csv` for approximate game seconds. The opponent served the second game, which is excluded from these durations. Skill rate sums the three displayed gains and divides by the elapsed minutes from the launcher through the final worker exit, including staggered starts. See [run times](results/league-time.csv). These are single batches against Matt and Miyu at starting skill zero. Different rallies and a few very long exchanges make the estimates noisy. The results do not establish a competitive advantage.

## Fast serves

Menus and the A-button toss are scripted. [Apex](serve.py) times the existing 13-field serve swing using the same frozen DIC stream as the returns. It reads the vertical velocity and acceleration from RL-1's seven-image quadratic fit. For a rising ball that slows down, the forecast image apex is `source_vi - 60 * v_velocity / v_acceleration`. Three consecutive forecasts must agree within three fields. The command fires once when their average is 8.5–11 fields ahead of the current image. Lost, predicted, descending or unreliable tracks cannot trigger it. If the window passes, the controller stays neutral and the existing service loop can retry the toss after 210 fields. No fixed-time fallback fires during a lost track.

In the [timing sweep](results/serves.csv), a neutral toss peaked in world Y at field 38 and reached its DIC image minimum on delivery 41 on both sides. Contact took eight fields after a command near the optimum. The fast window was 29–33 fields after A for both saved sides. These delays describe the experiment. The live trigger uses only image measurements and their identifiers. The game phase identifies service and point boundaries.

The observer computes 3D displacement over the first three intervals of live play divided by three, in game units per emulated field. A cutoff of 6 separates the two observed speed bands. The first outgoing displacement occurs one field before live play. Measuring from that earlier field gives 7.51 for fast serves, while the uniform live interval gives 7.47. Speed is an outcome measure. The controller has no access to XYZ or speed.

Across T1–T4 on both sides, the original +27 command yielded 0/8 fast serves and mean speed 4.140. DIC yielded 16/16 and 7.473, including two identical runs per saved toss. These are eight development starts with repeat checks. They cannot establish success under every camera, occlusion or game version.

In [one fresh live match](results/matches.csv) against Matt and Miyu, [all 13 serves](results/live-serves.csv) were fast, seven from the right and six from the left. The trigger fired four times at +30 and nine times at +32. The Mii won 9/13 service points and the match 2–1, returned 177/188 incoming shots and reached skill 108. The [earlier rapid test](results/rapid-test/matches.csv) used the old serve. Two individual matches cannot establish a change in win rate.

## Run

Use the existing MM-4 Metal build and Sidecar. From the repository root, test one fresh Mii for one match with this command.

```sh
rtk proxy python3.14 -B -u -m mayhem.bf.run smoke build/bf/demo 1
```

For three new isolated profiles with live terminal statistics, start with one match per profile. Rerun the same command with a larger total to continue from their saved skill.

```sh
rtk proxy python3.14 -B -u -m mayhem.bf.run play build/bf/fast-league 1
```

The number is a cumulative match target. The launcher rejects a different policy fingerprint on an existing league. Use a separate folder for each policy. The original `build/bf/league` belongs to the directional [cycle](policy.py) and its `cycle` command. Append `--fixed-serve` after the target for the earlier rapid controller with scripted +27 serves. Both older modes retain their original fingerprints.

## Checks and evidence

```sh
rtk proxy python3.14 -B -m mayhem.bf.test
rtk proxy python3.14 -B -m mayhem.bf.report mayhem/bf/results --league mayhem/bf/results/fast-test --out build/bf/recheck --target 1
```

To repeat the serve comparisons in a visible worker, use a fresh output parent and the existing RL-3 training library.

```sh
rtk proxy python3.14 -B -u -m mayhem.bf.run serve build/bf/replay/serve
rtk proxy python3.14 -B -u -m mayhem.bf.run apex build/bf/replay/apex
rtk proxy python3.14 -B -m mayhem.bf.report build/bf/replay --out build/bf/replay
```

For fresh measurements, use `gated` and `rapid` as the two run modes, with unused output paths ending in `gated` and `rapid` under a common parent. Pass that parent to the report. The comparison uses the same 32 T1–T4 development shots, including prior misses. It checks the first command field and selected Mii against the frozen cycle on every shot. See [settings](results/rapid.csv) and [per-shot outcomes](results/rapid-shots.csv).

The directional controller returned 14/32. The all-axis pulse returned 22/32 at 15 Hz, 25/32 at 20 Hz and 28/32 at 30 Hz with 32 m/s² per axis. At 38 m/s² and 20 Hz it returned 26/32. The selected 30 Hz setting gained 15 returns and lost one relative to the directional controller. It had one fault and three misses. These are development measurements used to choose the setting. Command samples, paired 11/12 animation onsets per player and successful returns are distinct counts.

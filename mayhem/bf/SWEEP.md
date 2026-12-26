# Direction and onset under a fixed visual trigger

[Direction](direction.py) calls Rapid for the existing visual gate, continuity checks and Mii selection. Only the starting signs of XYZ and onset delay vary. Each active field reverses all three signs at 32 m/s² per axis relative to gravity. Two fields per cycle at 59.94 fields/s give 29.97 Hz. These are Wiimote commands. The game chooses the actual stroke and hitter.

An onset of 0, 1 or 2 fields means a wait of about 0, 17 or 33 ms after visual eligibility. If the gate closes, the remote immediately goes neutral and cancels any pending pulse. A reopening restarts the delay. The first eligible Mii determines the setting for an approach. As in Rally, 60 consecutive ineligible fields separate approaches. An optional reception override expires after the first visual approach. Pressing A for our own scripted toss disables it. No hitter, position, verdict or oracle information enters the swing rule.

## Matched return results

The [selected setting](results/sweep/selection.json) changes only the starting X sign, from `+++` to `-++`. It starts immediately for both players and on both service sides. The same starting direction won every leave-one-boot-out direction fit. [Grid](results/sweep/grid.csv) · [model comparison](results/sweep/models.csv) · [individual shots](results/sweep/shots.csv) · [paired axis changes](results/sweep/axes.csv)

| Rule | Opponent serves | Rally | Total | Leave-one-boot-out |
|---|---:|---:|---:|---:|
| Rapid | 5/14 | 28/32 | 33/46 | 33/46 |
| Starting X flipped | 9/14 | 28/32 | 37/46 | 37/46 |
| Different settings by first visual Mii | 10/14 | 28/32 | 38/46 | 36/46 |
| Best per individual shot, offline only | 13/14 | 29/32 | 42/46 | — |

The X flip gained seven returns and lost three. It rescued T3L-25 and faulted on T4L-20. Of the 32 rally starts, 27 first gated on the front Mii and only two on the back. T1R-20, T2R-20 and T4R-19 never triggered. Fern-3 faulted for every setting. Z-only sign changes left the verdict unchanged in all 552 comparisons but changed outgoing samples in 90. These tests cannot show whether Z changes later replies. The grouped alternatives are offline comparisons by first visual trigger. Only the selected universal setting was tested as a new live policy.

The two-worker memory guard stopped after 461 trials, with zero additional swap or swap-outs. One worker completed the remaining 643. Leaf-3 had the same miss but different gate history after restoring directly. The replacement 24 trials replayed Leaf-2 and the score transition, recovering the six omitted opening images and all 12 Rapid commands. Only the replacement enters the comparison. All 46 Rapid rows reproduced the original command and outcome checks. All 1,104 counted trials agreed on the first gate within each shot, including gate absence. The three reception boots and four development boots are the seven groups used for cross-validation.

## Live pilot

[Per-profile results](results/sweep/progress.csv) · [Rapid](results/receive/summary.csv) · [X flip](results/selected/summary.csv)

| Starting-skill matches against Matt and Miyu | Rapid during capture | Frozen X flip |
|---|---:|---:|
| Matches won | 1/3 | 2/3 |
| Two consecutive 4–0 games | 0/3 | 0/3 |
| Points won | 19/46 | 23/40 |
| First opponent serves returned | 5/14 | 14/18 |
| Receiving points won | 2/14 | 11/18 |
| Own service points won | 17/32 | 12/22 |
| Fast serves | 32/32 | 22/22 |
| Returns on legal incoming shots | 177/204 | 206/223 |
| Skill gained, Fern / Leaf / Moss | 45 / 8 / 115 | 91 / 35 / 125 |
| Total skill per emulated match minute | 12.15 | 18.19 |

Skill rate is the sum of displayed gains divided by total match fields converted at 59.94 fields/s. It excludes boot and post-match menus. The live draws differ and the capture matches contributed development shots. An [earlier Rapid run](results/fast-league/matches.csv) won all three matches at 20.29 skill per emulated minute. These pilots cannot establish a progression advantage or generalization to higher difficulty. The longest X-flip service point alone took 284 emulated seconds. Rapid remains the default. For the next comparison, score complete points and elapsed fields from matched starts, with special attention to extended front-player exchanges.

## Protocol

1. Launch three fresh private profiles. Collect up to six opponent-serve states per profile using the existing Rapid controller, with the original DIC serve on our service games. Only the generated states, isolated profiles and runtime logs go under the ignored `build/bf` directory.
2. Test eight starting signs and three delays on each reception and all 32 existing T1–T4 development shots. No held-out library is used. Restore the same state and rebuild the causal image prefix in RAM. Use the existing RL-2 judge to end each trial. Check input ADC against every command. A live landing or opponent reply is a successful return, regardless of who wins the eventual point.
3. Require the Rapid row to reproduce every original command field, targeted role, adjudication time and verdict. Also check animation and outgoing samples where archived. Require the same first visual gate across all 24 settings. Keep no-trigger cases in the denominator. If the first few images before a reception snapshot matter, replay the preceding point and score transition with `join` to recover the full opening history. Preserve both trial sets.
4. Compare pooled, reception-specific and Mii-specific settings. Per group maximize valid returns, then receptions, preferring shorter delay and the original sign order on ties. Leave out one entire boot at a time and refit on the others. Rank plans by these out-of-boot returns, then receptions, then plan order (simpler first). A gain confined to the fitted data does not justify a new setting. Refit once on all development data. This is a model-selection check on seven source groups. The per-shot oracle is only an offline ceiling for the tested grid.
5. Freeze the selected table before separate fresh-profile play. Check fast serves, saved skill and point outcomes with the same independent observers. Whole matches measure gameplay effects including the opponent's replies. They are unpaired, short pilots at starting skill.

## Reproduce

From the repository root, run offline tests and regenerate the comparison from the compact numerical evidence.

```sh
rtk proxy python3.14 -B -m mayhem.bf.test
rtk proxy python3.14 -B -m mayhem.bf.test_direction
e=mayhem/bf/results
rtk proxy python3.14 -B -m mayhem.bf.sweep_report "$e/receive" "$e/sweep/grid2" "$e/sweep/grid3" --join "$e/sweep/join2" --selected "$e/selected" --out build/bf/sweep-check
rtk proxy cmp "$e/sweep/selection.json" build/bf/sweep-check/selection.json
```

For a new emulator run, use the pinned native MM-4 Metal build, mounted Sidecar display, local game and T1–T4 states. Use fresh paths. Live play opens three tiled workers and a terminal. Use one worker for memory-intensive checkpoint replays. The launcher checks fingerprints before starting.

```sh
rtk proxy python3.14 -B -u -m mayhem.bf.run selected build/bf/selected-demo 1
rtk proxy python3.14 -B -u -m mayhem.bf.run receive build/bf/new-receptions
rtk proxy python3.14 -B -u -m mayhem.bf.run sweep build/bf/new-grid build/bf/new-receptions 1
rtk proxy python3.14 -B -m mayhem.bf.sweep_report build/bf/new-receptions build/bf/new-grid --out build/bf/new-report
```

A fresh capture can yield different opponents, serves or match lengths. For matched repetition use the retained `build/bf/receive` as the source. To resume an interrupted sweep, use a new output folder and append all preceding sweep directories after the worker count. Supply all of those directories to the report. For the recorded Leaf-3 prefix discrepancy, repeat the following with the original source, then append `--join build/bf/rejoined` to the report command.

```sh
rtk proxy python3.14 -B -u -m mayhem.bf.run join build/bf/rejoined build/bf/receive 1 Leaf-3
```

The report writes a proposal under its output path. It never switches a running policy. The selected live launcher reads only the pinned [settings](results/sweep/selection.json). Increase the cumulative match target on the same selected run folder to resume saved skill.

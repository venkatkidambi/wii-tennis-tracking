# Vision-guided acceleration bursts

This optional controller consumes the frozen MM-2 scene and court map. It leaves the existing fast serve, recovery, Rapid and native Swing scripts untouched. It writes direct Wii Remote acceleration samples on the existing RL-0 VI boundary. Only the offline evaluator and point referee use game telemetry.

## Run

Use the existing native MM-4 Metal setup, connected Sidecar display, local game, T1–T4 library and BF reception checkpoints. From the repository root, use new output folders for each launch.

```sh
# Pure controller tests with the existing compiled vision modules
python3.14 -B -m mayhem.intercept.test

# One uncapped adaptive match in a new, isolated Test profile
python3.14 -B -u -m mayhem.intercept.run match build/bf/intercept-demo

# Matched full points with the frozen selection
python3.14 -B -u -m mayhem.intercept.run points build/intercept/points-new -n 2
python3.14 -B -m mayhem.intercept.experiment points build/intercept/points-new
```

The one-match launcher checks both the original fast-serve manifest and the controller manifest. It refuses an existing output directory. The other launches use isolated temporary profiles and the MM-4 thermal, memory and swap guards. For an interrupted checkpoint stage, pass a new destination followed by `--resume` and the prior output folders. Never combine different controller versions.

## Decision loop

1. Update ball, head, torso and court estimates at the full source rate. Fit separate straight lines to up to six measured positions per object. Require three samples, an age of at most three fields and a bounded fit residual. Reject discontinuities and omit predicted shadows from the fits.
2. For each Mii, subtract its position and velocity from the ball's. Time to its depth plane is `−ΔZ / ΔVz`. Evaluate the lateral separation at that time, limiting extrapolation to 16 fields. With no usable ground-plane estimate, fit relative image motion and use time to closest approach `−(r · v) / (v · v)` if supported. These proxies do not determine ball height or exact impact time.
3. Preserve the MM-2 proximity, closing speed, diameter growth and validity checks. Only eligible frames can command motion. With a reliable court estimate, suppress a receding ball, a crossing more than 28 fields away, or a crossing within 12 fields whose lateral offset exceeds 0.55 court half-widths. These guards are engineering choices.
4. On activation, wait `clamp(round(time − 12), 0, 2)` fields. Use initial X/Y signs `++` for an estimated left pass or `-+` for a right pass. If both forecasts fail, use immediate `-+`. Reverse both signs each field at 32 m/s² per axis for at most six fields (about 100 ms). Z stays at resting gravity. A gate loss immediately restores neutral and cancels the burst.
5. Each role gets one attempt per approach so a back-player chance can follow a front-player miss. Sixty quiet fields separate approaches. The predictive variants also rearm after five fields of sustained visual shrinkage. The shared controller cannot command a specific hitter. Start a new controller and view per point.

The **short** control uses the same burst budget with a fixed starting direction and immediate onset. **Timed** adds the predictive waits, rejection and rearming. **Adaptive** adds the mirrored starting direction. The timed-to-adaptive comparison isolates mirroring. Short-to-timed measures several changes together.

## Reproduce the study

The 12-start screen tested four X/Y sign pairs, three envelopes and five durations. Magnitude is per axis. A constant pulse and half-sine are unipolar. The two-sample half-sine equals the constant pulse. Gate loss can truncate any nominal duration. The envelope selection maximizes returns across directions, favoring the shortest tied cap. The timing stage varies onset by zero to two fields on 23 development starts. Selection compares four possible lead times and mirrored sign tables using opening-shot results. These proxies can differ from the actual controller after a dropout, rejection or second opportunity.

Fern, Leaf, T1 and T2 were used for selection. Moss, T3 and T4 were reserved for checking these new choices. These are historical checkpoints from earlier studies. The original T2R-20 start was already scored before control began and is excluded. All other no-trigger cases stay in the totals. The two older baselines come from the archived native experiment. The evaluator checks the starting ball, score, VI, first visual trigger and own-serve speed against those runs. An 18,000-field limit censors extremely long points.

```sh
# Recompute tables from compact numerical evidence, without running Dolphin
for stage in grid timing points repeat reopen
do
    python3.14 -B -m mayhem.intercept.experiment "$stage" "mayhem/intercept/results/$stage.jsonl.gz"
done
python3.14 -B -m mayhem.intercept.effects
shasum -a 256 -c mayhem/intercept/results/controller.sha256

# Optional full emulator rerun in the same stage order
for stage in grid timing points repeat reopen
do
    python3.14 -B -u -m mayhem.intercept.run "$stage" "build/intercept/$stage-new-run" -n 2 || break
    python3.14 -B -m mayhem.intercept.experiment "$stage" "build/intercept/$stage-new-run" || break
done
```

Reports go in `mayhem/intercept/results`. The logs contain numerical actions, contacts and outcomes. The `reopen` diagnostic changes permission to retry on the same Mii while keeping the original visual gate. A 120-field cap allows the entire observed gate to run. The `repeat` stage checks the three policies on five starts in new emulator processes. Runtime is excluded from the equality comparison.

## Results

[Full table](results/summary.csv) · [Paired wins and losses](results/paired.csv) · [Point records](results/points.csv) · [Host measurements](results/host.csv)

| Method | W–L over 53 starts | Opening returns / 45 | Wins / 26 check starts | Commands per incoming ball | Net points per emulated minute |
| --- | ---: | ---: | ---: | ---: | ---: |
| X-flipped Rapid | 34–18, one unfinished | 37 | 17, one unfinished | 9.95 | +0.61 |
| Native diagonal | 31–22 | 33 | 16 | 13.16 | +2.06 |
| Fixed short | 16–37 | 22 | 10 | 5.12 | −5.29 |
| Predictive timing | 25–28 | 28 | 10 | 5.38 | −0.45 |
| Timing and mirrored direction | 23–30 | 28 | 9 | 5.52 | −1.53 |

**Keep the experimental policies opt-in.** Timing recovered six opening returns over the fixed short burst. Its aggregate point gain came entirely from development starts. On the check boots it won the same number of points as fixed short. Mirroring gained five points and lost seven against timing alone across all starts. Only eight own-serve starts were available. All 24 serves from the three variants matched the prior DIC fast serves. On 14 opponent serves, the adaptive method returned four and won two points. It won seven of eight own-serve starts. The small groups and different rally lengths limit comparisons. Rates exclude reset and menus.

- [Envelope screen](results/length.csv). The 480 unipolar trials across 12 starts, four directions and five lengths generated no recognized swings. Among 48 trials per alternating cap, two fields returned 7, four returned 26 and six, eight and twelve returned 27 each. All contact samples and verdicts matched between six and both longer caps. Some animation onsets differed. The cap is conditional on this gate and waveform.
- [Direction and timing](results/effects.csv). Reversing starting X changed flight on all 69 pairs with contact on both trials. Of 63 paired bounces, 33 moved right and 30 left. Delaying two fields moved the observed first bounce by 10.35 lateral game units on average in absolute value across 42 paired bounces. A direct mapping from input sign to court aim is unsupported. Speed is the first pair of post-contact XYZ samples in game units per VI. Some volleys have no bounce before the reply.
- [Retry diagnostic](results/reopen.csv). On 23 development starts with the same immediate planar −+ acceleration, one six-field attempt per role returned 11 with 131 non-neutral commands. Allowing another six-field attempt after a gate reopening returned 15 with 190 commands. Following the full gate returned 18 with 258. Each variant triggered at least one observed swing in 22 starts. On T1R-24 both short variants used six samples. Moving the final four from the back Mii at offsets 23–26 to a second front-Mii activation at 10–13 turned a miss into a valid return. The input count alone cannot distinguish useful retries.
- Adaptive control issued 707 commands on 1,965 eligible fields. It observed 120 front and 116 back animation onsets over 128 incoming balls. Both Miis can react to a shared input. Count each contiguous animation independently. Fewer commands do not imply proportionally fewer racket swings. At first eligibility, 26 starts had court estimates, 11 had image-plane estimates, 11 used the fallback, and five never triggered. Source counts on the summary table refer to dispatch time. Adaptive mapping and decision overhead averaged 81.5 µs per field.
- [Live match](results/match.json). One isolated fresh Test profile lost 4–0, 0–4, 0–4 against Matt and Miyu. Eight of eight serves were fast. Ten incoming balls comprised one opponent error, one valid return, five faults and three misses. This single match validates the integration and provides little evidence about skill progression.
- All 48 overlapping development shots and 15 full-point repeats matched apart from timing measurements. The 159 new point trials matched archived starts and first gates. All 54,937 point-command polls matched the game-side accelerometer codes with no clipping. The guarded two-worker stages reported no thermal warnings or swap growth. Peak combined worker footprint was 3,551 MiB.

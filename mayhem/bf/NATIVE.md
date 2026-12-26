# Native Swing versus direct acceleration

The [matched experiment](native_guest.py) uses the previous [X flip](SWEEP.md) as the direct-acceleration reference. Each start gets all five settings in rotating order. There is no keyboard injection. [The controller](native_motion.py) gets the same causal image-derived visual scene for both players. It issues the next command on the same VI boundary as the reference. All trials stay on the local native MM-4 build, with one visible, guarded Sidecar worker. The previous live controllers and savestates are unchanged.

## Results

[Per-start outcomes](results/native/points.csv) · [Rates by group](results/native/summary.csv) · [Paired comparisons](results/native/paired.csv)

The 270 trials covered 54 starts. One was already scored when control began. Times and win counts below cover the other 53 starts. Opening returns use the 45 eligible incoming checkpoints, before adding the eight own-serve points. Every arm matched the starting state and first visual gate within each start. The baseline matched all 46 previous incoming-shot references. All 20 fresh-process repeat records matched field for field across Fern-1, Leaf-3, T1R-17 and T1R. They are excluded from the totals.

| Input | Won / lost / unfinished | Wins per min | Net points per min | Median seconds | Points over 10 s | Opening returns |
|---|---:|---:|---:|---:|---:|---:|
| X-flipped Rapid | 34 / 18 / 1 | 1.30 | +0.61 | 4.59 | 16 | 37/45 |
| Native WASD cycle | 13 / 40 / 0 | 3.78 | −7.84 | 1.65 | 5 | 21/45 |
| Native diagonals | 31 / 22 / 0 | 7.10 | +2.06 | 2.47 | 6 | 33/45 |
| Overlapping chord | 16 / 37 / 0 | 4.91 | −6.45 | 1.80 | 5 | 22/45 |
| Chord shifted half a field | 34 / 19 / 0 | 3.83 | +1.69 | 2.47 | 13 | 31/45 |

**Diagonals produced the most wins per minute and the best net rate.** On the 52 fully resolved pairs, diagonals won nine points Rapid lost, lost 13 Rapid won, shared 21 wins and shared nine losses. Omitting one source boot at a time left the overall rate advantage between 4.62 and 6.51 wins/min. Rapid's unfinished T3L-26 rally reached 123 successful returns. Removing that start for every arm gave diagonals 7.27 wins/min and Rapid 1.60. Among the 48 starts with a visual trigger, diagonals scored 6.05 wins/min versus Rapid's 1.11.

On T1L-16 both first gated on the front player at field 12. Diagonals won in 1.55 s with one return. Rapid won in 181.95 s with 74. On opponent serves, Rapid returned 9/14 and won 4/14, while diagonals returned 8/14 and won 5/14. All 40 own-service trials matched the reference fast serve. Rapid won 7/8 of those points and diagonals 5/8. The overlapping chord's results varied substantially with sampling phase. These observations favor testing fixed native diagonals in longer matches before drawing conclusions about skill gain.

One or more game-side acceleration codes reached an endpoint on 96.2% of diagonal gated fields and 98.9% of sequential WASD gated fields, versus 0% for Rapid. Saturation alone did not predict success. There were 407 non-rest diagonal readings outside the gate after first activation. Across all 15,666 diagonal fields checked, 955 last-poll accelerations converted to a different code than the corresponding game-side report. Timing within a VI remains unresolved. The last four trials used an [animation observer update](results/native/resumed/animation-check.diff) after an unreadable animation slot on T4L. One front-player sample on the shifted chord was unavailable and the adjacent onset was left uncounted. Scores and input checks remained independent.

## Inputs

| Label | While the visual gate is open |
|---|---|
| `rapid` | Frozen `-++` first, then `+--`, alternating every field at 32 m/s² per axis relative to gravity |
| `wasd` | One field each of up, left, down and right, repeating |
| `diagonal` | Up-right, down-left on alternating fields, normalized to the same one-metre radius |
| `chord` | Overlapping virtual WASD key states, sampled at each image timestamp from the start of an activation |
| `chord_half` | Same sequence with its sampling phase shifted by half a nominal field, about 8.34 ms |

The last four settings send `set_wiimote_swing` targets without a simultaneous acceleration override. Felk's pinned `Force.cpp` applies the overrides after its conversion to metres and radians. Each target uses distance 1 m, outward and return speeds 40 m/s, rotation π/2 rad, and no explicit forward/backward input. Targets are supplied after the dead-zone stage. Dolphin generates rotation, depth movement and acceleration. On gate loss each native mode issues a centered target immediately. Dolphin can still generate return motion. Rapid sends rest directly. The next visual activation restarts the sequence.

### Macro timing

The supplied loop calls `hotkey` once per iteration. Its variable named `sleep` is unused. Locally installed PyAutoGUI 0.9.54 presses the keys in order and releases them in reverse. Its macOS backend pauses 10 ms after each ordinary event. The public call adds a 100 ms pause. The modeled cycle is 180 ms, or about 5.56 cycles/s under continuous activation. This ignores terminal, scheduler and event-posting overhead. The original machine's actual clock and installed version were unavailable.

| Nominal ms | Held keys | Effective direction |
|---:|---|---|
| 0–10 | W | Up |
| 10–20 | WA | Up-left |
| 20–30 | WAS | Left |
| 30–40 | WASD | Center |
| 40–50 | WAS | Left |
| 50–60 | WA | Up-left |
| 60–70 | W | Up |
| 70–180 | None | Center |

Opposite directions cancel. The emulated 729 MHz image clock drives the schedule, with no wall-clock sleeps. Felk accepts a new command about every 16.68 ms through the existing VI loop, so short states can be missed. Dolphin internally updates its remote at 200 Hz. The half-field variant tests this sampling sensitivity. Both variants reset on gate loss, whereas the original macro ran continuously while toggled.

## Evaluation

- 14 saved opponent serves, 32 incoming T1–T4 rally checkpoints and eight fast-serve starts from both sides of T1–T4. Each point continues through the score change, with a safety bound of 18,000 fields. Leaf-3 replays the preceding point to restore the full visual history. The first 46 starts use the previous matched sample, including all no-trigger cases. These are development data, and the baseline was selected on them.
- The separate eight own-service starts replay the actual DIC apex detector and existing serve swing. All five arms use the same toss, independently checked against the archived reference. No replacement serve is added to an already-incoming checkpoint.
- The score observer checks both players' counter changes and the winner byte. The existing RL-2 judge evaluates returns. No possession, score, landing, animation or sensor readings enter the policy. For the 46 incoming starts, compare the first valid return separately from winning the eventual point.
- Time runs from the incoming checkpoint or first live serve field to the point verdict. Wins per minute use total wins divided by total emulated minutes. This excludes reset, menus, setup and elapsed play before a checkpoint. Net points per minute subtract losses. These rates depend on the distribution of starts and do not estimate live skill progression. The paired table also recomputes rate differences leaving out each of seven boot groups in turn. Those ranges describe sensitivity to the sample.
- The first 110 trials used the original score check. T2R-20 then reached phase 10 with no change since its checkpoint. The [observer update](results/native/main/score-check.diff) records the score from the preceding serve. That verified a 0–0 to 1–0 change before the checkpoint, with no subsequent swing or score change in any arm. The raw table preserves the start. Competitive results exclude it. All other no-trigger starts stay in the comparison. The `triggered` subset requires an actual visual trigger. The `complete` subset requires every arm to finish the point. A timeout contributes elapsed time and neither a win nor a loss.
- The harness checks the last polled target and buttons every VI. It logs the actual game-side acceleration codes. An at-limit field has at least one axis at zero or its maximum representable code (1023, 1022 or 1020 for X, Y or Z). A field counts once even with multiple axes at their limits. This is separate from recognized animation onsets. The last acceleration exposed by the controller getter and the report stored by the game can differ during native motion. They are sampled separately. The first 12 post-trigger game reports are retained for each point.

## Reproduce

Offline, from the repository root, recheck the policy and regenerate the tables from numerical data.

```sh
rtk proxy python3.14 -B -m mayhem.bf.test_native
e=mayhem/bf/results/native
rtk proxy python3.14 -B -m mayhem.bf.native_report "$e/main" "$e/resumed" "$e/final" --repeat "$e/repeat" --out build/bf/native-check
```

For a fresh run, keep the existing local MM-4 build, T1–T4 library, `build/bf/receive` checkpoints and mounted Sidecar display. Choose unused output directories.

```sh
rtk proxy python3.14 -B -u -m mayhem.bf.native_run build/bf/points-new
rtk proxy python3.14 -B -u -m mayhem.bf.native_run build/bf/points-repeat --probe
rtk proxy python3.14 -B -m mayhem.bf.native_report build/bf/points-new --repeat build/bf/points-repeat --out build/bf/points-report
```

After a guarded interruption, give the launcher a fresh destination plus `--resume` followed by all preceding partial folders. Pass these and the final folder to the report in order. Trial data contain numerical observations only. No models, emulator binaries, game data or profiles are copied into this experiment's results.

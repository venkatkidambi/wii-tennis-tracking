# MM-0 · Recognized swings, cooldown and return outcomes

**At the first decision VI, 24 samples at 20 Hz and 32 m/s² per axis returned 22/32 shots with each waveform.** Each of these returns involved the front player. Frequency, delay and duration matter together. Driving the virtual remote into saturation often suppressed recognition.

[Reproduction](README.md) · [Grouped results](results/summary.csv) · [Numerical trials](results/)

## Protocol

The experiment used the existing ARM64 Metal build, four visible uncapped guests, the original neutral input and sparse RL-2 referee. Decisions were fixed before each stage. Commands never consulted the tracker, ball or player state. All delays are measured from the first decision after a clock-aligned restore. Each trial stops at the original verdict or 210 VIs.

| Stage | Trials | Design |
|---|---:|---|
| Strength | 184 | Four calibration states, neutral and shifted fixed controls, 2–80 m/s² per enabled axis, deliberate repeats |
| Shape | 360 | One factor at a time across frequency, axis signs, phase and duration |
| Spacing | 96 | Single fixed control and 23 separations of two fixed swings |
| Comparison | 640 | All 32 T1–T4 states, both service sides, four delays plus long bursts and neutral |
| Rates | 512 | All 32 states, fixed control and three families at five frequencies |
| Duration | 128 | All 32 states, shorter 20 Hz commands and back-to-back fixed commands |

The four calibration states were T1R-17, T2L-18, T3R-18 and T4L-17. The last two stages followed the initial comparison to check the broader frequency pattern and control for duration. All are development measurements. Cases overlap between stages. The four source boots contribute eight trajectories each. Short and previously unreturnable states remain in the denominators. No validation or held-out states were used.

The six stages completed **1,920 trials**, covering 1,748 distinct state-command combinations plus 172 exact repeats. Every repeat matched all stored fields, including the per-VI digest. The first 184 amplitude trials had also been rerun after refining the animation measurement. Their shared measurements reproduced exactly across fresh guest processes. Four further trials on a single worker matched the concurrent pulse trials. These extra checks are excluded from the tables. Stage throughputs were 3.82, 4.46, 3.45, 3.97, 4.53 and 3.07 trials/s in table order, including state changes and resets but excluding guest startup.

## Fixed timing and equal duration

Each row includes the same 32 states × delays 0, 24, 48 and 60. Custom motion used 10 Hz, 12 VIs, phase 0, direction `+++` and 32 m/s² per axis above rest. The actual fixed action uses v = 32 sin(1.2 k), acceleration (v, v, v + 8) for k = 0…11. Of 128 scheduled starts per row, 14 points ended before dispatch and 10 bursts were cut short. A recognized trial has at least one observed swing animation on either player.

| Command | Recognized | Contacts (front/back) | Returns | Faults | Misses | Mean outgoing speed |
|---|---:|---:|---:|---:|---:|---:|
| Fixed | 109 | 21/35 | 39 (30.5%) | 17 | 72 | 4.100 |
| Sine | 90 | 8/22 | 20 (15.6%) | 10 | 98 | 3.442 |
| Triangle | 90 | 8/22 | 20 (15.6%) | 10 | 98 | 3.356 |
| Alternating pulse | 109 | 21/35 | 40 (31.3%) | 16 | 72 | 3.824 |

The pulse and fixed controls contacted the same 56 balls with identical hitter and contact VI. All 39 fixed successes remained successes. On T3R-15 at delay 48, both made contact at +55. The pulse changed a fault into a valid landing and reduced initial speed from 4.516 to 3.553. The matched mean speed fell 6.7%. Sine and triangle each shared 16 returns with fixed, gained four and lost 23. Their speed averages cover different contact sets.

## Frequency and duration

Valid returns out of 32 at delay zero, 24 VIs, phase 0, `+++`, 32 m/s² per axis. The original single fixed swing at delay zero returned 9/32, with two faults and 21 misses.

| Nominal frequency | Sine | Triangle | Alternating pulse |
|---|---:|---:|---:|
| 10 Hz | 11 | 11 | 9 |
| 12 Hz | 21 | 20 | 11 |
| 15 Hz | 21 | 21 | 18 |
| 20 Hz | 22 | 22 | 22 |
| 25 Hz | 21 | 20 | 19 |

The final duration control used identical starting VIs and the same states. Each cell shows valid returns out of 32, with faults in parentheses.

| Motion | 12 VIs | 24 VIs |
|---|---:|---:|
| Existing fixed samples, repeated twice for the long condition | 9 (2) | 19 (5) |
| Sine 20 Hz | 18 (3) | 22 (5) |
| Triangle 20 Hz | 18 (3) | 22 (5) |
| Alternating pulse 20 Hz | 10 (4) | 22 (4) |

Each 20 Hz family gained four returns and lost one against the double-fixed control. Increasing the duration alone accounted for ten additional successes with the fixed motion. Two trials ended before 12 samples on each immediate command.

At 20 Hz the sine and triangle each had 27 contacts, five faults and five misses. Pulse had 26 contacts, four faults and six misses. Sine and triangle preserved all nine immediate fixed returns and gained 13. Pulse preserved eight and gained 14. At 15 Hz sine and triangle have the same sampled values to controller precision. Zero-phase sine and triangle at 30 Hz sample their zero crossings and triggered no swings on the calibration set.

At 10 Hz, a sustained 96-VI command at delay zero returned 14/32 for sine and triangle, and 19/32 for pulse. Pulse retained all nine immediate fixed successes and added three front and seven back returns. It also produced six faults. The referee stopped 23 of those 32 pulse bursts before all samples could run. Some later motion occurred after contact, so second animation onsets cannot be credited for the return.

## Input limits and recognition

- The installed Dolphin conversion uses round(512 + 104 × a / 9.80665), clipped to 0…1023. The theoretical clipping thresholds are approximately +48.23 and −48.33 m/s² of total axis acceleration. The gravity offset shifts the usable Z range. Y loses one low bit, Z loses two in this build. The source uses `0xb10` for the low Z mask in `DataReport.cpp`. No emulator changes were made.
- The embedded poll guard checked each request. Three unequal constant plateaus plus 42 changing commands isolated two matching signed triplet copies in the guest, at `0x80410702` and `0x80410762`. The first was read at the next callback. Lag zero in the calibration means zero **additional** VIs after the normal next-poll check.
- At 10 Hz and 12 VIs the first tested amplitudes with any recognition were 12 for pulse (3/4), 24 for sine (2/4) and 32 for triangle (2/4). Pulse recognized 4/4 at 24 and 32, 1/4 at 40 and 0/4 from 48 through 80. At 40 the positive Z half-cycle already clipped. At 64 and 80 all 36 pulse axis samples clipped. Sine first clipped at 48 and triangle at 64 on this sampled grid. The peak actually sampled depends on phase and frequency.
- At 10 Hz, 32 m/s², phase zero and 24 VIs, X, Y and Z alone produced 0/36 recognized trials across the three families. The XY pulse produced 4/4 recognized and 3/4 returns. For `+++`, shifting phase from zero to a quarter turn changed sine and triangle recognition from 2/4 to 4/4. One to three VIs produced no recognized swings on this grid. Different axis counts change the total vector magnitude.

## Animation timing and cooldown

The evaluator inspects eight animation slots beginning at player +0x168, validates object signature `0x80396170` and the slot back-pointer, then reads a big-endian u32 at object +0x78. A slot alone also activated for neutral movement. Paired codes 11/12 appeared after commanded swings including misses and were absent from every neutral control. Count one animation per player per contiguous interval. Two teammates may react to the same input. These are empirically identified animation events. A hidden retrigger while the same entries remain active cannot be counted from them.

In the 128 fixed comparisons the first onset lag was six VIs on 86 trials and nine on 23. Fully observed single-player intervals lasted 37 VIs (95 intervals) or 45 (75 intervals), about 0.62 or 0.75 seconds. Right-censored intervals were excluded from these durations.

- At tested fixed-pair spacings 12–37 VIs, no player showed two separated intervals. At 38–40, two of four trials showed a separate back-player interval. At 41, 42 and 44 those two trials showed separation for both players. At every tested spacing from 46 through 60, all four showed two intervals for each player.
- A single immediate fixed command missed all four calibration shots. Separations of 12 and 16 each produced four valid returns while IDs 11/12 stayed active. Additional input can affect a shot well before the previous animation clears. The measured separation is a visual animation limit. A universal input lockout would be unsupported.

## Cross-checks

Across all trials there were 147,184 checked action-to-poll VIs with zero report mismatches. The generator predicted 824 clipped axis samples, and 824 measured axis samples reached the representable endpoints. All came from the strength sweep.

In total 1,459 trials activated at least one 11/12 pair, with 1,495 front and 1,373 back intervals. All 32 neutral comparison trials had zero activations and zero contacts. The original fixed delay-60 outcomes matched the RL-3 logs on all 32 states.

The complete 8/9 pair identified the same player as the referee on all 811 contacts. It began one VI before the hitter change 682 times and on the same VI 129 times. In six cases 8 preceded 9 by a field. There were no complete 8/9 pairs on the 1,109 misses. The 11/12 animation began one VI **after** contact on 58 trials. Its onset is unsuitable as a precise contact timestamp. The interpretation of these codes is empirical and specific to this game build. They were interpreted offline and never used for input.

The referee recorded 599 live landings, 55 opposing replies, 157 faults and 1,109 misses, with zero timeouts. The sweep intentionally includes weak or late inputs. Use the paired comparisons above to assess return performance.

## Measurement limits

The unchanged referee grades a live landing or opposing reply as a return, a point-ending event after contact as a fault and a point-ending event without contact as a miss. It does not identify a specific type of fault. A valid return does not imply winning the point. Velocity is XYZ at contact +1 VI minus XYZ at the first hitter transition, before any bounce. Mean speed is the mean vector magnitude across contacts, including faults, in game-coordinate units per VI. Negative Z points toward the opponent. There is no calibrated conversion to real-world speed.

Results depend on this revision, build and set of starts. No controller chose timing from game memory. Discrete frequencies and phases can alias. The best grid results remain exploratory and do not establish a live-play advantage.

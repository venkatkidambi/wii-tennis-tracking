# RL-6 · Live autonomous Tennis

From Terminal at the repository root on the configured Mac, run

```sh
rtk proxy python3 -B -u -m rl6.run
```

Dolphin opens its native render window at 1× speed. Leave the guest controls alone. Menu navigation takes about 55 seconds. The current terminal prints a live summary. Close the game window to stop. For a second Terminal window and a bounded run using the same policy, run

```sh
rtk proxy python3 -B -u -m rl6.run --terminal --points 14
```

The optional Terminal mirror uses a temporary named pipe. Closing that window leaves Dolphin running. The script stores no gameplay frames, videos or decision traces. Each launch uses the RL-0 isolated profile and sparse SD placeholder under `build/rl0/run.*`. The existing USA Rev 1 disc, Metal build, RL-1 extension, RL-3 seal and RL-4 native inference library and best weights are required. [The original seal check](../rl5/frozen.py) verifies the dependencies before launching. The loaded checkpoint is `build/rl4/training/best.ckpt` from episode 1,920.

## Control boundaries

- **SCRIPT** navigates to the original guest match, advances the point screens with A, tosses and executes the original 13-sample serve starting 27 VIs after the toss. The first toss is at VI 3300. Later serve setups allow 210 VIs for the CPU opponent to serve automatically. The guest only attempts a scripted serve if setup is still active. There are no scripted returns.
- **PLAY** identifies the actual server. Phase and hitter identity delimit the point and each incoming possession. A new opponent hit opens one decision episode. Until the first swing, every delivered VI goes directly to the policy, including abstentions and verified predictions. No memory-derived coordinates, velocity, distance, time-to-contact, prior return labels, delay rule or second policy enter the decision. The ball bounce count is used only for outcome evaluation.
- **DQN** compares the two online Q-values on the original 12-float RL-1 vector. A strictly larger swing value starts the unchanged 12-sample return waveform immediately. Ties wait. After a swing the only remaining action is neutral until the next incoming ball. There is no exploration, recovery swing, training or tuning. The terminal prints the first wait, occasional continued waits and every swing. The + number is elapsed VIs from the opponent hit. The source label describes the tracker output.
- **RESULT** uses the RL-2 sparse referee. A live landing or opposing reply is a valid return. A miss or fault ends that attempt. A valid return can still be followed by a lost point. The counters measure incoming balls and returns, not games won.
- **POINT** and **TIMING** give cumulative outcomes and decision latency. CPU covers tracking, greedy inference and controller submission at the RGB callback. Net is the inference call including vector transfer. Source-to-input includes the one-VI image handoff. It excludes display scanout and subsequent game physics. The standard frame matcher, callback continuity, emulated clock and acceleration readback protect the input boundary. A-button pulses are excluded from the neutral-button poll check.
- **Match end** triggers an automatic RL-0 clock-aligned restore from a single pre-toss snapshot held in RAM at VI 3290. No point or rally is reset to improve its outcome. This restarts the same guest matchup and can reproduce the same sequence. Relaunch for a new boot. The tracker and kinematics start fresh for each point and run continuously across returns within a rally.

## Validation on 22 December 2026

The first integration test reached nine points. Its frame check stopped at the match-results transition. The deployed runner resets at match end before that transition and leaves the opposing serve setup neutral. The subsequent 14-point test completed at normal speed with a visible Metal renderer and stock Terminal on separate displays.

| Test segment | Points | Incoming balls | Valid returns | Misses including faults |
|---|---:|---:|---:|---:|
| First match, guest serving | 6 | 9 | 5 | 4 |
| First match, opponent serving | 4 | 4 | 0 | 4 |
| Repeated opening after reset | 4 | 7 | 4 | 3 |
| Full run | 14 | 20 | 9 | 11 |

The first complete match returned **5/13** incoming balls. The last four points repeated the first four points' seven swings, displayed Q-values and outcomes. The full-run 9/20 includes those repeats. This is a deployment test, not an independent accuracy benchmark. RL-5 started from incoming checkpoints inside a trajectory. Live play begins each decision episode immediately when an opponent takes possession and also includes opponent serves.

- The runner processed 8,783 consecutive gameplay and transition callbacks across the two timelines with 8,404 checked controller polls. It made 1,108 greedy choices, 747 with valid kinematics. It issued 20 swings for 20 incoming episodes. There were nine misses without an accepted return and two contact faults among the 11 failures.
- On point 3 the network waited 95 VIs and returned the ball, rearmed and waited 56 VIs for a second valid return, then waited 44 VIs on its third attempt and missed. The same three decisions recurred on point 13. The longest rally had two valid learned returns.
- The measured rate was 59.94 VIs/s through point 10 and 59.74 VIs/s including the rematch. The final cumulative means were 0.166 ms of callback processing, 15.3 µs for inference within that time, and 17.26 ms from source VI to controller submission.
- The four opposing serves all began with visual abstention. Only six of 278 decision frames on these serves had valid kinematics. The network swung on measurements but missed twice and faulted twice. Early visual initialization and unfamiliar observations are plausible limitations. The test does not establish a single cause. All three swings on verified predictions in the full run missed, including one repeated case.
- Assumptions are specific to the configured disc, guest route, player identities and phase sequence. Only one complete match and the start of a second were tested. The controller does not adapt between games.

[Launcher](run.py) · [Live callback and policy](session.py) · [Independent evaluation](../rl5/RESULTS.md)

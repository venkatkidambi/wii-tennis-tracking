# RL-5 · Fresh-boot evaluation

**The frozen DQN returned 54 of 64 shots (84.38%). The frozen vision rule returned 55 (85.94%).** The paired difference was −1.56 percentage points. The boot-clustered interval includes zero. This sample gives no clear advantage to either controller. Their contact choices differed sharply.

[Reproduce and audit](README.md) · [Per-shot outcomes and windows](results/trajectories.csv) · [All paired comparisons](results/paired.csv) · [Numerical evidence](results/evidence.json.gz)

## Return success

All methods faced the same 64 novel opponent trajectories, eight per independent source boot. Both service sides contributed 32 shots each. All four starting depths contributed 16 each. The capture process skipped 18 attempts without live crossings and 22 duplicate opponent shots before controller evaluation. No outcomes were used to choose shots. The initial lateral X range was −103.66 to +78.29 and forward velocity ranged from 1.88 to 3.31 world units/VI. The [sealed study](seal.py) checked prior RL-3 trajectory and state identities and pinned the original RL-4 best policy at episode 1,920. No optimization, tuning or gameplay recording took place.

| Controller | Returns | Overall % [95% CI] | Conditional % [95% CI] | Gap to oracle, pp |
|---|---:|---:|---:|---:|
| DQN | 54/64 | 84.38 [76.56, 92.19] | 90.00 [83.05, 96.49] | 9.38 |
| Vision | 55/64 | 85.94 [79.69, 92.19] | 91.67 [85.00, 98.28] | 7.81 |
| Fixed | 24/64 | 37.50 [29.69, 45.31] | 40.00 [32.76, 46.77] | 56.25 |
| Random | 81/256 | 31.64 [21.09, 42.97] | 33.75 [22.84, 45.08] | 62.11 |
| Oracle | 60/64 | 93.75 [89.06, 98.44] | 100.00 [100.00, 100.00] | 0.00 |

The exhaustive oracle found **60 returnable shots**. Dividing overall success by the oracle rate gives the conditional success above. The remaining four shots, `F1R-20`, `F5L-20`, `F6R-20` and `F8R-19`, failed all 8, 22, 27 and 7 starts respectively. Each stayed in the overall denominator. A different reset time or action waveform could yield a different ceiling.

Random timing used four frozen draws per case. The full grid also gives the exact expectation of a uniformly random 0–89 start, counting starts after termination as failures. It was 1,847/5,760 (32.07%), close to the sampled rate. The conditional denominator for the sampled random method was 240.

## Paired outcomes

| DQN vs | Both returned | DQN only | Other only | Neither | DQN advantage, pp [95% CI] |
|---|---:|---:|---:|---:|---:|
| Vision | 50 | 4 | 5 | 5 | -1.56 [-10.94, 9.38] |
| Fixed | 24 | 30 | 0 | 10 | 46.88 [39.06, 53.12] |
| Random | 77 | 139 | 4 | 36 | 52.73 [40.23, 64.84] |
| Oracle | 54 | 0 | 6 | 4 | -9.38 [-15.62, -3.12] |

The random row pairs each of four draws with the same DQN result, yielding 256 comparisons. For all intervals, source boots are the resampling units. The calculation includes every resampling of eight boots with replacement, keeps paired results together and recomputes the denominator for conditional rates. The small number of boots limits precision. Outcomes within a boot share source tosses.

The DQN uniquely returned `F2L-16`, `F2L-19`, `F5R-19` and `F7L-19` in its comparison with vision. Vision returned five of the DQN's six missed returnable shots. Both missed `F8L-19` and all four unreturnable cases. DQN led 29–27 on left service and trailed 25–28 on right service. [Boot, service side, gate and opportunity breakdown](results/groups.csv)

## Swing timing and player identity

| Controller | Swings | No swing | Delay in VIs, median [Q1, Q3] | Front wins | Back wins |
|---|---:|---:|---:|---:|---:|
| DQN | 64 | 0 | 25.0 [6.75, 41.0] | 32 | 22 |
| Vision | 59 | 5 | 60.0 [49.0, 73.0] | 0 | 55 |
| Fixed | 54 | 10 | 60.0 [60.0, 60.0] | 0 | 24 |
| Random | 213 | 43 | 36.0 [19.0, 56.0] | 29 | 52 |

**The DQN exploited both players.** Its successful swings had median delay 13.5 VIs for the front player and 48 for the back player. Vision returned all 55 through the back player. Among the 51 shots offering both players, the DQN succeeded 31 times through the front, 16 through the back and failed four times. It also returned one of two front-only shots and six of seven back-only shots. On left service, 24 of its 29 successes came through the front, versus 8 of 25 on right service. These are empirical action outcomes. They do not establish that the network represents player identity explicitly.

Across the 4,953 legal starts, the 716 successful front contacts (hitter `0x91C21880`) had Z = 5.38–80.30 and median lag 9 VIs from command. The 1,174 back contacts (server `0x91C3C600`) had Z = 97.45–166.77 and median lag 12 VIs. The disjoint spatial ranges support the role assignment. The oracle uses the actual successful delays, including disjoint windows. It does not need a timing threshold to infer the player.

[Open full timing chart](results/timing.svg) · [Numeric timing summary](results/timing.csv)

![Successful swing intervals and each controller's decisions](results/timing.svg)

## Why the DQN missed

| Case | Swing VI | Nearest successful VI | Verdict | Q(wait) | Q(swing) | Margin | v, px | Diameter, px |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| F3L-15 | 41 | 44 | fault | 1.101 | 1.136 | +0.036 | 217.35 | 12.34 |
| F4R-18 | 41 | 42 | fault | 1.067 | 1.120 | +0.053 | 260.43 | 12.86 |
| F5R-15 | 14 | 12 | miss | 0.727 | 0.857 | +0.130 | 152.06 | 8.33 |
| F6R-17 | 0 | 30 | miss | 0.701 | 0.874 | +0.173 | 173.22 | 8.53 |
| F6R-24 | 39 | 40 | fault | 0.972 | 1.102 | +0.130 | 255.21 | 12.24 |
| F8L-19 | 3 | 27 | miss | -0.078 | -0.002 | +0.077 | 106.35 | 6.46 |

The six returnable failures all had measured positions and a valid seven-measurement fit on the decision VI. The log establishes tracker availability. Ground-truth pixel accuracy was outside this study. A positive margin means the network preferred swinging. Its magnitude is a difference of action-value estimates and has no probability interpretation.

- **Three back-player faults** occurred on `F3L-15`, `F4R-18` and `F6R-24`. These shots had front windows of 0–1, 0 and 0–1 VIs. The DQN passed them up, then swung 3, 1 and 1 VIs before the next successful interval. Estimated diameter was 12.2–12.9 px at those swings. Both Q estimates exceeded +1 in two cases, outside the actual reward range. On `F4R-18` the margin moved from −0.154 to +0.053 while image v increased from 256.6 to 260.4 px. Waiting one more VI gave v = 264.6 px and a valid return at 42, also chosen by vision.
- **A gap between players** cost `F5R-15`. Successful starts were 0–12 for the front and 45–55 for the back. The margin was negative throughout the early window. It rose from −0.297 at 13 to +0.130 at 14, then fell to −1.556 on the neutral continuation at 15. Image v moved smoothly from 147.2 through 152.1 to 156.1 px and the diameter estimate varied from 8.1 to 8.3 to 7.8 px. The swing missed. Vision waited until 49.
- **Two much earlier swings** occurred on single-player opportunities. On `F6R-17`, the first input had diameter 8.53 px and vertical velocity +0.82 image heights/s. The DQN fired immediately, 30 VIs before the back window. On `F8L-19` it fired at 3 while v was almost stationary at 106 px. The first front opportunity was 27. The margin crossed from −0.292 to +0.077 before reverting to −0.514 on the neutral continuation. Vision never triggered on this shot.

All post-swing Q probes come from a separate neutral continuation. No future sample was available to the acting policy.

[Q-value and observation traces](results/decisions.svg) · [All ten DQN failures](results/failures.csv) · [Nearby VIs](results/decision_context.csv)

![Q-values and image height for the six returnable failures](results/decisions.svg)

## Audit

The run used four visible native Metal workers. Acquisition took 123.26 s and evaluation 1,523.91 s (25m 24s). The 5,081 physical trials consisted of 64 neutral controls, 4,953 distinct starts and 64 DQN repeats. All repeats matched the original observation digest, action, terminal outcome and contact. Recomputing both Q-values at every one of the 4,953 neutral-path decisions matched the native output exactly. The two RL-4 checkpoint hashes stayed unchanged.

The local library of tosses and delta-compressed states uses 1.15 GiB. The portable evidence and generated tables and plots occupy about 1.05 MiB. No gameplay frames, screenshots or video were retained. [Exact commands and data contract](README.md)

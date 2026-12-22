# RL-1 validation · 2026-12-21

[Commands and observation format](README.md) · [Per-sequence counts and pooled metrics](results/summary.txt) · [Boot 1](results/boot1/) · [Boot 2](results/boot2/) · [Boot 3](results/boot3/)

Three fresh ARM64 Metal boots used the unmodified RL-0 launcher with nearest-neighbor filtering and native 640×456 RGB. Each boot supplied a different in-memory checkpoint. From each checkpoint we ran four 240-VI trajectories and replayed them in a different order. The first swing followed 17, 20, 22 or 25 neutral intervals. Four fixed returns began 108, 138, 168 and 198 intervals after reset. Performance tests ran separately. Repeated trajectories are excluded from accuracy counts.

## Initialization, coverage and replay

* The initializer found a correct seed on observation three in 12/12 first runs and on all 12 repeats. The 12 first runs share three similar starting scenes. They are correlated, with the same toss and a 0.749 px initial error. After two searching frames the seed arrived at source VI 3311 and delivery VI 3312. The tracker then abstained on the next three frames. The first valid derivative appeared on observation 13, after seven consecutive measurements.
* Replay matched all 12 numbers, source tags, frame IDs, XFB ticks and source/delivery VIs on **2,892/2,892** paired observations, including all intermediate swing frames. In boot 1, episode 5, source VI 3321, one full RGB SHA-256 differed from its episode 3 counterpart. The output remained identical. The underlying image stream was therefore not bit-exact across this test. Fresh boots are separate experiments.
* [Validation](validate.py) streamed memory samples to an independent file. Only the [offline report](report.py) joined them to predictions, at source VI minus two, using the established [M3 camera and viewport projection](../ground_truth/projection.py). The first pre-save reference is shared within a boot. Duplicate camera, identity, viewport and projection checks rejected 132 of 2,892 first-run frames. The tracker emitted 48 positions on those unscored frames. Their accuracy is unknown.
* Among 2,760 valid in-frustum references, 2,525 accepted positions met the existing 3 px threshold (**91.49% success and acceptance**). There were 235 abstentions and zero observed accepted errors over 3 px. Before each trajectory's first invalid reference there were 2,525 successes on 2,692 frames (93.80%). The full score includes startup, later valid frames and any occlusions. Frustum membership does not establish visibility or active play.

| Output | Scored | Mean error, px | RMS, px | P95, px | Max, px |
|---|---:|---:|---:|---:|---:|
| All positions | 2,525 | 0.537 | 0.605 | 0.961 | 2.758 |
| Seed | 12 | 0.749 | 0.749 | 0.749 | 0.749 |
| DIC measurement | 2,457 | 0.537 | 0.600 | 0.951 | 2.758 |
| Verified extrapolation | 16 | 0.956 | 1.166 | 2.403 | 2.403 |
| RGB reacquisition | 17 | 0.410 | 0.664 | 2.382 | 2.382 |
| Continued RGB observation | 23 | 0.175 | 0.199 | 0.333 | 0.343 |

### Additional initialization check

The [archived start test](../archive/rl/rl1/starts.py) used the first 20 images beginning five intervals into each of 44 older M7.3 toss clips. These include 23 right serves, 21 left serves and 12 split-screen points. It checked decoded RGB CRCs, ignored all prior seed coordinates and opened the projection labels only after fixing every estimate. A full sequential decode and a selective seek produced identical [results](results/starts.csv).

All 44 initialized within the budget. Thirty-one took two VI intervals and 13 took eight. Of 43 seeds with verified references, all met the 3 px criterion (mean 0.564 px, maximum 0.749 px). The two camera copies disagreed at G4 frame 7112, leaving that seed ungraded. This tests other views under the archived renderer. It does not expand the three-boot RL-0 nearest-filter sample.

## Kinematic accuracy

Kinematics were valid on **2,217/2,760** scored observations (80.33%). The offline derivative test required uninterrupted valid positions through the seven-sample history and one following reference. It compared 2,210 predictions to centered, nonuniform three-sample differences of the projected game positions at the same XFB times. Only this reference calculation uses a following frame. Errors below are Euclidean for two-axis quantities and absolute for scalars. P95 is nearest rank.

| Quantity | Mean error | RMS | P95 |
|---|---:|---:|---:|
| Velocity, px/s | 28.29 | 67.36 | 162.14 |
| Acceleration, px/s² | 1,400.57 | 4,655.63 | 6,595.24 |
| Horizontal diameter proxy, px (2,525 positions) | 0.518 | 0.597 | 1.021 |
| Diameter-rate proxy, px/s | 8.70 | 11.68 | 23.95 |

Mean velocity and acceleration errors correspond to 0.47 px per nominal 60 Hz interval and 0.39 px per interval squared. The 52 samples with reference acceleration at least 7,200 px/s² had mean velocity error 230.17 px/s and acceleration error 22,253 px/s². Other samples averaged 23.42 px/s and 898 px/s². A trailing polynomial spans roughly 100 ms and cannot immediately follow abrupt direction or perspective changes. The validity bit guarantees a complete history, not physical accuracy. The measurement includes the difference between a causal fit and the centered reference as well as tracking noise.

Diameter has no direct game-memory label. The offline proxy approximates the projected ball as a sphere. The [archived M3 geometry trace](../archive/milestone3/gx.py) for the 336-vertex mesh gave a final vertex norm of 5.00550 and model scale near 0.25 in both B and C, yielding radius 1.25137 game units. For view-space x and z and radius r the horizontal extent is 640 P₀₀ r √(x² + z² − r²) / (z² − r²). This assumes a spherical mesh, constant scale and horizontal apparent width. The tracker estimates an isotropic diameter on the raw XFB. The comparison is approximate and did not calibrate the tracker.

## Cost

Nine matched blocks each of RGB-only and RL-1 steps were interleaved on the same checkpoints. Each block used the 20-interval serve and four returns over 240 VIs. The baseline bypassed vision updates. Both retained RL-0's action and timing checks. These measurements exclude reset, hashing, reference reads and CSV writes. CPU measurements are whole-process times.

| Metric | RGB only | RL-1 |
|---|---:|---:|
| Mean wall ms/VI | 8.481 | 8.429 |
| Mean CPU ms/VI | 5.242 | 5.240 |
| Uncapped VI/s | 117.91 | 118.65 |

The small throughput difference lies within observed run variation. Direct timing of 2,169 vision calls including reset images averaged **111 µs**, P95 441 µs, maximum 655 µs. Initial search averaged 421 µs per image. Later tracking averaged 107 µs, including global recovery. Process peak RSS reached 1,013.25 MiB, including Dolphin, its checkpoint and validation. The peak is shared across both modes and cannot isolate incremental GPU or tracker memory.

The native tests also passed on irregular timestamps, synthetic quadratic trajectories, missing measurements, extrapolation, reinitialization, multiple moving candidates, blank and stationary inputs, repeated IDs and malformed RGB. No core, frozen tracker, live overlay or RL-0 files were changed.

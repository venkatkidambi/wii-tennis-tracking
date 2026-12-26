# Image-only court coordinates

[Three top-down snapshots from C4](results/court.svg) · [Errors by sequence](results/metrics.csv) · [Hand-labeled stances](stances.csv)

`Court` consumes a completed MM-2 scene and the **same** 640×456 RGB8 buffer. It reports the ball and both friendly Miis on the ground plane. It adds no inputs to the live controller and never reads game memory. The native frame analysis borrows the buffer, retains no pixels and uses bounded searches. The Python adapter keeps up to five measured ball positions and seven stances per player.

## Replay and verify

From the repository root on Apple Silicon with the existing Python 3.14 toolchain and local M7 archive, run

```sh
sh mayhem/court/build.sh
python3.14 -B -m mayhem.court.replay
python3.14 -B -m mayhem.court.test
python3.14 -B -m mayhem.court.evaluate
python3.14 -B -m mayhem.court.plot
cmp build/court/metrics.csv mayhem/court/results/metrics.csv
shasum -a 256 -c mayhem/court/results/frozen.sha256
```

The replay writes `build/court/frames.csv`. Evaluation and plotting write `metrics.csv` and `court.svg` alongside it. Only evaluation opens archived game labels and camera matrices. The replay keeps the original frame ID and XFB ticks. Its VI is a contiguous one-based clip index. A live caller supplies the actual source VI. The regression fingerprint excludes wall-clock latency.

## Use with an existing scene

Make `build/rl1`, `build/mm2` and `build/court` available on the Python import path. Create a new pair per stream or reset. If the caller already updates a scene, run only the last line after that update.

```python
from mayhem.mm2.scene import Scene
from mayhem.court.spatial import Court

scene, court = Scene(), Court()

# Once per source frame
scene(rgb, fid, ticks, source_vi)
frame = court(rgb, scene)
```

- `frame.fid`, `ticks` and `vi` identify this frame. `frame.mapping` is absent when calibration fails.
- `frame.ball`, `frame.front` and `frame.back` each expose `source`, `x` and `z`. X runs from −1 at the left doubles sideline to +1 at the right. Z runs from −1 at the opposing baseline through 0 at the net to +1 at the friendly baseline. Out-of-bounds values are intentional. For distances, the two axes have different physical scales.
- Sources are `shadow`, `predicted`, `feet` and `missing`. Missing values are NaN. A player position approximates the center of the visible shoe stance. It can differ from the character's internal origin. The adapter resets history at discontinuities. No prediction updates a template or enters the motion fit.

## Geometry

The white sidelines, near service line and at least one baseline determine a new homography every frame. The standard broadcast view has horizontal baselines. Two independent fits to the singles sidelines yield the projected court center and doubles half-width. The singles-to-doubles width ratio is 0.75 and the near service line is at approximately Z = 0.54.

For a ground pixel `(u, v)`, let `s` be the near service row, `t = v − s`, `C = c + dc t` and `W = w + dw t`. The mapping is `X = (u − C) / W` and `Z = 0.54 + k t / W`. Solve `k` from the baseline depth, averaging both estimates when available. `mapping.ground(u, v)` and `mapping.pixel(x, z)` implement the two directions.

DIC locates the ball and the players' head and torso regions. Separate RGB tests locate a small shadow below the ball and shoes below each torso. Neither supplies calibration points. A consistent second shadow confirms initialization. A short linear estimate bridges up to four missing shadows while the current ball track still supports its projected lateral position and scale. DIC abstentions and verified-only DIC predictions never yield a court ball. A rapid apparent movement of the feet toward the net can indicate a jump and suppresses the stance until landing or timeout.

## Archived validation

The native code and adapter were fixed after development on A/B, before scoring C/D. These are existing M7 clips, previously used for vision work. The game and replay data were already available. This is an offline check of the added mapping on 16 clips, with no fresh Dolphin run.

| Quantity | Observations | Mean absolute X error | Mean absolute Z error |
| --- | ---: | ---: | ---: |
| Ball, all M7 targets | 2,881 / 3,664 | 0.190% | 0.241% |
| Ball, C/D check | 1,462 / 1,859 | 0.188% | 0.246% |
| Ball, flight only | 2,286 / 2,809 | 0.210% | 0.280% |
| Front Mii, visible labels | 25 / 25 | 0.687% | 0.569% |
| Back Mii, visible labels | 20 / 21 | 0.511% | 0.237% |

Errors use the **full** doubles width and baseline-to-baseline length respectively and include reported positions only. The evaluator approximates half-width and half-length by 54.3 and 118 game units from opening court-line centers on Y = 0. M7 ball XYZ is matched by clip, index, frame ID and ticks. For Miis, a separate inverse of the archived camera maps hand-marked shoe centers to the plane. The 29 sampled C/D images were labeled before scoring. Seven jumps, one cropped player and four ambiguous stances were excluded from accuracy and all 12 yielded missing positions. This small sample does not establish true Mii body coordinates.

- All 3,692 input frames include 16 seeds and 12 held samples. Calibration was available on 3,654. The front and back Miis were available on 3,267 and 2,586. All three were available together on 1,753 frames, including 1,183 of 2,809 flight frames.
- Of 2,881 estimates, 2,588 used shadows and 293 were short predictions. Left/right agreed on 2,878 and the court half on 2,872. Directly projecting the airborne DIC center on the same frames gave 36.59% median depth error vs 0.158% with the estimator. No ball was reported on the 90 result frames.
- On a jumping volley at D1 index 157 the shadow search confused a nearby dark feature with the ball shadow. Peak ball depth error reached 7.48% of court length. Three result frames with cropped sidelines gave large lateral calibration errors, up to 12.15% of width at the reference ground point. During play, shoe occlusions, jumps, rapid runs, net overlap and missing court lines can cause abstentions or mistakes. This model assumes the original camera orientation and turf. It does not estimate height or future bounces.
- Two native ARM64 passes reproduced all nontiming fields. Added mapping cost averaged 31–32 µs per frame including Python, with P95 of 41–42 µs. One whole replay including PNG decode, both baseline trackers and CSV writing took 9.84 s and peaked at 35.2 MB process RSS. These are offline measurements on the M3 Pro.

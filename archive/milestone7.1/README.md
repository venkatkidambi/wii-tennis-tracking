# Milestone 7.1 · Why five tracks ended

**Two interrupted tosses, two impact reversals and one identity switch.** All 33 wrong accepted measurements came from the D4 switch. The ball is visible again in every point. Once DIC stops searching, the selected Milestone 7 policy abstains for 1,126 frames across these points.

[Five initial failures](first-failures.png) · [D4 color comparison](D4-switch.png) · [All 33 paired crops](D4-pairs.png) · [Episodes](episodes.csv) · [Wrong measurements](wrong.csv) · [Full trace](trace.csv)

**Data split.** All 16 Milestone 7 points (A1–D4) are development data from this review onward. Reserve newly recorded sequences for independent evaluation after freezing the next version. No fresh gameplay was used here.

## Watch the onset

Click a point for its 10 fps video. The pink ring is projected UV, the cyan cross is accepted DIC and the amber square is the integer search centered on the rounded prediction. Magnified crops have no markings. During holds the left crop stays at the last visible location. After terminal loss the right crop shows the original seed.

| Video | First problem | First `lost` | What went wrong | Subsequent visibility |
|---|---:|---:|---|---|
| [B3](B3.mp4) | 5574 | 5582 | Ball absent for seven images. The new toss at 5581 was 79.48 px from prediction on the last attempt. | [Clear by 5600](B3-after.png), later racket overlap at 5612. |
| [B4](B4.mp4) | 6676 | 6684 | Five absent images. Error on the next toss rose from 65.25 px at 6681 to 94.32 px at 6683. | [Clear at 6694](B4-after.png), crowded near the far player at 6784. |
| [C4](C4.mp4) | 6674 | 6682 | Serve moved 2.68 px left and 9.29 up. DIC expected 6.88 down. Error 16.10 px. ZNCC fell from 0.938 to 0.307. | Racket overlap at 6674, hidden behind the head at 6677, emerging at 6679. [Clear at 6682](C4-after.png). |
| [D1](D1.mp4) | 3468 | 3476 | Return moved 11.41 px right and 13.78 up against predicted motion of 1.21 right and 6.04 down. Error 21.89 px. No qualifying peak for four images. | Clear of the racket at 3468. [Visible at 3476](D1-after.png), shrinking with the red face dominant. |
| [D4](D4.mp4) | 6681 | 6726 | DIC accepted the racket hand while prediction was within 0.52 px of the ball. Final rejection run began at 6718 with 56.50 px prediction error. | Ball separates by 6697. [Small against the railing at 6726, distinct at 6746](D4-after.png). |

**Search limits.** The integer half-width grows from 11 to 15, 19 and 22 px per axis. Refinement can move at most 2 px from the winning peak. In the five final runs of eight misses, 12 frames had no ball and **all 28 remaining projected centers lay outside even the expanded bounds**. At the first C4 and D1 misses the vertical offsets alone were 16.03 and 19.84 px against a maximum reach of 13. The later C4 occlusion cannot explain the first miss.

**Scale and appearance.** The last good fit before each hold had scale 1.015 and ZNCC above 0.95. The search kept moving down about 7 px/frame while the ball was absent. C4 and D1 last tracked at scales 1.016 and 0.994. D1's racket overlap reduced confidence to 0.452, barely above 0.44, while position error remained 0.41 px. Scale failure is unnecessary to explain these four losses.

## D4 · A strong match to the wrong object

![Source RGB above the tracker’s warm-color channel. The ball and hand both become bright compact patches.](D4-switch.png)

At 6681 the ball moved only 0.26 px. The coarse peak was already 7.82 px off, three frames before the inferred return. Refinement placed the center 7.99 px from the ball. Both the 4–5 px ball and the orange hand produced compact bright patches. ZNCC 0.790, confidence 0.654 and peak lead 0.143 all passed their respective gates of 0.60, 0.44 and 0.035. Lead compares motion-penalized coarse scores against spatially separated alternatives. A clear winner can have the wrong identity.

The fitted scale fell from 0.377 to 0.304 to 0.237 over 6679–6681. The next prediction missed by 13.98 px. **The template stayed fixed.** Position, velocity and scale followed the distractor. During 6681–6717 there were 33 wrong measurements and four abstentions. Even the `recovered` fits at 6687, 6689 and 6691 were wrong.

- Wrong fits averaged **32.20 px** error and reached **55.40 px**. The most confident one (0.675 at 6697) missed by 24.88 px.
- Fitted scales spanned 0.220–0.268 with seven at the lower limit. Only five of 33 reference centers were inside the integer search. At 6718 residual confidence fell to 0.423 and rejection finally began.

## Opportunities to test later

1. **Check identity on accepted fits.** Compare the original RGB color pattern and motion relative to the racket or hand when a tiny match jumps away from prediction. The existing fallback only sees rejections. A yellow-only requirement would be risky on D1.
2. **Look beyond the stale prediction.** After disappearance or a sudden reversal, investigate frame-wide reacquisition with repeated evidence of a distinct ball moving away from players, court markings and overlays. Allow abstention through occlusion.

These are hypotheses. I reviewed 119 reference-centered samples from the first `lost` frame, every tenth frame thereafter and the last image. The result graphic obscures several endpoints. This establishes visible opportunities, without measuring blind detection recall or proving continuous visibility.

## Reproduce from the project root

```sh
rtk proxy sh milestone7.1/replay.sh
rtk proxy python3 -IB milestone7.1/render.py
```

The [observer](observe.cpp) invokes the unchanged [M4 DIC](../milestone4/dic.cpp) used by [M7](../milestone7/tracker.cpp) on unmarked RGB with the original manual seed (344, 370). It checks each stored template array after every update. The [offline audit](audit.py) joins frozen M7 decisions and emulator references afterward. All 1,768 updates matched DIC status and all 588 measurements matched logged centers. Errors use the original 640×456 pixel grid with positive y downward and the M7 threshold of more than 3 px. The [renderer](render.py) uses the existing FFmpeg installation. No tracker, parameters, emulator or earlier artifacts were changed.

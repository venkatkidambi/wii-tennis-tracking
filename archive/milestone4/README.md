# Image-only tennis DIC

[Scale-adaptive video](scale.mp4) · [Translation video](translation.mp4) · [Frame results](results/frames.csv) · [Benchmarks](results/benchmark.csv) · [Resources](results/resources.csv)

**Scale adaptation kept the ball in view for 447 of 462 scored updates.** Fixed translation returned 118 estimates, all on frames where the adaptive method also returned an estimate. On those 118 shared frames, mean error was 0.510 px for translation and 0.594 px for scale. The main benefit was retaining coverage through the change in apparent size. All estimates from both methods were within the predefined 3 px tolerance on these three rallies.

## Reproduce on the M3 Pro

Run from the project root. This uses the installed Apple Clang, Python standard library and Homebrew FFmpeg. The native tracker is a C++17 ARM64 CPU executable. No emulator, Python packages, model, desktop capture or GPU is needed.

```sh
rtk proxy ./milestone4/build.sh
rtk proxy python3 -B milestone4/test.py
rtk proxy python3 -B milestone4/track.py 9
rtk proxy python3 -B milestone4/evaluate.py
rtk proxy python3 -B milestone4/video.py
```

The commands regenerate the results and videos in this directory. Omit the 9 for one update per image. For the benchmark, each frame was registered nine times from the same incoming state. The median timing is logged and state advances once. A separate single-pass run produced identical positions, scales, scores, statuses and iteration counts. Runtime and RSS vary between runs.

The MP4s play at 20 fps, about one-third game speed. Each contains A, B, C and D in order, 155 frames per rally starting at 0, 7.75, 15.50 and 23.25 seconds. Cyan crosses are DIC estimates, pink rings are post-run emulator references. The 8× detail window is centered on the reference for evaluation, or on the estimate for D. A missing estimate leaves the cyan marker off. The diagnostic display is generated after tracking exits.

## Image isolation and algorithm

* [track.py](track.py) selects the unmodified PNGs in the three Milestone 3 frame directories and the older Milestone 2 sequence (D). I inspected the first visible toss image in each and manually selected the same integer center (344,370) on frame 3259. The template pixels come from each rally's own seed, independently. The first 25 held images have no target for this experiment. There is no second manual initialization.
* Each [native process](dic.cpp) receives only the chosen method, manual seed coordinates, repeat count and sequential 640×456 RGB24 bytes on stdin. FFmpeg decodes once and the driver feeds both processes. The tracker never sees paths, frame identifiers, timing, camera matrices, XYZ, UV or labels. The driver attaches filenames and IDs to the returned rows. Raw results are the eight per-rally CSVs in [results](results). Only [evaluate.py](evaluate.py) opens the projected tables, after the tracking processes have finished. The join checks the ordered PNG names, frame IDs and XFB ticks. The tracker and its driver were frozen before scoring.
* Both methods keep the initial template fixed. The intensity is a clipped warm-color contrast derived from R − (G+B)/2, with low-brightness and pure-red suppression. This emphasizes the orange/yellow ball and reduces the effect of shading and court lines. A rounded 335-sample support within 19×21 pixels reduces corner contamination. It is specific to this ball appearance.
* For reference offset (i,j), the warp is **(u + s·i, v + s·j)**. Translation fixes s = 1. The adaptive fit optimizes (u,v,s) using isotropic scale relative to the original template. A constant-velocity prediction uses the last accepted center and velocity, updated from the measured displacement over the elapsed frames. The normal search is ±11 pixels on each axis, widening by four per miss to ±22. It never scans globally.
* At the previous accepted scale, an 87-sample integer search maximizes zero-normalized cross-correlation (ZNCC) minus 0.0008 times squared prediction distance. Adjacent candidates are accumulated together. The runner-up must be outside the main peak's neighborhood. Refinement minimizes the squared difference of zero-mean, unit-variance intensities using forward-additive Gauss–Newton, bilinear sampling and a damped 2×2 or 3×3 Cholesky solve. The raw Jacobian is [Ix, Iy, i·Ix + j·Iy] with the last term omitted for translation. The normalization derivative removes the constant and normalized-image directions. Keep the best of at most nine iterations. Refinement stays within ±2 px of the coarse winner. Scale stays in [0.22,1.35] and within [0.76,1.25] times the last accepted scale.
* For normalized correlation ρ, raw feature RMS residual e and template standard deviation σ, confidence is **max(0,ρ) exp(−0.5(e/σ)²)**. This score has no probability calibration. A candidate needs ρ ≥ 0.60, confidence ≥ 0.44, coarse peak margin ≥ 0.035 and valid image support. Weak or flat searches also fail. Estimates are blank on rejection. Only accepted matches update the motion and scale. After eight consecutive misses the state is `lost` until the next manual seed. `recovered` means an image-only match after a short gap.
* The tracker uses a single reusable RGB frame (875,520 bytes), a 30,596-byte tracker object including local tile and template arrays, and fixed stack scratch space. No frame history or per-update heap allocation is required. Peak RSS below includes the native process, excluding FFmpeg, Python and offline diagnostics.

## Results

One hand-initialized frame per rally is excluded. A failure is an abstention, terminal loss or an accepted center more than 3 px from emulator UV. Euclidean center error statistics use accepted estimates only. P95 uses linear interpolation. All three rallies have 154 scored steps. D lacks a synchronized camera table, so the code reports its image-only coverage and latency separately without assigning reference errors.

| Method | Rally | Accepted | Failure | Mean px | RMS px | P95 px |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Translation | A | 39 | 74.68% | 0.483 | 0.516 | 0.742 |
| Translation | B | 40 | 74.03% | 0.550 | 0.620 | 1.135 |
| Translation | C | 39 | 74.68% | 0.497 | 0.543 | 0.814 |
| Translation | A–C | 118 | 74.46% | 0.510 | 0.562 | 1.084 |
| Scale | A | 144 | 6.49% | 0.435 | 0.504 | 0.748 |
| Scale | B | 152 | 1.30% | 0.418 | 0.468 | 0.743 |
| Scale | C | 151 | 1.95% | 0.374 | 0.440 | 0.744 |
| Scale | A–C | 447 | 3.25% | 0.409 | 0.471 | 0.746 |

| Native CPU metric, A–C | Translation | Scale |
| --- | ---: | ---: |
| Attempted updates | 149 | 462 |
| Active mean / P95, µs | 31.88 / 53.67 | 30.26 / 35.96 |
| Mean including terminal idle, µs | 10.29 | 30.26 |
| Peak process RSS, MiB | 2.19 | 2.19 |

The times cover prediction, local feature conversion, search, refinement and acceptance. They exclude decoding, pipes and CSV output. Translation spent 313 updates idle after loss and more of its active time in expanded searches. In the separate single-pass check, mean active latency was 32.14 µs for translation and 31.99 µs for scale. The shared single-pass decoder and both processes together sustained about 267 input images/s over A–C. The D replay returned 42/154 translation and 149/154 scale estimates. Emulator UV was unavailable for D.

## Limitations and failures

The fixed warp lost lock as the ball receded. The adaptive method estimated scales from 0.262 to 1.060, rejected ten updates for low correlation, four for residuals and one for ambiguity, and recovered after all ten short gaps. Failures clustered at the overlapping server label, yellow wall trim and point indicators. The largest accepted adaptive error was 2.19 px on A frame 3412 near the “Out” graphic. A rejected point is never filled by interpolation or emulator UV.

These are development sequences. The color transform and support were tested against the images and registration diagnostics. No emulator UV was used to choose tracker parameters. Repeated opening tosses, small far-court balls, a single service side and correlated frames limit generalization. The [reference projection](../milestone3/README.md) itself differed from independent manual annotations by 0.426 px on average. Errors here measure agreement with that projection. Absolute subpixel accuracy remains uncertain. The synthetic tests check subpixel motion, scale, temporary occlusion, competing peaks and terminal loss.

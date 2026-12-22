# Milestone 5 · Standalone TAPIR on Wii Sports Tennis

[Metal video](mps.mp4) · [CPU video](cpu.mp4) · [Frame results](results/frames.csv) · [Accuracy](results/accuracy.csv) · [Timing](results/timing.csv) · [Reproduction](#reproduce-on-this-mac)

**The original pretrained TAPIR passed 119 of 462 scored updates (25.76%).** The native MPS backend delivered 8.39× the warm inference throughput of the six-thread CPU with identical frame verdicts. Scale-adaptive DIC passed 447 updates (96.75%). The six TAPIR-only successes all came from the same two frames of a repeated serve overlay. These clips give little evidence of complementary performance during actual ball flight.

## Accuracy in original pixels

Coverage is the fraction of post-seed updates with an accepted position. Failure includes abstentions and accepted estimates more than 3 px from the reference. Mean, RMS and interpolated P95 are Euclidean errors over all accepted estimates, including outliers. D has images but no synchronized UV. It contributes to performance and coverage only.

| Run | Accepted | Coverage | Over 3 px | Passed | Failure | Mean px | RMS px | P95 px |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| MPS A | 40/154 | 25.97% | 6 | 34 | 77.92% | 4.456 | 9.574 | 28.239 |
| MPS B | 75/154 | 48.70% | 24 | 51 | 66.88% | 6.135 | 11.221 | 28.872 |
| MPS C | 59/154 | 38.31% | 25 | 34 | 77.92% | 48.680 | 82.708 | 164.859 |
| MPS A–C | 174/462 | 37.66% | 55 | 119 | 74.24% | 20.175 | 48.937 | 143.759 |
| CPU A–C | 174/462 | 37.66% | 55 | 119 | 74.24% | 20.176 | 48.937 | 143.763 |
| CPU and MPS D | 80/154 | 51.95% | — | — | — | — | — | — |

The leading problems were loss of correspondence around the strike and false acceptance on distant players. A and C have no pass after 3294. A abstains continuously from 3300. On C at 3346 the MPS estimate lands on the near-net player at approximately (303,178), 120.94 px from the ball. C reaches 170.17 px error. The MPS video shows this at 19.85 s. The training-size input makes very small targets challenging. This experiment does not isolate the effect of resolution from occlusion, motion or scene content.

### Where the trackers disagree

| M4 method | Both pass | DIC only | TAPIR only | Both fail | TAPIR accepted on DIC rejects | Correct on DIC rejects |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Scale-adaptive | 113 | 334 | 6 | 9 | 7/15 | 6/15 (40.0%) |
| Translation | 89 | 29 | 30 | 314 | 69/344 | 30/344 (8.72%) |

M4 had no accepted outliers. On the 15 adaptive rejects, TAPIR abstained eight times and returned one outlier in addition to six passes. Its seven accepted estimates have MPS mean 18.74 px, RMS 45.74 px and P95 85.22 px. All six passes were at 3267–3268 in A, B and C. TAPIR covered three of ten adaptive rejection intervals correctly and none of the other seven. Both trackers fail on nine frames. This is an offline comparison only.

### Occlusion and return to target

* **Observed overlaps.** Manual review of the unmarked PNGs identified the translucent Server label over 3267–3269. TAPIR stayed correct through 9/9 overlapping updates and the next 15/15. The ball-region RGB is identical across the three tosses. This tests continuity through partial interference, with no loss to recover from.
* **Stronger overlays.** In A the Out arrow covers part of the ball at 3411–3412. TAPIR was already abstaining and stayed so for the one remaining frame. In C the 2nd Bounce arrow overlaps at 3346–3349. TAPIR was already wrong, missed all four and had no subsequent pass in 64 images. Neither case establishes how often an initially correct track recovers from a full obstruction.
* **Model-declared gaps.** Of ten TAPIR abstention intervals, three extend to the end of a clip. All seven subsequent visible runs begin with an outlier. Only one returns within tolerance before the next gap. B abstains from 3312–3371, produces five outliers, then passes 21 consecutive frames at 3377–3397. A rejection is not evidence of physical occlusion.
* **Separate MPS occlusion control.** To start from a correct track, a fixed opaque gray rectangle (RGB 128) covers the toss on 3274–3278, using model-array rows 128–171 and columns 124–151. This box was chosen by inspection of the RGB images. Only the in-memory inputs changed. The original clips and primary scores are untouched. All three scored tracks passed immediately before the mask. The masked runs had ten abstentions and five outliers during the obstruction. They passed **0/15** of the first five clear updates versus **14/15** on the original clips. Only B ever returned within 3 px, at 3377, 98 frames after the first clear image. A and C never returned during 135 remaining frames. This is one repeated artificial obstruction. The full-clip model can change estimates even before the mask, so this is descriptive evidence with limited generality.

## Native performance

Three warm passes per clip across A–D, 12 timed 155-frame inferences per backend. An identical initialization and full clip are used for every trial. MPS took about **1.04 s per complete rally** plus 0.57 s to read and resize it. Neither backend emits online predictions.

| Measurement | ARM64 CPU | MPS |
| --- | ---: | ---: |
| Imports | 0.709 s | 0.700 s |
| Model and device setup after imports | 0.195 s | 0.167 s |
| Ready including imports | 0.904 s | 0.868 s |
| First A inference | 9.027 s | 1.257 s |
| Ready + A decode + first inference | 10.487 s | 2.687 s |
| Warm mean per clip | 8.727 s | 1.040 s |
| Mean / P95 ms per image | 56.31 / 57.24 | 6.71 / 7.11 |
| Frames per second, inference | 17.76 | 148.99 |
| Mean ms per image including decode | 59.90 | 10.41 |
| Peak process RSS | 1,414 MiB | 545 MiB |
| Sampled peak Metal driver allocation | — | 1,207 MiB |

On scored A–C alone, average inference was 56.49 ms per image on CPU and 6.76 ms on MPS. Repeated passes within each backend produced zero measured position or acceptance changes. Across backends the mean raw position difference was 0.0071 px and the maximum was 0.095 px.

Against the stock forward path, CPU peak RSS fell from 2,312 MiB by 39%, and sampled driver memory fell from 2,311 MiB by 48%. Stock CPU averaged 57.78 ms per image and stock MPS 6.47 ms. The lower-memory MPS path traded about 4% extra time for this reduction. Maximum raw position changes relative to stock were 0.062 px on CPU and 0.037 px on MPS. No pass, rejection or outlier label changed.

### Timing and memory method

Each backend ran separately with six intra-op threads and one inter-op thread. Metal required running outside the restricted shell. PyTorch's automatic MPS fallback was disabled. Decode, scheduling, metadata handling and final score conversion use the host. The timer includes input conversion, transfer, inference, return of the single track and confidence calculation, with MPS synchronization on both sides. PNG decode and resize are measured separately once per rally. File hashing, scoring, writing results and encoding videos are excluded.

Trial 0 is the first full inference on A in a fresh process. This measures first use in that process, with possible system cache effects. Trials 1–3 run the complete model again per clip, without reusing features. Only trial 1 is scored. Warm summaries use all measured passes. Per-frame timings divide clip durations by 155, including the query. P95 describes variation across those clip averages. Imports start at the first Python timer and exclude interpreter startup. Setup includes the checkpoint load, device transfer and query creation. Query feature extraction occurs inside inference. Offline TAPIR can use future frames throughout the clip. Its throughput cannot be interpreted as live single-frame latency.

The reduced-memory path uses the public feature-grid API on five images at a time. It preallocates a single pair of FP32 grids shared by initialization and refinement, then calls the original full-length query and trajectory methods. The standard forward path also encodes batches of five, but materializes whole-clip intermediates. [Agreement checks](results/agreement.csv) compare all 616 post-seed raw positions, including abstentions and D.

Process peaks are macOS `ru_maxrss` in MiB for the tracker, excluding the FFmpeg child. Metal driver allocation is sampled every 10 ms during inference, includes allocator caches and may miss short peaks. The two counters have different scopes and share unified memory. Do not add them.

### Reading the files

* [Frame table](results/frames.csv) contains one row per device, rally and image. `seed` is excluded from the denominator. `pass` requires an accepted estimate within 3 px inclusive. `outlier` is an accepted error over 3 px. `rejected` is an abstention. D is `unscored`. `raw_error_px` is a diagnostic only. The two DIC verdicts are attached after inference.
* [Accuracy](results/accuracy.csv), [complementary failures](results/complement.csv), [gaps](results/gaps.csv), [observed overlaps](results/occlusion.csv), [mask control](results/control.csv) and [control frames](results/control-frames.csv) keep the original and deliberately masked clips separate. The delay columns count from the first post-event image. Zero means immediate success, blank means none observed, and the three-frame column requires three consecutive passes. For a TAPIR rejection run the search stops at its next abstention.
* [CPU trials](results/cpu-times.csv), [MPS trials](results/mps-times.csv), [timing](results/timing.csv), [CPU resources](results/cpu-resources.csv) and [MPS resources](results/mps-resources.csv) retain the raw timings and memory counters.
* The two 20 fps videos show A, B, C and D from 0, 7.75, 15.50 and 23.25 seconds. Each keeps the original 640×456 image unchanged in size. Cyan crosses mark accepted estimates or the seed. Pink rings mark post-run UV. The 8× inset follows the reference where available, or the estimate for D. An accepted estimate can still fail the error check. The controls are excluded from these videos.

## Reproduce on this Mac

Run these commands from the project root in a native Terminal with access to Metal. They regenerate only Milestone 5 files. The first command checks the cached model and four PyTorch source files. A clean build also needs network access.

```sh
rtk proxy sh milestone5/setup.sh
rtk proxy python3 -IB milestone5/track.py cpu 3
rtk proxy python3 -IB milestone5/track.py mps 3
rtk proxy python3 -IB milestone5/track.py mps 1 --mask
rtk proxy sh -c 'cd milestone5/results && shasum -a 256 cpu.csv mps.csv masked-mps.csv > tracks.sha256'
rtk proxy python3 -IB milestone5/score.py
rtk proxy python3 -IB milestone5/check.py
rtk proxy python3 -IB milestone5/diagnostics.py
```

For a quick rerun use one repeat on each backend. To reproduce the additional stock forward comparison, run the following before scoring. Its outputs live under [results/reference](results/reference), separate from the reduced-memory results. In this folder “reference” means the upstream model execution.

```sh
rtk proxy python3 -IB milestone5/track.py cpu 3 --reference
rtk proxy python3 -IB milestone5/track.py mps 3 --reference
rtk proxy python3 -IB milestone5/track.py mps 1 --mask --reference
rtk proxy sh -c 'cd milestone5/results/reference && shasum -a 256 cpu.csv mps.csv masked-mps.csv > tracks.sha256'
```

Tested on an Apple M3 Pro, 6 performance and 6 efficiency cores, 18 GB shared memory, macOS 26.7.3, native Python 3.14.4, PyTorch 2.15.0 and FFmpeg 8.0 with libass and libx264. The installed Python packages were cloned locally with APFS copy-on-write into the ignored `build/m5/py` directory from an existing ARM64 environment. Runtime depends only on the project copy. [setup.sh](setup.sh) provides a fresh install path using [pinned packages](requirements.txt) and the exact TAPNet archive without its JAX and training dependencies. The cached path was tested here. The fresh pip download path was not exercised.

## Image-only protocol

* [track.py](track.py) uses the original PNGs in Milestone 3 rallies A–C and the older Milestone 2 clip D. Each clip starts on the same manual query as [Milestone 4](../milestone4/README.md), frame 3259 at pixel (344, 370), through 3413 inclusive. Each inference receives a 155-frame RGB tensor and one query. There is no DIC input, emulator data, manual restart, trajectory filter, or training. All frames after the query are evaluated, including late failures and partial occlusions.
* The model is [Google DeepMind's original offline TAPIR](https://github.com/google-deepmind/tapnet#checkpoints) with [panning weights](https://storage.googleapis.com/dm-tapnet/tapir_checkpoint_panning.pt), [pinned PyTorch implementation](https://github.com/google-deepmind/tapnet/tree/ceedd60bb9f6c9f7c74796e4445aff6c6ddf7c9b/tapnet/torch), [model hashes](model.sha256), FP32, pyramid level 0, no extra convolutions, one 256×256 refinement resolution and four refinement iterations. All 188 state entries load strictly. The download MD5 matched the storage header. The original model and checkpoints remain unmodified.
* FFmpeg decodes and bilinearly scales into a reusable 29.06 MiB bytearray. Torch wraps those bytes directly. RGB is normalized in place after conversion to float32. TAPIR uses continuous edge coordinates. For integer-centered source pixels the query is `[0, (v+0.5)×256/456, (u+0.5)×256/640]`. Recover `u=x×640/256−0.5` and `v=y×456/256−0.5` with no clipping or rounding. [check.py](check.py) tested the FFmpeg mapping with three bright squares, including the seed location, with maximum centroid error 0.015 px. This checks geometry only. A tiny far-court ball can still lose much of its appearance during downsampling.
* The [published visibility rule](https://github.com/google-deepmind/tapnet/blob/main/colabs/torch_tapir_demo.ipynb) accepts a point when `(1−sigmoid(occlusion)) × (1−sigmoid(expected_dist)) > 0.5`. The score has no calibration against the 3 px tennis tolerance. Raw positions and both logits are stored even on abstentions. Only accepted positions populate u and v after the seed.
* The image-only processes exit before [score.py](score.py) verifies the frozen prediction digests, compares hashes of the decoded streams and joins Milestone 4's frozen DIC runs to the Milestone 3 projection by PNG, frame ID and XFB ticks. [check.py](check.py) separately checks every row against the Milestone 4 evaluation export. The emulator projection is an independent reference with its own uncertainty, about 0.43 px mean discrepancy against manual labels in [Milestone 3](../milestone3/README.md).

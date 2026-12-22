# RL-1 · Image-only tennis observations

[RL-0](../rl0/README.md) still owns the savestate, controller and calibrated RGB callback. [Tennis](environment.py) installs one native vision stream through its tracker factory. Every image goes through that stream, including each VI inside a swing or neutral hold. Only the current observation survives. A reset destroys the previous stream, including the initial candidate pool, frozen tracker, high-water marks and polynomial history.

## Run on this Mac

From the repository root, run the two-episode example or the validation session.

```sh
rtk proxy sh rl1/run.sh demo
rtk proxy sh rl1/run.sh validate
```

The launcher checks the vision directory against `vision-v1.0` and verifies the frozen hashes. It builds an ARM64 CPython 3.14 extension in `build/rl1/` with existing Clang and Python headers, then delegates to the unchanged RL-0 batch launcher. This requires the configured game, Dolphin build and macOS Metal graphics session. Dolphin opens its usual render surface. There is no added GUI or screen capture.

The demo runs without telemetry or recording. Validation writes numeric traces into a new `build/rl0/run.XXXXXXXX/`. It reports image hash differences separately from exact observation and metadata replay. A wrong or missing initial seed, a broken state or timing invariant, or a differing replayed vector or metadata fails the check. See [results](RESULTS.md).

## Interface

Copy the imports and path setup from [example.py](example.py) for a custom embedded script. After `rtk proxy sh rl1/build.sh`, launch it with `rtk proxy sh rl0/run.sh path/from/root.py`.

```python
async def play(env):
    obs = await env.reset()
    obs = await env.step(frames=20)
    obs = await env.step(SWING)
    print(obs.episode, obs.frame_id, obs.source_vi, obs.source, obs.vector)

Tennis().run(play)
```

The coroutine and control durations follow RL-0. Each return contains `episode, frame_id, xfb_ticks, source_vi, delivery_vi, source, vector`. Frame IDs rewind between episodes. `source` names the type of tracker output and is diagnostic metadata. The 12 numbers in `vector` are the policy input. There are no pixels, emulator memory values, camera transforms, command history or host timing measurements in that vector.

| Zero-based index | Value |
|---|---|
| 0–2 | u / 640, v / 456, estimated diameter / 640 |
| 3–5 | First derivatives of those quantities, per emulated second |
| 6–7 | Second derivatives of normalized u and v, per emulated second squared |
| 8–10 | One-hot tracking, uncertain, searching |
| 11 | One if the current seven-measurement fit is available |

Pixel centers start at (0,0) at top left. Positive u is right and positive v is down. Diameter is the frozen tracker's isotropic scale estimate. Zero diameter indicates no current position. A zero validity bit describes derivatives only. A stationary measurement can have valid zero derivatives.

## Initialization and history

* The [native adapter](vision.cpp) calls the existing full-image `Finder` with the original fallback RGB thresholds, nine possible radii and a bounded 24-candidate pool. Its first search has no previous ball location. The frozen linker's short-gap spatial prior is disabled with its long-loss value. It requires a unique moving chain across at least three frames. Ambiguity, overflow, a stationary distractor or incomplete template support leaves the observation searching.
* Only a candidate with radius 4.5–8.7 px is used to initialize the fixed near-ball template. The current image and rounded candidate center enter `tennis::Tracker::update`. No region, seed coordinate, VI number or telemetry guides the choice. The initialization finder is released on success. Subsequent recovery belongs entirely to the frozen tracker.
* While searching before initialization or during an abstention, all eight continuous entries are zero. A `verified` extrapolation retains position and estimated size with the uncertain state and zero derivatives. Both cases erase history. A `seed` or `reinit` starts a new history with that point. `measured` and `continued` contribute direct image observations. Fewer than seven consecutive measurements give zero derivatives and invalid kinematics. Out-of-order, skipped or malformed input fails the stream.
* [Kinematics](kinematics.h) fits a quadratic independently to each normalized component using the seven most recent measured XFB times. At the newest image, time is zero. In seconds, the slope is b and acceleration is 2c for a + bt + ct². The code rescales the actual tick offsets by 60 / 729,000,000 for conditioning and converts the derivatives back to seconds. No assumed constant frame interval, forward images or wall clock enters the fit. Geometry is the current observation, without fit smoothing.
* The native bridge borrows the immutable RL-0 RGB bytes. It holds no image queue. The initializer keeps a fixed mask, flood-fill scratch and one previous candidate pool. The frozen tracker has its own bounded search storage. Only the validation harness buffers per-frame timing numbers.

## Offline checks

```sh
rtk proxy sh rl1/build.sh
rtk proxy /usr/bin/clang++ -arch arm64 -std=c++17 -O3 -Ivision rl1/test.cpp -o build/rl1/test
rtk proxy build/rl1/test
rtk proxy python3.14 -B rl1/test.py
rtk proxy python3 -B rl1/report.py rl1/results/boot1 rl1/results/boot2 rl1/results/boot3
```

The first tests cover synthetic irregular-clock motion, reset barriers, ambiguity, stationary and moving objects, malformed images and replayed IDs. The report also accepts fresh validation directories. The compressed CSVs contain only numerical references, frame hashes, observations and timings.

The separate optional command `rtk proxy python3.14 -B archive/rl/rl1/starts.py` checks startup on the original 44 M7.3 clips. It requires the existing local FFmpeg, recordings and labels. The live launcher and normal validation need none of those archives.

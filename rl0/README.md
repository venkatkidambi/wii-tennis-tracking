# RL-0 · Wii Sports Tennis

## Run

From the repository root on the configured Apple Silicon Mac, run

```sh
rtk proxy sh rl0/run.sh
```

This uses the [existing ARM64 build](../emulator/README.md), the same USA Rev 1 game path as M8, Metal at 1× native resolution, single-core emulation, VSync off and speed uncapped. Each batch run opens Dolphin's own render surface and creates an isolated user directory under `build/rl0/run.XXXXXXXX/`. No overlay, desktop capture, game-memory API or external controller is used. Leave the batch render window running until it exits. The default validation builds a small ARM64 Python binding to the hash-checked, frozen tracker with the existing Clang and Python 3.14 headers.

RL-0 forces nearest-neighbor texture filtering for repeatable Metal output. This can change fine detail compared with M8. The SD card is disabled. A sparse file prevents Dolphin's state loader from formatting 128 MiB on every boot. Both changes apply only inside this launcher.

The launcher prints the output directory. Expect `RL0_COMPLETE` at script exit and `RL0_PASS` after the offline checks. To recheck an existing run, replace `RUN` with its directory name.

```sh
rtk proxy python3 -B rl0/report.py build/rl0/RUN
```

`frames.csv` contains timing, readback and full RGB SHA-256 digests during correctness trials. `timings.csv` contains reset and step durations. `run.csv` contains architecture, snapshot size and process peak RSS. The environment retains one in-memory checkpoint. No savestate or RGB recording is written by the scripts.

## Use reset and step

Run two episodes without the validation binding or CSV logging with `rtk proxy sh rl0/run.sh rl0/example.py`. Supply a different repository-relative script path to run your own rollout. The [example](example.py) imports `Tennis`, `SWING` and `RETURN` from `rl0.environment`.

```python
async def play(env):
    for _ in range(2):
        first = await env.reset()
        obs = await env.step()             # one neutral VI
        obs = await env.step(frames=19)    # neutral through delivery VI 3330
        obs = await env.step(SWING)        # 13 samples
        obs = await env.step(frames=75)
        obs = await env.step(RETURN)       # 12 samples
        print(first.episode, first.frame_id, obs.frame_id, obs.source_vi, obs.delivery_vi)

Tennis().run(play)
```

Use one rollout per process. The coroutine runs synchronously on Dolphin's emulation thread. Only await `reset()` and `step()` here. The emulator cannot advance while the caller decides. Returning from the rollout exits this batch session. A neutral hold accepts any positive integer. Each fixed swing is one indivisible command. Both replay the [existing guest waveform](../benchmarks/guest.py) with sample k starting at zero, v = 32 sin(1.2 k) and acceleration (v, v, v + 8). Neutral is (0, 0, 9.80665). Both keep all buttons released and the pointer centered.

Each observation is `(episode, frame_id, xfb_ticks, source_vi, delivery_vi, rgb)`. RGB is immutable packed 640 × 456 × 3 bytes from the native callback. Use the episode and frame ID together because IDs rewind. A command lasting N video interrupts (VIs) advances exactly N boundaries. Only the final observation is returned. Intermediate callbacks are checked and released. There is no RGB queue or extra image copy in Python. The timestamp history holds at most eight entries.

## Timing and reset

* The [scripted guest path](../benchmarks/guest.py) tosses at VI 3300. The checkpoint is taken once at VI 3308 before the swing. Every reset loads these same bytes, including the first reset. A new boot creates a new checkpoint.
* Loading inside Dolphin's VI callback leaves its local scheduling lateness on the stack. While waiting to load, the environment applies neutral input and withholds old observations. It waits for zero lateness, measured as the current CPU tick minus the last delivered XFB tick minus the two-field NTSC interval of 24,324,300 ticks. A 240-VI limit bounds the wait. This calibration is specific to RSPE01 and these settings.
* Reset clears pending inputs, observation history and the old tracker. A supplied `tracker_factory` creates a fresh unseeded stream. The frozen tracker's own reset retains its highest frame ID. [Validation](validate.py) therefore creates a new native tracker each episode and checks idle abstention, duplicate rejection and acceptance after a rewind. RGB-only calls have no tracker. No coordinates are seeded automatically.
* The restored clock must match the saved clock. Two callbacks are discarded for buffered pixels and the interrupted VI's timestamp. The first observation comes from VI 3309 and is delivered at VI 3310. The [existing matcher](../acquisition/frames.py) checks dimensions, consecutive VIs and a scheduled XFB tick 0–9,999 ticks before or at the source CPU sample.
* At delivery D the newest available image is from D−1. Each input sample is installed at D after confirming the CPU tick has not advanced. The next callback checks the last acceleration, buttons and pointer polled by Felk. It delivers the image sourced at D, whose XFB had already been submitted when the action was chosen. Visual consequences can arrive several VIs later. Identical neutral values cannot distinguish repeated polls from an unchanged last value.
* A missing callback, unexpected ID, bad timestamp, wrong readback or failed restore stops the batch. No missing RGB is replaced with cached data.

See [measurements and limitations](RESULTS.md).

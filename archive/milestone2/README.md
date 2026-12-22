# Rendered tennis frames and memory telemetry

The [sequence](sequence/frames) has 180 lossless 640×456 RGB8 PNGs and [180 matching telemetry rows](sequence/telemetry.csv), about three seconds of game time. The serve, far-court bounce and return are included. The raw XFB pixels have no display aspect correction. The stored run is `record.T2dS60xi`.

**Use `xyz_vi` for the ball position.** In this experiment it was two fields earlier than `source_vi` and three earlier than the Python RGB delivery. The timestamps establish which framebuffer was read. The game-to-image delay is an experimental calibration for this setup.

## Run on this Mac

From the project root, the existing capture app can run directly.

```sh
rtk proxy ./run-capture.sh record
```

The script uses the existing Wii Sports USA revision 1 RVZ. An explicit path also works.

```sh
rtk proxy ./run-capture.sh record "$HOME/Documents/Emulation/Wii:Gamecube/Wii Sports (USA) (Rev 1).rvz"
```

Each invocation prints a fresh directory under `build/m2/`. This DolphinQt build runs in batch mode with a new disposable profile, Metal, one CPU/GPU emulation thread, 1× internal resolution, early XFB output, immediate XFB disabled, VSync off, duplicate skipping off, muted audio and uncapped speed. The existing Dolphin window may be visible during the run. All input comes from [capture.py](../capture.py). The game is read from the original disc image.

The runner checks the result after Dolphin exits. Look for exit status 0, `CAPTURE_PASS`, 180 synchronized rows and 180 PNG matches. A rejected run can leave raw diagnostics. Only use a verified `telemetry.csv`. Paths in the CSV are relative to that file. The following commands recheck the saved files, repeat the two-field swing intervention, test legacy callbacks during boot and repeat the performance comparison.

```sh
rtk proxy python3 milestone2/check.py milestone2/sequence milestone2/startup
rtk proxy env SWING=30 ./run-capture.sh probe
rtk proxy ./run-capture.sh startup
rtk proxy ./run-capture.sh record
rtk proxy ./run-capture.sh baseline
rtk proxy ./run-capture.sh acquire
rtk proxy ./run-capture.sh acquire
rtk proxy ./run-capture.sh baseline
rtk proxy ./run-capture.sh record
```

Allow roughly 30 seconds per tennis boot on this Mac. Each full recording needs about 128 MiB. `probe` saves 37 images near the toss, strike and bounce. `acquire` and `baseline` save no images. The default swing is +32. The launcher uses Felk's single-script mode for this process because the default subinterpreter disables Python threads. No global settings change.

To rebuild, use `rtk proxy ./build-capture.sh`. The [script](../build-capture.sh) uses an APFS copy-on-write clone of the prepared [Felk checkout](../README.md) under `build/m2/felk-dolphin`, reuses the same local dependencies and ARM64 build settings and signs a separate `local.felk.capture` bundle. The base checkout, launcher and both existing user profiles stay separate.

## Why the small [patch](frame-info.patch) is needed

* In this fork `Core::OnFrameBegin` emits `on_frameadvance` in `VideoInterfaceManager::BeginField`. With early output enabled the VI submits its external framebuffer (XFB) after the callback. The image can contain gameplay from an earlier field.
* `Presenter::ViSwap` advances its counter only on a changed XFB identity. `ProcessFrameDumping` passes the resulting count and VI ticks to `FrameDumper`. Raw XFB resolution avoids the aspect correction and scaling pass. Metal blits the texture into an already mapped staging buffer. `FlushFrameDump` waits for completion and swaps the two buffers on the after-frame event. A synchronous swap in `Video_OutputXFB` can therefore read an older buffer.
* Felk's existing `on_framedrawn(width, height, rgb)` makes one packed RGB8 copy from the mapped RGBA rows. It drops frame metadata. Screenshots share the dump machinery and use a separate file-writing path. Neither gives Python the identity needed for this join. No desktop, overlays, window contents or screen recording APIs are involved.
* The no-FFmpeg version of `FetchState` returned an empty struct. The patch keeps the original ticks and number with the staged image and passes them through `FrameDrawn`. An optional `event.on_framedrawn_with_info(callback)` adds `frame_id, xfb_ticks` after the same three arguments. The old callback and coroutine signatures are unchanged. `event.vi_info()` returns Dolphin's Movie field count and current CPU tick. No video encoder or additional library is required.
* The dumper number is one-based relative to the zero-based presenter frame count. Pair it with the emulated XFB tick and the run directory for identity. Each VI sample uses the three big-endian float32s at `0x9213AC30/34/38` from [Milestone 1](../milestone1/README.md). The script verifies the disc header, object back-reference and both type words and checks the serve trajectory. It never writes guest memory.

## Synchronization evidence

1. [Memory samples](sequence/samples.csv) log the absolute VI field counter, CPU tick and host monotonic time at each advance. Offset zero is the A press at callback 3300. [Readbacks](sequence/draws.csv) log the frame count and scheduled tick carried with each buffer. The bounded join looks back up to seven prior fields for CPU ticks in the interval from the scheduled tick through 9,999 ticks later. [The checker](check.py) independently requires a unique match over the entire sample table. In the saved interval the residual was 0–128 ticks and consecutive VIs were over 12.13 million ticks apart. All 180 images arrived one VI after their source. The frame IDs ran from 3234 to 3413 with distinct RGB checksums and zero adjacent byte-identical pairs.
2. The [startup control](startup/startup.csv) registered both callbacks. Of 480 advances, the first delivery came on callback 42. All 439 delivered buffers matched the legacy API byte for byte. Even with 439 distinct IDs and ticks, 377 buffers matched the preceding RGB exactly. A new ID alone does not establish motion or unique pixels.
3. [Fixed-pixel checks](calibration.csv) used top-left, zero-based coordinates selected from a separate raw-resolution probe. Release is the first Y above 5, departure the first Z drop over one unit. At release, red at (345,370) rose from 119 to 255. At departure the apex pixel (346,228) lost the ball, (337,223) gained it, and the former shadow pixel (344,407) brightened. The checker requires all three changes at the same field, with the same lag as the toss. It derives no XYZ from pixels.

| Input or event | Memory offset | XFB source offset | RGB delivery offset |
| --- | ---: | ---: | ---: |
| Toss, both swing timings | +2 | +4 | +5 |
| Swing at +30, departure | +38 | +40 | +41 |
| Swing at +32, departure, both recordings | +40 | +42 | +43 |

In the saved sequence, [3296](sequence/frames/003296-40592438172.png) still shows the ball at the apex. [3297](sequence/frames/003297-40604623488.png) shows the departure. It was submitted at VI 3342, delivered at 3343 and pairs with XYZ from 3340. Near the far-court [bounce](sequence/frames/003323-40920839388.png), Y reaches 1.773 at +66. The [opponent's racket contact](sequence/frames/003339-41115433788.png) coincides with minimum Z at +82. Z crosses back through zero at +134.

The CSV stores XYZ in game units, with lateral X, upward Y and court-depth Z. `serve_offset` refers to the XYZ sample. Pre-release rows describe the held state, which can be hidden. Visual checks at selected events support the lag through this rally. They do not independently prove every intermediate pose. The checker rejects gaps, in-flight repeats and failed landmarks. Recalibrate for other game revisions, presentation settings, replays or scenes. Opponents and returns can vary across boots.

## Performance on the M3 Pro

[Six runs](benchmarks.csv) used the same input schedule and a 180-field window from −20 through +159 after starting capture at −80. Rates use total fields divided by total measured wall time per mode. Latency percentiles pool both runs. Peak RSS covers the whole Dolphin process through the end of the experiment, including boot. It varied enough that the differences cannot isolate the recorder's memory cost.

| Mode | Fields/s | Source VI to RGB, median / p95 | Peak RSS, MiB | Extra elapsed time |
| --- | ---: | ---: | ---: | ---: |
| Memory and field metadata | 119.67 | — | 603.9–605.3 | Reference |
| RGB acquisition and checks | 119.68 | 12.21 / 13.76 ms | 608.4–608.8 | −0.01% |
| RGB and PNG writes | 118.85 | 12.50 / 13.47 ms | 504.5–600.8 | +0.69% |

Acquisition delivered one RGB image per measured field in both runs. The source-to-RGB measurement includes emulator work, buffering, Metal waiting and the packed RGB copy. Median time from the **delivery** field's advance to RGB was 4.07 ms for acquisition and 4.05 ms for recording. These are wall times, not isolated GPU timings. Acquisition-only slowdown was below run-to-run variation. The near-120 Hz throughput may reflect presentation pacing even with the emulator limiter and VSync disabled. This short test does not establish sustained maximum throughput.

Two standard-library workers compress PNGs at zlib level 1. At most three jobs hold RGB references and reuse three 875,976-byte scanline buffers. Saturation blocks the callback. No movie-length pixel array accumulates. The recording measurement includes draining the queue (9.7–10.6 ms), buffered file writes and closes. It excludes the later CSV export, offline decoding and storage durability flush. The saved PNGs total 128.07 MiB. Every PNG's chunk CRCs and decompressed RGB checksum were checked against the capture log.

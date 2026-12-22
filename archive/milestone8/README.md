# Milestone 8 · Live tennis tracking on Apple Silicon

The original M2 Dolphin Metal app still runs the game. A small nonactivating panel in the same process displays the 640×456 callback image with the frozen M7.2 combined tracker's result drawn on that image. Move the panel by its title bar. The game window remains the controller target.

![Live callback with a measured position](evidence/measured-3275.png)

### Launch

Start in the project root on this Mac. Each command verifies the M7.2 and M7.3 manifests, builds only the ARM64 extension with the installed Apple Clang and Homebrew Python 3.14 headers, and runs the existing M2 Dolphin. No package installation or emulator rebuild is required. Close the running game before launching another mode.

```sh
cd /Users/venkatanathankidambi/Documents/Code/wii-tennis-tracking
rtk proxy sh milestone8/launch.sh play
```

Choose Tennis in Wii Sports and start a point normally. **Click once in the panel to hold the next eligible frame**, then click the center of the ball on the held image within ten seconds. Aim for a clear near-side toss with a ball about 13 pixels across. The first click arms selection, so wait for “Select ball center” before the second click. The held image is the exact RGB seed. The emulator waits during selection only. A timeout cancels and resumes. **Right-click** in the panel to cancel or clear tracking. Seed again after a cut, a source gap, a false lock or a new point. Use Dolphin's Stop or quit to exit.

Play uses a fresh profile with a copy of the project's keyboard/mouse bindings and the extension disabled. The current mapping uses left/right mouse for A/B and middle mouse for shake. To use a different working Wii Remote mapping, set `M8_WIIMOTE_INI` to the absolute path of its WiimoteNew.ini before launch. The launcher copies it into the fresh profile. Your existing saves, NAND, game image and original INIs stay untouched. This does not import the Miis or progress of a separate Dolphin installation.

| Command from project root | Behavior |
|---|---|
| `rtk proxy sh milestone8/launch.sh demo` | Muted guest route into Tennis at 1×. Starts with the original M7 B1 manual query (344, 370) at delivery 3305. No interaction required. |
| `rtk proxy sh milestone8/launch.sh manual` | Same route with the toss held for your center click. |
| `rtk proxy sh milestone8/launch.sh play` | Free play with normal controller input and sound. No scripted buttons or initial position. |
| `rtk proxy sh milestone8/launch.sh validate` | Separate instrumented guest test. Exercises the mouse handler with a panel-local scripted click. Saves bounded reference data, result tables and diagnostic stills for offline scoring. |

The scripted routes take about 55 seconds to reach the toss. They continue for about nine seconds after the query and exit. The panel starts receiving images shortly before the toss in these modes. Play listens from startup and ignores other image sizes. Each run prints its unique directory under `build/m8` for the disposable Dolphin profile and log. Normal play, demo and manual modes require no video, image or telemetry files.

### Reading the overlay

- The header shows the source frame number, tracker phase, output source, estimated diameter and native tracker time for this image. Time includes the DIC and recovery decision. Display costs are measured separately below.
- Cyan marks show the seed, accepted DIC measurements, confirmed RGB restarts or continuations. Yellow denotes a visually verified motion prediction. **Uncertain** can include a verified prediction. **Abstain** always removes the center, diameter and trail. The new trail begins with the next accepted output.
- The circle diameter is 2 × 6.6 × the current scale, in original pixels. Motion predictions retain the last fitted scale. This is an apparent-size estimate anchored to the manual seed, without independent size calibration. The line spans at most 12 successive outputs.
- [Abstention](evidence/abstain-3388.png), [confirmed restart](evidence/reinit-3462.png) and [continuation](evidence/continued-3463.png) show the exact compositing routine rerun on validation buffers. These are pre-display diagnostics. They cannot prove physical scanout.

### Synchronization and bounded work

A VI is one emulated video interval. M2's `Presenter::ViSwap` presents the game before the asynchronous dump is delivered to `event.on_framedrawn_with_info`. The callback carries the previous XFB. Drawing through Dolphin's subsequent UI pass would shift the overlay. [live.py](live.py) checks 640×456 RGB24, source/next VI adjacency and the scheduled XFB tick against the source CPU tick within the M2 tolerance of 10,000 ticks. The native bridge rejects non-increasing frame IDs, ticks or VIs. A gap discards the old tracker and requires a fresh seed. Save-state rewind and source-counter resets require relaunch.

[build.sh](build.sh) includes the verified M7.2 translation unit up to its CLI entry point. [live.mm](live.mm) calls `Engine<true,true>` synchronously on the immutable Python byte payload. No frame queue, Python image conversion or tracking thread sits between acquisition and the update. The normal path keeps eight recent VI timestamps, a single tracker, a 12-point trail and two 640×456×4 shared Metal buffers (2.23 MiB total). The M2 callback already packs RGB24 from its staging texture. One further pass converts RGB24 to BGRA in a reusable display buffer. Core Graphics draws there, then a Metal blit copies the annotated buffer to a drawable. The tracker cannot see those writes.

One pending display packet can be superseded by a newer complete image and result. In-flight GPU buffers stay reserved until completion. When both are busy, tracking continues and display work can be skipped. Work older than 75 ms at drawable acquisition is discarded. The panel covers a stalled image after 200 ms plus up to one 50 ms timer period, except for intentional selection. The native timer and display depend on the macOS main loop. Hardware and compositor queues are outside the two-buffer limit.

### Gameplay benchmark

Two independent boots per mode and speed, in baseline / live / live / baseline order. Each timed window spans 480 VIs from delivery 3305 through 3784. Both modes use the existing M2 Metal binary, native resolution, single-core emulation, VSync off, the same scripted guest inputs, clock and resource sampling. The baseline has no RGB listener, tracker instance or panel. Its scripting harness loads the measurement extension. These measurements compare against unmodified rendering under the same harness. Menus and the post-window drain are excluded from timing. Ground truth, stills, input holds and file encoding are disabled in both conditions.

| Speed | Mode | VI/s | Process CPU | Device GPU | Peak RSS MiB | GPU completed / Metal presented |
|---|---|---:|---:|---:|---:|---:|
| 1× | Baseline | 59.945 | 36.86% | 28.87% | 545.1 | — |
| 1× | Live | 59.946 | 39.92% | 31.48% | 561.6 | 960 / 956 |
| Uncapped | Baseline | 118.237 | 55.33% | 43.17% | 597.5 | — |
| Uncapped | Live | 119.313 | 61.88% | 39.26% | 603.8 | 960 / 548 |

Each live speed processed 960/960 scheduled frames. No invalid frames, ID gaps, queue losses or incomplete GPU transfers occurred. At 1×, 4 of 960 presentations were skipped or unconfirmed (0.42%). Uncapped, 412 of 960 were skipped or unconfirmed (42.92%). Two different drawables, 3409 and 3410 in the second normal-speed run, shared a Metal timestamp. The 956 positive notifications therefore represent 955 distinct presentation times. Five of 960 images (0.52%) lack a distinct time if the pair counts once. The timestamps do not establish how many physical refreshes showed unique images. These counts refer to the annotated surface. The baseline has no annotated surface and no frame-level presentation probes in Dolphin.

Normal-speed throughput changed by 0.001%. Uncapped throughput changed by 0.91%. The samples are short, player rosters and post-point activity vary between boots, and the display can limit the uncapped run. There is no resolved throughput penalty in this setup. CPU time and the extra render pass still have a cost.

CPU uses wall-normalized process user plus system time. 100% represents one CPU core. The GPU column averages 80 AGX device-utilization samples per run, one every six VIs. Other applications and displays contribute to it. The Metal blit below measures the panel command buffer directly. RSS is the mean of the process high-water marks through the end of the timed windows, including startup. It cannot isolate the tracker allocation. [Per-boot results](results/runs.csv) · [Grouped results](results/summary.csv)

### Latency

Times are **mean / median / P95 in ms**, pooled over both live boots per speed. [Complete distributions by metric and output phase](results/latency.csv) include sample counts and maxima.

| Interval | 1× | Uncapped |
|---|---:|---:|
| Frozen tracker | 0.130 / 0.055 / 0.526 | 0.147 / 0.051 / 0.448 |
| Source VI to RGB callback | 17.080 / 17.066 / 18.210 | 12.151 / 12.196 / 13.376 |
| Callback entry to native return | 0.303 / 0.241 / 0.626 | 0.285 / 0.211 / 0.545 |
| Callback to GPU completion | 0.813 / 0.810 / 1.127 | 0.871 / 0.785 / 1.488 |
| Source VI to GPU completion | 17.894 / 17.876 / 19.056 | 13.022 / 12.983 / 14.224 |
| Callback to presentation | 33.462 / 36.394 / 40.267 | 26.626 / 36.311 / 39.702 |
| Source VI to presentation | 50.535 / 53.441 / 57.384 | 38.889 / 48.740 / 52.197 |
| Metal blit GPU duration | 0.049 / 0.037 / 0.144 | 0.068 / 0.035 / 0.245 |

The origin is the source VI's frame-advance clock, one VI before RGB delivery. Python's monotonic clock and Metal timestamps use the host timebase. Each GPU timing belongs to that frame's submitted drawable. End-to-end presentation latency includes compositor delay and uses only positive Metal `presentedTime` values. This measures software presentation and excludes physical scanout and controller input latency. A handler with time zero is unconfirmed. All timed live boots reported the Dell U2719D. The separate accuracy run was on a Sidecar screen with zero presentation timestamps, so it contributes no display latency estimates.

### Validation

[parity.py](parity.py) reproduced all 3,692 states, sources and coordinates to the archived output precision on the 16 M7 clips. All 125 abstentions returned no geometry or trail. A byte comparison below the HUD found zero marked pixels on those frames, and the incoming RGB checksums stayed unchanged. Tests also rejected duplicate and regressing IDs, ticks and VI numbers, a malformed buffer and a border seed. Skipping a frame invalidated the old track. The archived M7.2 code and binary, M2 Dolphin executable, prior preservation manifest and all 66 M7.3 recording/telemetry hashes passed.

The separate [validation run](results/validate-0.0.7KEWYeZG/frames.csv) held frame 3259 and delivered a synthetic mouse-down to the native view at (344, 370). No OS input was injected. The frame was held for about 351 ms. Its first update was (344.25, 362.41). This tests the held-frame click path and coordinate mapping. A 4,100-tick simulated play-mode check kept only eight VI timestamps, without injected controls, telemetry rows, reference imports or frame files. A human-operated free-play match and physical Wii Remote were not tested. The scripted runs used the same settings and controller schedule, with varying opponents and rally lengths. The test establishes integration on this Mac, without a new held-out accuracy claim.

Only `validate` imports [reference.py](reference.py). This collects telemetry as a separate sink with no return path into the tracker. [report.py](report.py) joins the logged source VI minus two to the M3 world, camera, projection and viewport after exit. It checks game revision, object identity and camera copies via the reference flag, validates the viewport and perspective form, and scores accepted outputs with M7's inclusive 3 px threshold.

| Validation window | Correct | Wrong | Abstained | Excluded |
|---|---:|---:|---:|---:|
| Through frame 3685 before the first invalid camera | 387 | 0 | 39 | 1 seed |
| All 480 callbacks, including the transition | 387 | 0 | 59 | 1 seed + 33 invalid |

[Frame-level errors](results/validation.csv) and [summary](results/accuracy.csv) show **86.77% success and coverage** over 446 scorable nonseed frames. Mean / RMS / P95 / maximum error among accepted outputs was **0.320 / 0.383 / 0.723 / 1.388 px**. There were 380 correct DIC measurements, two verified predictions, four confirmed restarts and one continuation. The pre-transition fraction was 387/426 (90.85%). The transition invalidated 33 references including 14 emissions whose correctness is unknown. The last 20 valid frames were abstentions. Projection alone does not establish visibility, live-ball status or identity through a replay. Tracking stays image-only through these changes, so a reset can still be necessary.

### Reproduce the checks

Run from the repository root. Use an unobscured local display for presentation timings. The following starts nine serial isolated boots, including the separate validation run. It saves new uniquely named directories. The benchmark logs numerical data after timing. Only the validation boot saves a few diagnostic BGRA stills.

```sh
rtk proxy sh milestone8/build.sh
rtk proxy python3 -B milestone8/parity.py
rtk proxy sh milestone8/bench.sh all | rtk proxy tee build/m8/last-batch.log
rtk proxy sh -c 'python3 -B milestone8/report.py "build/m8/report-$(date +%s)" $(grep "^$PWD/build/m8/" build/m8/last-batch.log)'
```

Use `fast`, `capped` or `validate` in place of `all` for individual parts. The archived batch used the same fast and capped protocols. The first normal-speed baseline was rerun after a launcher edit interrupted its shell, and its incomplete session is excluded. The four final normal-speed runs used the same unchanged files. The initial presentation probes are excluded too.

To recompute just the published tables without Dolphin or game data, run the following once with a fresh output directory. The input CSVs are archived alongside the tables.

```sh
rtk proxy sh -c 'python3 -B milestone8/report.py build/m8/rescore milestone8/results/validate-* milestone8/results/baseline-* milestone8/results/bench-*'
```

To export one of the optional raw stills, use the previously installed FFmpeg with the path printed by the validation command, substituting its actual frame number.

```sh
rtk proxy ffmpeg -v error -f rawvideo -pix_fmt bgra -s 640x456 -i build/m8/validate-0.0.7KEWYeZG/measured-3275.bgra -frames:v 1 build/m8/example.png
```


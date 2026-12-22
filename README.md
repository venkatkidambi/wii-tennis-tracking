# Wii Sports Tennis · Native tracking

Felk's Dolphin runs Wii Sports with Metal on Apple Silicon. The frozen M7.2 C++17 tracker consumes synchronized RGB24 frames. The M8 companion panel shows a center, estimated diameter, trajectory, state and processing time. Ground truth is optional and disabled in normal play.

## Build and play

From this repository on the configured Mac, run the following commands. The existing build is ready to launch. Rebuild Dolphin only when needed.

```sh
rtk proxy sh emulator/build.sh
rtk proxy sh live/launch.sh demo
```

The launcher verifies the frozen source hashes and builds the vision engine and overlay. Use `manual` for the same scripted guest serve with a click to seed, or `play` for interactive gameplay. The scripted route takes about 55 seconds to reach Tennis and exits automatically. In play, click the panel to hold the next frame and click the ball center within 10 seconds. Right-click clears the track. A blank marker means abstention. Quit Dolphin to exit.

Every run gets a fresh profile in `build/live/`. Play copies the local controller mapping from `User/Config/WiimoteNew.ini` or the file specified in `M8_WIIMOTE_INI`. The game path is `$HOME/Documents/Emulation/Wii:Gamecube/Wii Sports (USA) (Rev 1).rvz`. See [native build prerequisites](emulator/README.md) for the local checkout and SDKs.

## Components

| Directory | Responsibility |
|---|---|
| [emulator](emulator/) | Pinned ARM64 Dolphin build, two patches and scripting smoke test |
| [acquisition](acquisition/frames.py) | RGB dimensions, callback registration and one-VI timestamp matching |
| [vision](vision/tracker.h) | Reusable C++17 tracker with the frozen engine in `vision/frozen/` |
| [live](live/) | Felk session, native Metal overlay, manual selection and launch |
| [ground_truth](ground_truth/) | Validation-only guest reads and offline M3 projection |
| [benchmarks](benchmarks/) | Scripted inputs, replay, synchronization and performance checks |
| [archive](archive/INDEX.md) | Original implementations, TAPIR, datasets, reports and historical scripts |

## Verify

```sh
rtk proxy sh benchmarks/check.sh
rtk proxy sh benchmarks/run.sh check
```

The first command checks the standalone interface, source equivalence, historical synchronization, M8 reports and all 60 RGB sequences. It needs the local recordings and existing FFmpeg. The second opens isolated Metal sessions for a scripting smoke test, validation and a matched 1× baseline/live pair. Use `all` for the original uncapped and normal-speed repeated benchmark. Only validation reads game-specific telemetry or saves diagnostic stills. See [regression results](benchmarks/README.md).

The `vision-v1.0` checkpoint excludes the local toolchain, game, user data, generated builds, large recordings, bulk experimental tables and model weights. A fresh checkout needs the [local data listed in the archive index](archive/INDEX.md) for full replay.

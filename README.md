# Wii Sports Tennis on Apple Silicon

A native ARM64 Felk Dolphin build delivers synchronized 640×456 RGB frames through Metal. A frozen C++17 tracker drives the live overlay and supplies the observations for a CPU DQN.

## Setup

Use a full Git checkout on an Apple Silicon Mac with Apple Clang, Python 3.14 and its headers. The [build notes](emulator/README.md) list the pinned Felk checkout, submodules, Qt and local tools. The active Python scripts use the standard library and project modules. Run from the repository root. The optional `rtk proxy` prefix follows this workspace’s shell convention.

```sh
rtk proxy sh emulator/build.sh    # Only if the native Dolphin app is missing
rtk proxy ./tennis setup         # Build missing RL libraries and verify both checkpoints
rtk proxy ./tennis check         # Offline regression, no game or savestates required
```

For gameplay, supply your own USA Rev 1 disc at `$HOME/Documents/Emulation/Wii:Gamecube/Wii Sports (USA) (Rev 1).rvz`. Each launch uses an isolated profile. The release checks require byte-identical native libraries. A different toolchain can fail the checks.

## Launch and train

| Command | What it runs |
|---|---|
| `./tennis track` | Play with bindings from `User/Config/WiimoteNew.ini` or `M8_WIIMOTE_INI`. Click the panel to seed, right-click to clear. |
| `./tennis track demo` | Scripted overlay demo with an emulated controller |
| `./tennis play` | Autonomous gameplay at 1× with automatic image-only initialization |
| `./tennis play --terminal --points 14` | Bounded run with a second Terminal summary |
| `./tennis train trial01` | New concurrent run under `build/rl4/runs/trial01` |
| `./tennis resume trial01` | Resume that run from its last completed validation |

Allow about 55 seconds for menus. Close Dolphin to stop continuous play. [Live control](rl6/README.md) scripts menus, serves and rematches. The greedy DQN decides when to swing on each incoming ball.

[Training](rl4/README.md) needs a graphical session and the [RL-3 library](rl3/README.md) under `build/rl3/library/{T1,T2,T3,T4,V1,V2}`. It uses the fastest measured worker count, benchmarking one to four workers if needed. Worker completion order can change the learning curve. The [release checkpoints](checkpoints/rl4/README.md) include the best policy and final optimizer state. Exact replay reconstruction needs the original states and matching log. New runs stay separate.

## Validation and results

- `./tennis check` verifies source and checkpoint hashes, replay histories, kinematics, rewards, reports and both native Q-values on 4,953 decisions. Failed runs retain their scratch directory. Successful runs discard it.
- `./tennis check --full` adds [synchronization, tracker and overlay checks](benchmarks/README.md), 44 initialization clips and the original RL-2 state checks. It needs FFmpeg and local experimental data. The frozen tracker matched all 15,328 frames across 60 sequences, including 566 abstentions.
- `rtk proxy sh benchmarks/run.sh check` runs the live Metal smoke test and matched gameplay benchmark.
- [Training](rl4/RESULTS.md) selected episode 1,920 at 13/16 validation returns. On [64 fresh shots](rl5/RESULTS.md), the DQN returned 54, the vision heuristic 55 and the timing oracle 60. The paired comparison found no clear advantage.
- [Live play](rl6/README.md) starts decisions at opponent contact, earlier than offline evaluation. The first match returned 5/13 incoming balls and missed all four opponent serves. Restoring the same opening state can repeat a matchup.

## Code and data

| Location | Responsibility |
|---|---|
| [emulator](emulator/) · [acquisition](acquisition/) | Pinned patches, build and timestamped RGB delivery |
| [vision](vision/) · [live](live/) | Frozen M7.2 tracking and M8 overlay |
| [rl0](rl0/) · [rl1](rl1/) | Reset, step, causal kinematics and 12 visual inputs |
| [rl2](rl2/) · [rl3](rl3/) | One-swing episodes, private outcome referee, libraries and baselines |
| [rl4](rl4/) · [rl5](rl5/) · [rl6](rl6/) | Training, independent evaluation and autonomous play |
| [ground_truth](ground_truth/) · [benchmarks](benchmarks/) | Independent reference and performance checks |
| [archive](archive/INDEX.md) · [earlier RL experiments](archive/rl/) | Historical implementations, including TAPIR, and reproduction notes |

Only image-derived position, diameter, derivatives, tracking state and validity reach the policy. Game memory manages transitions and grades outcomes. Git stores source, compact evidence, selected stills and the two release checkpoints. Keep local builds, profiles, ROMs, recordings, savestates and bulk datasets for full reproduction.

# Wii Sports Tennis on Apple Silicon

This project runs Wii Sports in a native ARM64 Felk Dolphin guest with Metal. A frozen C++17 tracker follows the tennis ball in synchronized RGB. The same image stream drives an optional live tracking overlay and an autonomous player with a small CPU DQN.

## Quick start

Run these commands from the repository root on the configured Mac. The `rtk proxy` prefix follows this workspace's shell convention. You can run the underlying `./tennis` commands directly.

| Task | Command |
|---|---|
| Track while playing with the local controller mapping | `rtk proxy ./tennis track` |
| Watch a scripted tracking demo | `rtk proxy ./tennis track demo` |
| Play autonomously at 1× | `rtk proxy ./tennis play` |
| Run 14 autonomous points with a separate Terminal summary | `rtk proxy ./tennis play --terminal --points 14` |
| Start concurrent training in a new, named run | `rtk proxy ./tennis train trial01` |
| Resume that interrupted run | `rtk proxy ./tennis resume trial01` |
| Run numerical and native regressions | `rtk proxy ./tennis check` |
| Also replay the full local vision archive | `rtk proxy ./tennis check --full` |

The guest menu route takes about 55 seconds at 1×. Close the game window to end continuous play. Tracking uses the M8 companion panel. The panel accepts a manual click to seed and a right-click to clear. The autonomous player initializes from images automatically, prints decisions and outcomes to the terminal and draws no overlay. Each launch uses a fresh local profile.

### Setup and local inputs

1. Use a full Git checkout on the configured Apple Silicon Mac. The [emulator build notes](emulator/README.md) describe the pinned Felk checkout, submodules, local SDKs, Qt, Apple Clang, Python 3.14 headers and build tools. Rebuild a missing Dolphin binary with `rtk proxy sh emulator/build.sh`. The ROM, upstream tree and toolchain are local inputs.
2. Run `rtk proxy ./tennis setup` to build missing RL native libraries and materialize the release assets under `build/`. The launcher verifies the original vision commit and release hashes. It refuses to replace a different local checkpoint or log. The sealed evaluation requires byte-identical native binaries. A different toolchain can fail this check.
3. For gameplay, supply your own USA Rev 1 disc at `$HOME/Documents/Emulation/Wii:Gamecube/Wii Sports (USA) (Rev 1).rvz`. Interactive tracking reads `User/Config/WiimoteNew.ini` or `M8_WIIMOTE_INI`. The scripted demo and autonomous player use isolated emulated controllers.
4. Training needs the original `build/rl3/library/{T1,T2,T3,T4,V1,V2}` savestates. [RL-3](rl3/README.md) describes generating a separate library. New captures vary. The original checkpoint's replay can only be reconstructed from matching deterministic histories. Full vision regression also requires FFmpeg and the [archived local data](archive/INDEX.md).

## Architecture

| Layer | Responsibilities |
|---|---|
| [emulator](emulator/) · [acquisition](acquisition/) | Reproducible Dolphin build and patches, embedded Python, frame IDs and calibrated 640×456 RGB callback |
| [vision](vision/) · [live](live/) | Frozen M7.2 image-only tracker and M8 native overlay at [the vision checkpoint](vision/frozen.sha256) |
| [rl0](rl0/) · [rl1](rl1/) | Emulated-frame control and reset, automatic initialization, seven-sample causal kinematics and 12 visual inputs |
| [rl2](rl2/) · [rl3](rl3/) | One-swing environment, private sparse referee, boot-disjoint library and timing baselines |
| [rl4](rl4/) · [checkpoints](checkpoints/rl4/) | Visible concurrent actors, bounded numerical transport, RAM replay, central CPU learner and frozen checkpoints |
| [rl5](rl5/) · [rl6](rl6/) | Independent timing sweeps and live autonomous match control |
| [ground_truth](ground_truth/) · [benchmarks](benchmarks/) | Independent memory-derived reference, timing and regression evidence |
| [archive](archive/INDEX.md) · [earlier RL experiments](archive/rl/) | Original experiments including TAPIR, superseded test adapters and initial sweep scripts |

The policy sees only normalized image position, diameter, their first derivatives, two position accelerations, three tracking-state indicators and a kinematic validity bit. Game memory identifies point and possession transitions and grades outcomes. It supplies no input to the Q-network. During play the script handles menus, serves and rematches. Each opponent hit reopens the learned choice between waiting and committing to the fixed 12-VI swing. There is no exploration in live play.

## Measured results and limits

| Experiment | Result on the M3 Pro |
|---|---|
| [Frozen vision replay](benchmarks/README.md) | 15,328 frames across 60 sequences matched the original tracker digests, including 566 abstentions |
| [Automatic initialization](rl1/RESULTS.md) | 12/12 starts, 2,892/2,892 matching replay vectors. One underlying RGB hash differed |
| [Training](rl4/RESULTS.md) | Four actors reached 4.119 warm episodes/s and 3.105 training episodes/s including validation. The selected policy returned 13/16 validation shots at episode 1,920 |
| [Independent evaluation](rl5/RESULTS.md) | DQN 54/64, vision heuristic 55/64, fixed 24/64, random 81/256, oracle 60/64. The paired DQN–vision interval spanned −10.94 to +9.38 percentage points |
| [Live autonomous test](rl6/README.md) | 59.74 VIs/s, 0.166 ms mean decision processing, 17.26 ms source to input. The first match returned 5/13 incoming balls and missed all four opponent serves |

Live play opens the decision episode at opponent contact. The offline experiment starts further along the incoming trajectory. A valid return does not guarantee a point. The automatic match reset reuses one in-memory opening state and can repeat the same opponent and sequence. The independent comparison covers eight source boots. It does not establish a clear winner between vision and DQN.

## Reproduction and data handling

- [Release checkpoints](checkpoints/rl4/README.md) include the best policy, the final resumable optimizer state and hashes. New runs use `build/rl4/runs/<name>`. The training launcher uses the fastest measured worker count or first runs the existing 1–4 worker benchmark. Training order varies with concurrent completion.
- `./tennis check` runs the archived RL checks and compares regenerated tables and plots in a separate build directory. The native check verifies both Q outputs on all 4,953 RL-5 decisions. A standalone numerical audit can be run with `rtk proxy python3 -B -m rl5.report`.
- `./tennis check --full` adds frozen implementation comparisons, M2 synchronization, M8 table checks, archived RGB replay, M7.3 startup tests and original RL-2 state checks. For the live Metal smoke test and matched benchmark use `rtk proxy sh benchmarks/run.sh check`.
- Git contains source, numerical evidence, manifests, legacy selected stills and the two compact RL-4 checkpoints. Builds, profiles, ROMs, savestates, secrets, recordings and bulk datasets stay local. Preserve the local workspace to reproduce all experiments.

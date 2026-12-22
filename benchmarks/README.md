# Consolidation checks

Run commands from the repository root on the configured Mac. The scripts write to new directories in `build/live/`. Existing tables and recordings stay untouched.

## Offline

```sh
rtk proxy sh benchmarks/check.sh
```

The test compiles a [standalone C++ client](interface.cpp), compares the active definitions and patches to the originals, verifies M2 synchronization and rebuilds five M8 tables from the archived per-run CSVs. The original and new versions of `accuracy.csv`, `latency.csv`, `runs.csv`, `summary.csv` and `validation.csv` matched byte for byte.

[Replay](replay.py) starts a fresh native extension process per boot and uses only unmarked RGB, existing hand-selected seeds and frame metadata. The script checks input CRCs, M7.2/M7.3 states and coordinates at their stored precision. It also compares exact per-boot digests to [the original M8 bridge](expected.csv). Each digest includes the XFB frame ID and tick, source VI, binary float coordinates and diameter, trail length, phase and source. Runtime measurements and display scheduling are excluded.

| Streams | Sequences | Matching frames | Abstentions |
|---|---:|---:|---:|
| M7 development | 16 | 3,692 | 125 |
| M7.3 archived validation | 44 | 11,636 | 441 |
| Total | 60 | 15,328 | 566 |

All abstentions had NaN geometry, a cleared trail and unmodified image pixels below the status bar. Stale, malformed and duplicate input, a gap, independent tracker instances and a border seed were checked. M2 recorded 439 matching legacy and timestamped startup pairs, including 377 repeat images. All 180 rally PNGs and telemetry rows matched with one VI from XFB to delivery and two VIs from the XYZ sample to XFB.

To repeat the original bridge comparison separately, run `rtk proxy python3 -B benchmarks/replay.py --extension build/m8`. The reference module and original build remain local. M7 PNGs live in `archive/milestone7/clips/`. M7.3 uses the archived manifest and the original lossless MKVs in `build/m73/` through the existing FFmpeg decoder. No model weights are involved.

## Live

```sh
rtk proxy sh benchmarks/run.sh check
```

This runs the isolated smoke test, a validation boot, then one normal-speed baseline and live boot. Use `validate` for just the independent reference check, `capped` or `fast` for a repeated speed comparison, or `all` for the original M8 validation plus eight timed boots. The baseline uses the same emulator, guest schedule, clock and sampling without a frame listener or panel. The original [M8 benchmark](../archive/milestone8/README.md) remains separate.

### Fresh run

The new ARM64 release passed signing and booted Wii Sports USA Rev 1 with Metal. Embedded Python 3.14.4 read boot word `0x0d15ea5e` and MEM1 size `0x01800000` at callbacks 1, 60 and 120. The patched source diff matched the original M2 build. The separately built executable is not byte-identical to the original signed bundle, which remains in place.

An additional simulated callback check compared the original and active session scripts for demo, manual, play, baseline and benchmark modes. Their controller calls, RGB listener activation, IDs and seed arguments matched, including with malformed dimensions and mistimed callbacks. The play trace ran for 4,100 ticks with no control injection or ground-truth import.

The [live validation session](results/validate-0.0.LEf92UDb/frames.csv) used the panel's held-frame mouse handler with a scripted click at (344, 370). All 480 frames reached the GPU, with no invalid callbacks. The game data sink was enabled only for this boot. The offline join used the original VI offsets and camera transform. The 3 px rule yielded the following [results](results/accuracy.csv).

- Before the first invalid camera, 155 correct, 7 abstentions and zero incorrect acceptances among 162 scorable frames.
- Full window, 204 correct, 143 abstentions and 3 incorrect acceptances among 350 scorable frames. Exclusions were the query, 96 out-of-frustum samples and 33 invalid references. All three wrong measurements followed the transition at frames 3518–3550. Frames 3620, 3633 and 3635 had errors of 4.56, 5.16 and 5.54 px. [Frame-level join](results/validation.csv)
- Mean / RMS / P95 over the 207 accepted positions was 0.734 / 1.043 / 2.047 px. This is a check of a new game, including a transition. Opponents, camera cuts and replays vary across boots. It does not measure a change in tracking behavior on identical images.

| 480-VI window at 1× | Baseline | Live |
|---|---:|---:|
| VI/s | 59.939 | 59.947 |
| CPU, one core = 100% | 43.19% | 39.47% |
| Device-wide GPU | 30.99% | 31.16% |
| Process peak RSS, MiB | 593.5 | 596.9 |

The [timed live run](results/runs.csv) processed all 480 IDs with no gaps and had 478 distinct Metal presentation timestamps. Two were unconfirmed. Mean / P95 [latency](results/latency.csv) was 0.227 / 0.619 ms for tracking and 42.49 / 58.64 ms from source VI to software presentation. Physical scanout was not measured. A single short pair with other replay work overlapping the baseline is a functionality check. It cannot establish a resource improvement. Human-operated play and a physical controller were not retested.

The archive manifest covers 4,994 original files. The separate local integrity check covered 78,437 pre-existing files and links under `build/` and `User/`. Every entry matched its pre-move hash. The machine-specific inventory stays in `build/reorg/local.sha256`.

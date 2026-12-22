# RL-0 validation · 2026-12-21

Two independent batch launches on the M3 Pro used the existing ARM64 Felk executable, embedded Python 3.14 and Metal. Both exited successfully. Recheck the saved numerical evidence offline from the repository root.

```sh
rtk proxy python3 -B rl0/report.py rl0/results/boot1
rtk proxy python3 -B rl0/report.py rl0/results/boot2
```

## Replay and causality

Each boot captured its own in-memory checkpoint. Within each boot, 12 correctness episodes interleaved eight 160-VI serve and return sequences, two 97-VI neutral controls and two 30-VI early swings. This included resets immediately after a waveform and after different prior inputs. Six further episodes measured performance. All 36 resets accepted the rewound first frame on a fresh native tracker in idle abstention and rejected a duplicate ID.

| Check | [Boot 1](results/boot1/) | [Boot 2](results/boot2/) |
|---|---:|---:|
| Audited observations including resets | 1,546 | 1,546 |
| Controller samples checked against commands in the trace | 1,534 | 1,534 |
| Exact replay matches against the first of each schedule | 1,256 / 1,256 | 1,256 / 1,256 |
| First frame ID, source VI, delivery VI | 3265, 3309, 3310 | 3265, 3309, 3310 |
| First XFB tick | 40,203,249,376 | 40,203,249,381 |
| Early swing issue → first different RGB delivery | 3327 → 3335 | 3327 → 3335 |
| Standard swing issue → first different RGB delivery | 3330 → 3338 | 3330 → 3338 |

Replay comparison covers raw frame IDs, scheduled XFB ticks, source and delivery VI and CPU clocks, issued samples, controller readback and SHA-256 of all 875,520 bytes per image. Every logged source was one VI behind delivery. Felk's last polled acceleration changed from gravity to (0, 0, 8) at the callback following each swing start. The two swing timings diverged from the matching neutral control eight VIs after issue, including the one-VI image delivery delay. This measures first image divergence for these serves. It does not establish a universal control delay or identify a specific ball impact.

The first RGB hashes differ across fresh boots. Repeatability was measured **within each saved state**. No game-memory telemetry, opponent selection, ball annotation, learned model or automatic visual seed participated. Emulation state outside the observed clocks, controller and pixels was not compared.

## Performance

Pooled wall time across both boots, using nearest-rank P95. Reset runs from request to first clean RGB, including alignment, load and discarded callbacks. The initial guest menu and one-time snapshot creation are outside reset latency. Alignment ranged from 0 to 50 hidden VIs. One-time first resets were 487.41 and 368.98 ms.

| Operation | Count | Mean ms | Median ms | P95 ms |
|---|---:|---:|---:|---:|
| Reset | 36 | 298.37 | 288.96 | 598.96 |
| State load alone | 36 | 59.78 | 53.22 | 136.26 |
| One neutral VI | 1,440 | 8.365 | 8.293 | 9.250 |
| 240 neutral VIs per call | 6 | 2,006.89 | 2,007.12 | 2,012.33 |

All performance steps include native RGB and live boundary and controller checks. Hashing and trace writes were disabled during timed steps. No tracking, policy inference or reset time is included in step throughput.

| Metric | Boot 1 | Boot 2 |
|---|---:|---:|
| Single-step throughput, VI/s | 119.65 | 119.46 |
| Batched throughput, VI/s | 119.56 | 119.62 |
| Best sustained 240-VI block, VI/s | 119.90 | 119.73 |
| Peak process RSS, MiB | 996.95 | 1,013.97 |
| Snapshot, MiB | 114.37 | 114.36 |

The fastest observed block is a measurement on this display and Metal setup. The macOS process high-water mark includes Dolphin, scripting and validation allocations. It does not separately measure GPU allocations. Each final isolated run used 892 KiB of allocated disk space including its sparse SD placeholder.

## Calibration and limits

* Loading at arbitrary VI callback lateness shifted later XFB timestamps. The zero-lateness guard and two discarded callbacks stabilized the observed timeline. The [timing contract](README.md) is tied to this game revision and Dolphin build. Reset fails if it cannot align within 240 VIs.
* Default texture filtering produced 1 differing RGB hash in 1,256 comparisons. In a separate full-texture-cache diagnostic, two images differed by three single-channel values of one level in total. Manual texture sampling passed one boot and differed on 2 of 1,256 comparisons in another. These results do not prove the hardware cause.
* The final launcher forces Metal nearest filtering only for RL-0. An exploratory repeated-trajectory test with that setting matched 2,576 full images byte for byte. Both final validation boots also passed the strict digest check. Nearest filtering can change appearance relative to the live M8 stream. Future replays still fail validation on any differing hash. There is no tolerance, image quantization or replay substitution in the environment.
* No claim extends to arbitrary future action histories, other titles, system clock changes, cross-process savestate loading or a seeded tracker's trajectory. The test covers episode isolation of the unseeded frozen tracker. The native batch renderer still needs a macOS graphics session.

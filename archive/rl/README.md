# Earlier RL experiments

These byte-preserved implementations support historical reproduction. The active stages stay in the root `rl0`–`rl6` packages so the source seals, checkpoint loader and embedded imports continue to work.

| File | Purpose | Active counterpart |
|---|---|---|
| [rl0/tracker.cpp](rl0/tracker.cpp) | Manually seeded RL-0 test bridge, linked at its original path for the sealed launcher | [RL-1 native visual stream](../../rl1/vision.cpp) |
| [rl1/starts.py](rl1/starts.py) | Startup stress test on old M7.3 imagery | [RL-1 validation](../../rl1/validate.py) |
| [rl2/capture.py](rl2/capture.py) | Initial single-toss checkpoint generator | [Two-sided RL-3 generation](../../rl3/capture.py) |
| [rl2/experiment.py](rl2/experiment.py) · [probe.py](rl2/probe.py) | Initial timing sweeps and referee probes | [Independent comparison](../../rl5/evaluate.py) |

Run the [RL-2 commands](../../rl2/README.md) from the project root. Its launcher selects these archived scripts for the historical experiments. Numerical reports and source manifests remain beside their original stages. Five local adjudication stills are identified by [checksums](../../rl2/results/calls/SHA256SUMS). The earlier [vision archive](../INDEX.md), including TAPIR, is unchanged.

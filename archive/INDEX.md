# Experiment archive

This tree retains the pre-consolidation project, including its [original README](README.md), scripts, source files, checksums, annotations, reports and local datasets. [SHA256SUMS](SHA256SUMS) records the 4,994 original project files. The extensionless M8 probe file formerly named `0` is now [initial-gpu-probe.txt](milestone8/initial-gpu-probe.txt). No experiment was discarded.

| Location | Contents |
|---|---|
| [M1](milestone1/) | Memory investigation and controlled observations |
| [M2](milestone2/) | RGB callback, timing calibration and reference sequence |
| [M3](milestone3/) | Projection, GX probe, camera evidence and rallies |
| [M4](milestone4/) | DIC baselines |
| [M5](milestone5/) | Standalone TAPIR code, model manifest and CPU/MPS evidence |
| [M6](milestone6/) | Detection and recovery trials |
| [M7](milestone7/) · [M7.1](milestone7.1/) | Development sequences, evaluations and loss diagnoses |
| [M7.2](milestone7.2/) | Original frozen C++ source, ablations, outputs and freeze manifest |
| [M7.3](milestone7.3/) | Independent validation, recording manifests and per-boot tables |
| [M8](milestone8/) | Original bridge, overlay, controls, benchmark inputs and reports |

Historical paths are relative to this directory. Relative links to the root `build`, `User`, `.deps` and `felk-dolphin` keep original local paths available without copying their contents. The M7.3 MKVs remain under `build/m73/record-*/`. The TAPIR environment and checkpoint stay under `build/m5/`. Neither is part of the active vision engine. Raw frames, video and weights must be preserved when moving this workspace between machines.

### Local data for the vision-v1.0 checkpoint

The checkpoint retains the summaries, input lists, checksums and selected diagnostic stills. The M7 series' bulk frame tables, tracks, labels and telemetry are local data. The earlier commit `2fc1a02` contains those CSVs. It does not contain the raw recordings.

For `benchmarks/check.sh`, retain the M2 sequence frames, M7 clips and `milestone7/telemetry/*/draws.csv`, `milestone7.2/results/tracks.csv`, the per-boot `milestone7.3/results/*/tracks.csv` files and the M7.3 recordings with their draw logs under `build/m73/`. Keep each path relative to this archive, including its link to the local build directory.

Use the root benchmark commands for read-only evaluation. Some original research scripts regenerate their historical output paths. Verify the archive on the original machine with `rtk proxy sh -c 'cd archive && shasum -a 256 --quiet -c SHA256SUMS'`.

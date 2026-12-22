# RL-4 release checkpoints

Both files are byte-identical to the original run. [SHA256SUMS](SHA256SUMS) pins their contents. The [training history](../../rl4/results/episodes.csv.gz) preserves the exact byte offsets used by the checkpoint loader.

| File | Episode | Adam updates | Validation |
|---|---:|---:|---:|
| [best.ckpt](best.ckpt) | 1,920 | 25,451 | 13/16 |
| [latest.ckpt](latest.ckpt) | 4,608 | 74,163 | 12/16 |

Run `rtk proxy ./tennis setup` from the root. It verifies the files, installs missing copies into `build/rl4/training/`, restores the compact CSV and RL-3 parameter seal, then checks the saved training history and offsets. [RL-6](../../rl6/) uses only the best online weights. These zlib-compressed JSON files include the online and target networks, optimizer moments, RNG state, counters and a bounded history of case indices, actions, outcomes and observation fingerprints.

Replay vectors stay in RAM. Resuming an interrupted run requires the same RL-3 training states and the matching training log. [The loader](../../rl4/checkpoint.py) replays neutral prefixes and verifies every fingerprint. The final release checkpoint has reached its original 4,608-episode limit. A resume at that limit verifies reconstruction without further training. Start separate named runs with `./tennis train NAME` and use `./tennis resume NAME` for their latest completed validation boundaries. Do not write experiment output into this directory.

# RL-5 · Independent frozen-policy evaluation

[Results](RESULTS.md) · [Successful windows by shot](results/timing.svg) · [Failure traces](results/decisions.svg) · [Per-shot scores](results/trajectories.csv)

## Recheck the numerical evidence

From the repository root, run the first command with standard Python. The second also checks both Q-values at every recorded decision using the original native libraries and RL-4 weights. Neither command launches Dolphin.

```sh
rtk proxy python3 -B -m rl5.report
rtk proxy python3 -B -m rl5.report --native
```

The archive `rl5/results/evidence.json.gz` contains manifests, the dependency seal, per-VI decision vectors and Q-values, frozen schedules, terminal verdicts, first-contact telemetry and replay digests. The report checks the manifests, identities, all legal starts, every rule's first trigger, each controller score and exact DQN repeats. It regenerates the CSVs and SVGs. Full native verification needs the exact original build artifacts listed in [frozen.py](frozen.py). Changing any dependency invalidates a live run.

## Reproduce with Dolphin

Use the existing native Felk Metal build and unchanged local RL-0 through RL-4 dependencies. The game and savestates remain outside version control. The original new states are in `build/rl5/library`. To replay them without overwriting or copying them, choose an unused output directory and link the library once.

```sh
rtk proxy mkdir -p build/rl5/replay
rtk proxy ln -s ../library build/rl5/replay/library
rtk proxy env RL5_HOME="$PWD/build/rl5/replay" python3 -B -u -m rl5.run evaluate 1 2 3 4 5 6 7 8
rtk proxy python3 -B -m rl5.report --raw build/rl5/replay --native --out build/rl5/replay/report
```

For an independent sample from eight new boots, substitute a fresh path and run both stages.

```sh
rtk proxy env RL5_HOME="$PWD/build/rl5/new" python3 -B -u -m rl5.run capture 1 2 3 4 5 6 7 8
rtk proxy env RL5_HOME="$PWD/build/rl5/new" python3 -B -u -m rl5.run evaluate 1 2 3 4 5 6 7 8
rtk proxy python3 -B -m rl5.report --raw build/rl5/new --native --out build/rl5/new/report
```

Capture refuses to replace existing boot directories. New boots vary. This study requires eight complete groups of eight fresh incoming shots. An incomplete or duplicate roster stops the evaluation before scoring. The evaluate command can be rerun with the same roster after interruption. It skips completed cases and restarts a partial case. The four visible, uncapped guests use the RL-4 numbered tile helper and separate RL-0 profiles. Keep the main display available. Every completed trial requires a positive visibility check.

## Protocol

1. The original [RL-3 generator](../rl3/capture.py) runs in eight isolated Dolphin starts, four at a time. Its second toss follows a scripted first point. It accepts four distinct live incoming trajectories per service side, rotating the four starting depths. Attempt exclusions are in the manifests. Each toss is stored once. Incoming states are compressed XOR differences against that toss. Loading reconstructs the exact bytes and checks their size and SHA-256. The storage adapter is local to the new guest process.
2. Before scoring, [seal.py](seal.py) checks all 64 incoming hashes and opponent-shot identities against previous RL-3 manifests and one another. It pins the fresh roster and evaluator sources. Only prior identities are used for duplicate checking. No prior return labels are read. The RL-4 best checkpoint is pinned to episode 1,920. Inference loads only its online parameters. There is no exploration, optimization, retraining or threshold fitting.
3. Each policy sees the same causal RL-1 stream on the neutral path until its first trigger. The network receives only the 12 floats, under the original RL-4 preprocessing, and swings when Q(swing) exceeds Q(wait). The RL-3 vision rule requires valid kinematics, positive vertical velocity and normalized v ≥ 0.58. Fixed timing waits 60 VIs. Four random plans per shot use uniform integers 0–89 with seeds `32107 + 300000 + 1000 * boot + 4 * index + draw` for zero-based index and draw. A plan after termination never swings.
4. The original RL-2 one-swing environment, input waveform and referee are unchanged. Every distinct triggered schedule is run from a fresh restore with the controller recomputed on each observation. Equal schedules share a trial. Non-triggers share the neutral outcome. The seven controller results are written before testing the remaining legal starts. No controller receives case metadata, state, future observations, another action or oracle output.
5. If the neutral episode lasted L VIs, the oracle exhausts all integer delays from zero through L−1 including measured controller starts. A positive is a real +1. A negative requires all L delays and the neutral control to fail. Unreturnability is specific to this checkpoint, one-swing action and referee. The first post-swing change of hitter is recorded on the actual VI, including intermediate fields inside the swing macro. The server is the back player. Contact IDs and Z ranges cross-check the role assignment. Every case concludes with an online DQN repeat, checking action timing, terminal outcome, contact and a digest over the full RL-1 observation stream.
6. Each case receives equal weight. Conditional success is restricted to oracle-returnable cases and equals success divided by the oracle rate. Random is averaged across its four plans per case. In paired tables, deterministic results are repeated four times only when paired with random. The unit of resampling is a whole source boot. All controllers and draws remain together. [intervals.py](intervals.py) enumerates all 6,435 multiplicity patterns of eight boots drawn eight times with replacement, weighted by their multinomial counts. The 95% percentile limits cover the exact 8⁸ bootstrap distribution. Conditional denominators are recomputed per draw. Eight clusters limit precision.

## Reading the files

- [accuracy.csv](results/accuracy.csv) reports percentages and two-sided cluster intervals. [paired.csv](results/paired.csv) uses A minus B for the paired percentage-point difference. [groups.csv](results/groups.csv) gives counts by source boot, service side, depth and available players.
- [trajectories.csv](results/trajectories.csv) lists inclusive front and back windows. Separated ranges are distinct successful intervals. A delay of −1 means no swing. Random values are in draw order. The key suffix is the **serve** delay during acquisition. Controller delays instead count waits after the incoming reset. One VI is approximately 16.68 ms. [timing.csv](results/timing.csv) gives inclusive quartiles of actual swing delays and successful medians by player.
- [failures.csv](results/failures.csv) uses the swing observation, or the final legal observation on no-swing trials. Positive timing error means later than the nearest successful start. [decision_context.csv](results/decision_context.csv) includes ±3 VIs around each failure and ±2 around the nearest successful alternative. Rows with `actual=0` follow the counterfactual neutral path after the DQN's first swing. They are used only for diagnosis. Positions and diameter are in pixels, derivatives in normalized units per second or per second squared. Margin is Q(swing) minus Q(wait).

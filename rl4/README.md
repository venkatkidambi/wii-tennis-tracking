# RL-4 · Concurrent CPU DQN

[Run results](RESULTS.md) · [Learning curves](results/learning.svg) · [Numerical history](results/curve.csv)

## Run on the configured Mac

Use a graphical macOS session with the existing Felk Metal build, game, Python 3.14, RL-1 vision extension and original RL-3 library. The six required boot directories are `build/rl3/library/{T1,T2,T3,T4,V1,V2}`. The build checks the frozen tracker and compiles two small ARM64 libraries with Apple Clang. It reuses the existing vision extension if present. No Python packages need to be installed.

Run `rtk proxy ./tennis train trial01` from the repository root with a fresh run name. The launcher uses `build/rl4/runs/trial01` and benchmarks the workers if needed. Use `rtk proxy ./tennis resume trial01` after an interruption.

For individual checks or a custom output directory, use the underlying commands.

```sh
rtk proxy sh rl4/build.sh
rtk proxy python3 -B -m rl4.test
rtk proxy python3 -B -u -m rl4.validate
rtk proxy python3 -B -u -m rl4.bench
rtk proxy python3 -B -u -m rl4.train --terminal --seed 42073 --output build/rl4/new-training
rtk proxy python3 -B -m rl4.report build/rl4/new-training
rtk proxy python3 -B -u -m rl4.validate --best build/rl4/new-training
```

The benchmark writes `build/rl4/benchmark.csv`. Training selects the fastest measured worker count. Keep the game windows visible on the main display. Each guest has a numbered title and a fixed quadrant. The helper checks geometry and visibility every 200 ms and the trainer requires a positive check at each completed episode. The main display reserves space below the tiles for progress. The `--terminal` option also opens a stock Terminal window. macOS may ask to let the launcher position it. Progress always prints to stdout, including the last 100 training outcomes, current epsilon, loss, cumulative training episodes/s and estimated time to the training limit. Validation and the final resume test take additional time.

To resume an interrupted run from its last completed validation, keep the same library, benchmark and output folder.

```sh
rtk proxy python3 -B -u -m rl4.train --terminal --resume --output build/rl4/new-training
```

A new run refuses to overwrite an existing directory. Resume uses the saved seed and drops any partial log tail after the checkpoint. If interrupted before the initial validation completes, start in a fresh directory. The original experiment is in `build/rl4/training`. Its archived numerical results can also be audited without Dolphin, weights or local savestates.

```sh
rtk proxy python3 -B -m rl4.report rl4/results
```

## Data and decisions

- Each worker launches the existing RL-0 shell configuration in its own profile. Only the runtime render destination changes so the batch guest has its own visible window. Metal, uncapped emulation, VSync off, nearest filtering, causal acquisition and the original RL-1 tracker stay in place.
- The loader accepts 32 training and 16 validation incoming checkpoints. All are used, irrespective of outcome. The RL-3 prefix checks and RL-2 terminal referee remain inside the emulator. Case, clock, episode index, memory, outcome and controller metadata are excluded from the network input. There are no oracle, demonstration or held-out inputs.
- At every decision, local CPU inference uses only the current 12 RL-1 floats. The fixed scale factors in vector order are `2, 2, 50, 1, 1, 20, .025, .025, 1, 1, 1, 1`. Subtract one from each scaled position and clip the resulting inputs to ±4. This preprocessing is identical during optimization and inference.
- WAIT advances one VI. SWING commits the existing return waveform and forced neutral input until the referee ends the episode. Since there is no subsequent choice and γ = 1, this is one terminal decision. The final decision receives the unchanged +1 or −1. Earlier waits receive zero. No return before termination is a failure.
- A round shuffles all 32 training cases and runs 12 resets per case to amortize causal prefix generation. Independent episode seeds derive from the run seed, round, case, repetition and worker. During the first 3,456 episodes, ε declines linearly from 0.10 to 0.002 and the probability of choosing a uniformly delayed swing for the entire episode declines from 0.65 to 0.20. Both then stay fixed. Delays are integers 0–89 inclusive and expire if the episode ends first. Otherwise each decision uses ε-greedy exploration with a uniformly random binary action on exploration. Greedy ties select WAIT.
- Every 384 training episodes, including at zero, all 16 validation cases run greedily using one frozen policy. There is no replay insertion or optimization during validation. Only a strictly higher return count replaces the best checkpoint. Asynchronous completion order affects replay and weight updates, so an independent run can produce a different curve with the same seed.

## Learner and storage

`dqn.cpp` implements 12–32–32–2 with two ReLU layers and linear Q outputs, in FP32 on CPU. The learner uses uniform replay with replacement, batch 64, Huber loss with threshold 1 and the maximum target-network Q value on nonterminal transitions. Adam uses learning rate 0.001, β₁ = 0.9, β₂ = 0.999 and ε = 1e−8. The first update is due at 1,000 transitions, then one per two transitions, processed on episode arrival. The target copies online weights every 500 updates. Displayed loss is an exponential average with weight 0.02 on the new minibatch.

Each actor has one socket pair with at most one outstanding job. A reply holds a 52-byte header and up to 211 vectors of 12 floats. Only the decision vectors enter replay. New weights cost 6,152 bytes and synchronize every four training episodes per actor and on entry to validation. The central 50,000-slot ring uses 5,400,000 bytes. RGB remains local to the existing tracker. No images, video or replay arrays are written.

`latest.ckpt` and `best.ckpt` are atomically replaced compressed numerical states. They contain online and target weights, both Adam moments, update count, replay sampling RNG, training counters, rolling outcomes, log offset and enough recent action history to reconstruct replay. Resume performs a neutral pass per represented training case. All pre-swing vectors are reproducible from this prefix. Each episode's decision vectors must match its stored fingerprint before replay is rebuilt with the original actions and rewards. A mismatch stops the run. The final self-check compares the full reconstructed ring, network and optimizer arrays, RNG and write cursor against live state.

`episodes.csv` records one row per scored episode. `episode` is the cumulative training count, `vis` counts elapsed emulated video intervals after reset, `delay` is the actual swing index and `planned` denotes uniform-delay exploration. A value of −1 denotes no swing or no uniform plan respectively. `version` is the worker policy's update count and `updates` is the central count after that result. `elapsed_ms` includes reset and `seconds` is cumulative run time. `rl4.report` checks the split, per-key counts, seeds, timing, versions and optimizer schedule before producing the curve.

# RL-2 · One incoming ball

The task is to make one legal return. Winning the rally is a different objective. A ball that goes out untouched provides no return and earns −1, even if the player wins the point. There is no learning, training loop or shaping.

## Reproduce on the configured Mac

Run from the repository root. This uses the [existing RL-0 launcher](../rl0/run.sh), USA Rev 1 game, native Metal build, isolated guest profiles, 1× nearest filtering and embedded Python. The graphics session must support Dolphin's batch render surface. Ordinary episodes and timing sweeps do not record pixels.

```sh
rtk proxy sh rl1/build.sh
rtk proxy python3 -B rl2/library.py
rtk proxy sh rl2/run.sh demo A-17
rtk proxy sh rl2/run.sh smoke A-17
rtk proxy sh rl2/run.sh sweep A-17,A-20,B-17
rtk proxy sh rl2/run.sh sweep C-17,C-20,D-17,D-20
rtk proxy sh rl2/run.sh probe A-17,A-20,B-17,C-17,C-20,D-17,D-20
rtk proxy sh rl2/run.sh score B-17,A-20
```

Each launch prints a fresh `build/rl0/run.XXXXXXXX` directory. For fresh results pass the two sweep directories to `report.py`. Pass the probe directory followed by both sweeps to `extended.py`. The demo compares no swing with a swing after 14 waits. The smoke test assumes the archived A-17 trajectory. See [results](RESULTS.md) for the expected outputs.

The optional `score` command repeats selected open-loop probes and saves unmodified RGB callback images 12, 40 and 65 VIs after the first detected result cue, where available. Filenames use `key_delay_age.png` with −1 for no swing. Inspect the side and the game call at +12. This diagnostic runs independently of the environment. The extended report checks replay and lists the raw reply-versus-graphic test. Two cases need the separate [visual adjudication](RESULTS.md#visual-adjudication).

Verify the saved numeric evidence offline without Dolphin, savestates or the game.

```sh
rtk proxy python3 -B rl2/check.py
rtk proxy python3 -B rl2/report.py rl2/results/train rl2/results/held
rtk proxy python3 -B rl2/extended.py rl2/results rl2/results/train rl2/results/held
```

## Episode contract

Use the following in an embedded script. After building RL-1, start it with `rtk proxy sh rl0/run.sh path/from/root.py`.

```python
import os, sys
sys.dont_write_bytecode = True
root = os.environ["ROOT"]
sys.path[:0] = [root, root + "/build/rl1"]
from rl2.environment import Tennis, WAIT, SWING

async def play(env):
    obs = await env.reset("A-17")
    start = obs.delivery_vi
    while True:
        action = SWING if obs.delivery_vi - start == 14 else WAIT
        obs, reward, done = await env.step(action)
        if done:
            print(obs.episode, obs.frame_id, reward)
            break

Tennis(root + "/build/rl2/library").run(play)
```

* The example is a fixed timing test. Use only `obs.vector` as policy input. [RL-1](../rl1/README.md) still supplies the same 12 values and frame metadata. The caller chooses the checkpoint. The vector contains neither the key nor privileged state. Treat this as API isolation within one trusted process.
* `WAIT = 0` holds neutral for one emulated vertical interrupt (VI). `SWING = 1` issues the existing RL-0 **RETURN** waveform once, normally 12 VIs. A step ends earlier on a terminal VI. Observations and decisions use the RL-0 boundaries. All intermediate VIs update RL-1 and the referee. Only waits are legal after a swing. Invalid actions, a second swing and stepping outside an episode raise.
* At each VI, [Judge](judge.py) gives 0 while play continues. A change from the incoming hitter following a swing marks possible contact. A subsequent hitter change during live play, or a post-contact bounce followed by three further live fields, confirms a return for +1. The point-ending phase takes precedence and gives −1 for a miss or a failed contact. Uncommanded contact and a 210-VI timeout also give −1. Unexpected game objects or phases raise. There is no automatic reset.
* The online decision uses integer fields only. The [private sampler](state.py) also checks the ball object and finite coordinates. XYZ, collision details, the hitter, phase, and reason stay outside the observation. Only capture and evaluation use trajectory coordinates. The sweep's four extra verification fields run after termination and never reach the policy.

## Checkpoints and causality

`build/rl2/library/{A,B,C,D}` is local and ignored by Git. Each directory contains a VI 3308 toss snapshot, one compressed native state per qualifying incoming ball and a manifest with SHA-256 of each decompressed state. Use only trusted local states and the same emulator build. [The archived manifest](results/manifest.json) preserves the original identities and omissions. It does not contain savestate bytes.

[Capture](../archive/rl/rl2/capture.py) assigns the entire boot to one split. From the first clean observation at VI 3310 it waits 17 or 20 VIs, performs the fixed 13-VI serve and then holds neutral. It requires another hitter, fewer than two bounces and an inbound crossing of Z = −32 or +40 respectively within the bounded scan. The later gate deliberately includes difficult late starts. S is the next BeginField. The manifest records `entry` at S, the gate velocity per VI, and `reset` and `initial` as checks on the hidden prefix at S+1. The first decision is at S+2.

[Stream](stream.py) reconstructs a causal RGB prefix once per selected key by replaying the saved toss through S+1. It checks the final visual vector and private game sample against the manifest. It keeps just that key's prefix, bounded to 231 images. Each direct restore creates a fresh RL-1 tracker and replays those images to rebuild its history. The manifest never seeds the tracker. The two discarded callbacks can carry an old timestamp and an extra swap. RL-2 uses the restored CPU tick as the initial lower bound, checks the neutral poll and consecutive source VI, and offsets only hidden frame IDs at the join. Policy frame IDs and ticks are the real ones. Discarded frames, previous episodes and future images never enter the vector.

To generate a **new** library, pick an unused directory. Every capture starts a separate emulator process. The launcher refuses to overwrite existing groups.

```sh
export RL2_LIBRARY="$PWD/build/rl2/fresh"
rtk proxy sh rl2/run.sh capture train A
rtk proxy sh rl2/run.sh capture train B
rtk proxy sh rl2/run.sh capture held C
rtk proxy sh rl2/run.sh capture held D
rtk proxy python3 -B rl2/library.py "$RL2_LIBRARY"
unset RL2_LIBRARY
```

Keep the variable set when running against the new library and pass only keys printed with a saved VI. Fresh boots can generate different shots and exclusions. Exact replay of the reported trials requires the original local checkpoints. Use the offline files to verify the recorded evidence independently of those checkpoints.

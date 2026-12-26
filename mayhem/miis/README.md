# MM-1 · Friendly Mii tracking

This standalone C++17 tracker estimates each friendly player's head center, shirt center, their midpoint and relative screen scale. The front Mii is near the net. The back Mii starts near the camera. The output is in 640×456 image coordinates, with x right and y down. The midpoint has no court-space interpretation.

## Reproduce

From the project root on Apple Silicon, use the existing Apple compiler, Python 3 and the locally archived Milestone 7 PNGs under `archive/milestone7/clips/A1` through `D4`. The tracker uses only the C++ standard library and the existing frozen DIC code. No emulator, models or extra packages are needed for replay.

```sh
rtk proxy sh mayhem/miis/check.sh
```

This builds the ARM64 executable, checks reset, invalid inputs, duplicate IDs and frame gaps, runs all 64 replays, scores the outputs and compares their hashes and tables. Exact hashes use nine significant digits for floats and exclude timing and RSS. Compiler or architecture changes may affect floating-point results. To run the individual stages or inspect a single rally, use the following commands.

```sh
rtk proxy sh mayhem/miis/build.sh
rtk proxy python3 -B mayhem/miis/replay.py
rtk proxy python3 -B mayhem/miis/report.py
rtk proxy python3 -B mayhem/miis/replay.py --clips A3 --modes clean --out build/mm1/demo
```

The full run writes frame-indexed `clean.csv`, `masked.csv`, `hide_front.csv`, `hide_back.csv`, run metadata and `tables/` under `build/mm1/`. Each frame has two rows. The same two-player timing appears on both rows. [Reference tables](results/) include per-clip counts, per-label errors, stress trials and hashes. To check the frozen ball pipeline separately, use the existing native live extension and local archive.

```sh
rtk proxy sh scripts/verify-vision.sh
rtk proxy python3 -B benchmarks/replay.py > build/mm1/ball-check.csv
rtk proxy cmp benchmarks/expected.csv build/mm1/ball-check.csv
```

## Image-only interface

Compile [players.cpp](players.cpp) with the caller and include [players.h](players.h). One `miis::Players` instance owns the templates and fixed-size scratch arrays for one ordered stream. The caller supplies packed RGB24 and a monotonically increasing frame ID. No frames are retained. The only heap allocation in the tracker is at construction.

Each manual seed gives the center and vertical extent in pixels of the whole head and the green shirt, excluding shorts and legs. Order the smaller front player first. The example uses clip A1 at index 14.

```cpp
miis::Players team;
miis::Frame frame;
std::array<miis::Seed, 2> seeds{{
    {{181,198,21}, {178,216,16}},
    {{316,343,36}, {322,372,27}}
}};
bool ok = team.update(id, rgb, 640*456*3, frame, &seeds);
// For each subsequent RGB buffer
ok = team.update(next_id, next_rgb, 640*456*3, frame);
```

Check the return value before reading `frame`. On a valid frame each player has an independent `source`. A missing pose has NaN coordinates and scale. Check `Region::valid()` before using a landmark. Duplicate or older IDs fail. Skipping IDs forces two-frame confirmation. Call `reset()` and seed again for a new stream.

Each of the four patches keeps its original template, RGB palette and independent velocity. A bounded, motion-centered ZNCC search and up to seven three-parameter Gauss–Newton iterations reuse [the frozen solver](../../vision/frozen/dic.inc) on resampled dark hair/skin and green-shirt channels. Raw interior RGB samples, correlation, residual, peak separation, size and pair geometry gate acceptance. A missing region can retry near its measured partner.

With both regions measured, position is their arithmetic midpoint and scale is 0.75 × head scale + 0.25 × torso scale. Scale is relative to the seed. The head carries more weight because shirts foreshorten during dives. A single reliable region can use the last paired offset and scale for up to three incomplete frames, extended to six for a continuously verified head. These outputs are marked `head` or `torso`. No pose is emitted from motion alone.

After sustained loss, a shared stride-three scan finds up to 24 green clusters. Two starting scales per candidate feed the same regional registration. Competing matches, implausible apparent sizes and claims on the other player's shirt block reacquisition. Two consistent consecutive pairs are required. Appearance anchors remain fixed.

## Validation

[Manual seeds](seeds.csv) use zero-based index 14 for every clip. [Manual landmarks](labels.csv) were marked on separate, unmarked PNGs before tracker replay. Only the offline scorer reads them. Columns starting with f and b refer to the front and back players. The mask is 0 for clear, 1 for partial head obstruction and 2 for a largely foreshortened or self-occluded torso. Manual centers and heights have pixel-scale uncertainty. These are single-observer development measurements. The four A clips informed the head-only timeout. B–D ran with the same final settings.

Across 16 clips from four boots, both service sides, camera pans and zooms, serves, dives and racket occlusions, the tracker processed 3,452 post-seed frames. On 6,904 player-frames it produced 6,783 paired positions including seven global reacquisitions, 54 head-only, 23 torso-only and 44 abstentions. Output coverage was 99.36% overall, 99.30% front and 99.42% back. Both players had an estimate together on 3,408 frames (98.73%). Coverage counts outputs, including any errors on unlabeled frames.

| Landmark or pose | Scored / labeled | Mean px | RMS px | P95 px |
|---|---:|---:|---:|---:|
| Front midpoint | 79 / 80 | 0.82 | 0.95 | 1.74 |
| Back midpoint | 80 / 80 | 1.08 | 1.17 | 1.99 |
| Both roles pooled | 159 / 160 | 0.95 | 1.07 | 1.85 |
| Head | 159 / 160 | 1.09 | 1.24 | 2.13 |
| Torso | 157 / 160 | 1.30 | 1.51 | 2.86 |

The scorer uses Euclidean distance on accepted observations and nearest-rank P95. All 159 accepted midpoints were within 5 px. It scored 139/139 clear and 20/21 partially obscured players. D1 index 176 was missing. Mean absolute percentage error in estimated head height (seed height × fused scale) was 3.84%, with P95 11.19%. Pose changes affect this scale proxy.

There were zero observed identity switches, wrong-role matches or unmatched accepted midpoints. A track is assigned to its nearest manually marked midpoint within 10 px, counting changes from its previous identifiable assignment, starting at the seed. Sparse samples cannot exclude brief swaps between annotations.

Seven natural gaps lasted 1–13 frames. Visual review of each first reentry on the original images confirmed the correct teammate. These targeted checks are separate from the accuracy sample.

| Clip | Role | Missing indices inclusive | First reentry |
|---|---|---|---:|
| A3 | front | 143–145 | 146 |
| B1 | front | 236–246 | 247 |
| B1 | back | 302 | 303 |
| B4 | back | 294–299 | 300 |
| C3 | front | 67 | 68 |
| D1 | front | 168–176 | 177 |
| D4 | back | 251–263 | 264 |

Two additional occlusion tests replaced pixels with gray in memory. Full-frame gaps used indices 34–45, 125–136 and 200–211 wherever ten later frames existed. The tracker emitted zero poses in 864 hidden player-frames. On reappearance, 69/72 trials agreed with the clean replay within 5 px on the second visible frame, one on the third and two on the tenth. Masking just one seed area during the opening stance (indices 16–27) yielded 0/384 hidden outputs, 384/384 visible teammate outputs and 32/32 recoveries on the second visible frame. This measures consistency against the clean replay. Natural full occlusions remain untested.

## Cost and limits

Apple clang 21, ARM64, C++17, `-O3`. With both players in one update, [the isolated clean run](results/timing.csv) averaged 0.149 ms, P95 0.174 ms, maximum 1.115 ms. Peak native process RSS was 2.33 MiB including the RGB input buffer. Time excludes startup, seeds, PNG decoding, pipe I/O, CSV output and scoring. The [first run](results/timing-first.csv) averaged 0.150 ms. During [concurrent ball replay](results/timing-concurrent.csv) this rose to 0.192 ms with P95 0.359 ms. These are offline CPU measurements.

The appearance channels assume the archived dark-haired, green-shirt team. The two lookalikes are separated in part by a seed-derived head-size boundary. Extreme zoom, similar apparent sizes, a wardrobe change or long occlusion can invalidate these assumptions. Dives compress the shirt, rackets can cover the head, and the single-region offset can lag a rapid pose change. Use the source flags when these distinctions matter.


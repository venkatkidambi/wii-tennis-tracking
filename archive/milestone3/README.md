# Tennis world-to-pixel projection

[Diagnostic video](diagnostic.mp4) · [XYZ and UV for every frame](diagnostic.csv) · [Individual errors](errors.csv)

Three separate boots of Wii Sports USA revision 1 produced 540 native 640×456 RGB images. All three have different flights. A and B include returns. C includes a second bounce and the point-ending overlay. Each recording starts on the same service side. The video plays the original frame order at 20 fps, approximately one-third speed. Its lower 64 pixels are a separate caption strip. The pink dot and ring use the exported projection directly.

## Use the data

Each row of `diagnostic.csv` maps a zero-based video frame to a run, Dolphin frame ID, emulated XFB tick, memory VI, XYZ in game units and UV in raw image pixels. Use the run and frame ID together. The same IDs recur across boots. Resolve `png` inside the row's `run` directory. The raw images are unmarked. Integer (0,0) is the top-left pixel center, U increases rightward, V downward. No display aspect correction is applied.

**For ball evaluation, filter on `released=1` and `in_frustum=1`.** This leaves 465 frames. The first 25 rows per rally still give the mathematical projection of the held XYZ. The traced ball mesh first appeared at release, so the video omits the marker before then. Frustum membership says nothing about occlusion, HUD coverage or whether a point has ended.

| Rally | Swing after A | Projection | Camera samples | Image-only labels | Original trial |
| --- | ---: | --- | --- | --- | --- |
| A | +30 | [CSV](rally-a/projected.csv) | [CSV](rally-a/camera.csv) | [CSV](annotations-a.csv) | `record.Ov0elMev` |
| B | +32 | [CSV](rally-b/projected.csv) | [CSV](rally-b/camera.csv) | [CSV](annotations-b.csv) | `verify.mLWrvDtd` |
| C | +30 | [CSV](rally-c/projected.csv) | [CSV](rally-c/camera.csv) | [CSV](annotations-c.csv) | `verify.jgi73eZT` |

## Reproduce on this Mac

From the project root, record a fresh rally using the existing Milestone 2 ARM64 Metal app.

```sh
rtk proxy ./run-projection.sh record
```

The runner prints a new trial directory under `build/m3`. Expect `CAPTURE_PASS`, 180 PNG matches and 180 projected fields. The result is `projected.csv` alongside the original telemetry, images and matrices. Use `rtk proxy env SWING=30 ./run-projection.sh record` for the earlier swing. An explicit disc path is accepted as the second argument after the mode. Inputs are scripted and the profile is disposable. For a new video pass the printed directory to `rtk proxy python3 -B milestone3/video.py` as its only argument. Returns and opponents can differ between boots.

Recheck the supplied recordings and rebuild the exports without launching Dolphin.

```sh
rtk proxy python3 -B milestone2/check.py milestone3/rally-a milestone3/rally-b milestone3/rally-c
rtk proxy python3 -B milestone3/project.py milestone3/rally-a milestone3/rally-b milestone3/rally-c
rtk proxy python3 -B milestone3/gx.py milestone3/rally-b milestone3/rally-c
rtk proxy python3 -B milestone3/validate.py
rtk proxy python3 -B milestone3/video.py
```

The last command regenerates the combined CSV and MP4. The video uses the existing Homebrew FFmpeg with libx264 and libass. Projection and validation use the Python standard library. The fixed validation labels apply only to the three supplied captures. The checker tests frame IDs, ticks, offsets and RGB checksums before scoring. New recordings need their own independent labels.

## How the camera was recovered

[The bounded discovery scan](scan.py) reads the MEM1 and MEM2 regions of three in-memory snapshots at fields 3332, 3366 and 3410. It searches for upright rigid transforms, sparse perspective matrices and viewport patterns. The first sample contained 743 candidate view blocks, 160 perspective blocks and 11 viewport patterns. Repeated moving views, adjacent projection and viewport data and independent copies in MEM1 narrowed the search. The GX checks below establish which transforms are used. No snapshot is needed during normal collection.

| Guest address | Data, big-endian float32, row-major | Check |
| --- | --- | --- |
| `0x9213AC30` | X, Y, Z, lateral, up, court depth | [Milestone 1 identity checks](../milestone1/README.md) |
| `0x91BE4598` | World-to-view matrix V, 3×4 | Identical copy at `0x803EFBD4` |
| `0x91BE45C8` | Perspective matrix P, 4×4 | Identical copy at `0x803F01D4` |
| `0x91BE4674` | Viewport left, top, width, height and depth limits | (0, 0, 640, 456, 0, 1) |

[The sampler](matrices.py) imports the unchanged [capture script](../capture.py) and uses one additional advance callback. It verifies both matrix copies and the viewport. Median read and check time was 12.7–19.8 microseconds per sampled field across the three runs. All 155 released fields in each rally had distinct view matrices. P stayed constant, with scale terms 2.045448303 and 3.732046127. Both matrices are sampled every field.

### Independent graphics check

The optional [34-line probe](gx.patch) modifies only two VideoCommon files in an isolated clone of the capture source. It logs the active GX position matrix for the last vertex of each nonculled perspective batch, its position array base, vertex count, projection, viewport and scissor offsets. It also logs the EFB copy rectangle. It is restricted to this single-core experiment. [The normal runner](../run-projection.sh) uses the unmodified M2 app in record mode. Rally A used that path. B and C used the probe.

```sh
rtk proxy ./run-projection.sh scan
rtk proxy ./build-probe.sh
rtk proxy ./run-projection.sh verify
rtk proxy env SWING=30 ./run-projection.sh verify
```

The optional rebuild uses the existing dependencies. `scan` is a separate discovery experiment. `verify` records both the images and binary draw trace and runs [the GX check](gx.py). The raw traces are included in [B](rally-b/gx.bin) and [C](rally-c/gx.bin). Their 136-byte records are described by the little-endian struct in the checker.

Across fields 3295–3463, all 42,589 inspected perspective batches agreed with the guest projection and effective viewport. At least one batch per field contained the exact guest view matrix. At every field from 3302 through 3463, the closest model-view translation to V times the measured ball position belonged to the same 336-vertex mesh, GX position array base `0x12428800`, matrix index 0. The array base identifies geometry in these traces. It is separate from the live XYZ address. Draw indices varied. The maximum 3D mismatch over 324 comparisons was 0.0000214 game units. The object rotation varied, while the mesh origin matched the transformed XYZ.

The [M2 timing test](../milestone2/README.md) passed again in every rally. For an image submitted at VI S, read **both V and XYZ at S − 2**. RGB reached Python at S + 1. Comparing draw translations at VI 3343–3444, same-field median errors were 0.00000555 and 0.00000769 game units. Shifting only the view one field produced medians of 0.173–0.412 units. Shifting XYZ one field produced 2.60–3.34 units. This check uses no pixels.

## Projection equations

[project.py](project.py) accepts verified telemetry and camera tables only. Treat the point as a column vector. The camera looks down negative view Z.

```text
(xc, yc, zc) = V · (X, Y, Z, 1)
(qx, qy, qz, qw) = P · (xc, yc, zc, 1)
qw = −zc
nx = qx/qw = (P00 xc + P02 zc) / (−zc)
ny = qy/qw = (P11 yc + P12 zc) / (−zc)
u = 320 + 320 nx − 7/12
v = 228 − 228 ny − 7/12
```

GX gave half-extents (320, −228), origin (662, 570) and effective scissor offsets (342, 342). Both probe logs showed an EFB copy from (0,0) to (640,456), output 640×456 and Y scale 1. Dolphin's `BPFunctions::SetScissorAndViewport`, `VertexShaderManager::SetConstants` and `VertexShaderGen.cpp` account for the signed viewport and the console's 7/12 sample location. Subtracting 1/12 for the shader correction and 1/2 for integer-centered image coordinates gives the term above on both axes. No pixel-dependent correction was fitted. The frustum test requires positive clip W, horizontal and vertical normalized coordinates within ±1, and GX normalized depth in [−1, 0].

## Independent image validation

I manually read centers from the original unmarked PNGs to half-pixel increments, before computing any UV predictions. The same 18 offsets were used in each rally. Two centers partly covered by game indicators were retained and flagged. The annotations use the solid ball body, excluding its shadow and translucent trail. No tracker, camera fitting, learned correction or image-based offset tuning was used. The M2 fixed-pixel landmarks still serve as a timing gate. They are separate from these labels.

Errors are Euclidean pixel distances. Signed components are predicted minus annotated. P95 uses linear interpolation.

| Set | N | Mean | Median | RMS | P95 | Max | Mean ΔU | Mean ΔV |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 18 | 0.477 | 0.419 | 0.552 | 0.997 | 1.045 | −0.007 | −0.080 |
| B | 18 | 0.349 | 0.331 | 0.409 | 0.751 | 0.753 | −0.030 | −0.038 |
| C | 18 | 0.451 | 0.402 | 0.533 | 0.890 | 1.274 | +0.004 | −0.246 |
| All | 54 | 0.426 | 0.379 | 0.502 | 0.909 | 1.274 | −0.011 | −0.121 |
| Clear only | 52 | 0.412 | 0.369 | 0.489 | 0.897 | 1.274 | −0.031 | −0.106 |
| After strike | 42 | 0.480 | 0.423 | 0.552 | 0.982 | 1.274 | −0.003 | −0.190 |

With the same marks, freezing V at release raised mean error to 21.339 pixels. Using the previous or next camera raised it to 0.917 or 1.082 pixels. Using the previous or next XYZ raised it to 3.655 or 3.686 pixels.

The small upward residual is uncorrected. A single observer, half-pixel rounding, the small far-court ball and partial occlusion limit precision. The measured errors describe agreement with these annotations. The 54 frames are correlated within rallies, especially during the shared opening toss. Different regional builds, other service sides, replays, split-screen play and different EFB/XFB settings have not been validated. Recheck the camera addresses, draw identity and timing before extending to those cases.

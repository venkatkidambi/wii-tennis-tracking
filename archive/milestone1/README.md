# Wii Sports Tennis ball position

**High confidence for live ball motion during tested serves and returns.** Both independent runs of [the final experiment](../tennis.py) selected the same 12 bytes in Wii MEM2. All eight serves passed. Seven windows included a crossing back to the server’s side. These results apply to **RSPE01, USA revision 1**, a single guest player, normal Tennis, and Felk Dolphin `a22afcb` on this Mac.

| Wii virtual address | Type | Observed behavior |
| --- | --- | --- |
| `0x9213AC30` | big-endian float32 | X, lateral. Serve starts alternated between +30 and −20. Shots traveled diagonally to the opposite half. |
| `0x9213AC34` | big-endian float32 | Y, positive up. Rose to about 29.5 during a toss and reached a low near 1.77 on the first bounce in the saved windows. |
| `0x9213AC38` | big-endian float32 | Z, court depth. Started at +123, passed through zero toward negative Z, then increased on returns. |

Use `memory.read_f32` directly on these **guest** addresses. The measurements support court-relative coordinates in game units. Z = 0 is a plausible midcourt plane. Exact net alignment, absolute scale, the court origin and screen-space handedness remain uncalibrated. A lower observed Y near a bounce does not establish a ground height.

## Reproduce

From the project root on this Mac, run

```sh
rtk proxy ./run-tennis.sh
```

An explicit disc path also works.

```sh
rtk proxy ./run-tennis.sh "$HOME/Documents/Emulation/Wii:Gamecube/Wii Sports (USA) (Rev 1).rvz"
```

The [runner](../run-tennis.sh) starts the existing native app in batch mode with a fresh `build/tennis.XXXXXXXX/User/` folder, the Null video backend, muted audio and uncapped emulation. It supplies all inputs. No controller action is needed. It leaves the regular and Felk profiles alone. Expect `TENNIS_PASS` and exit status 0. Each run prints its output directory and leaves a diagnostic log there. Treat any run without that marker as incomplete. The script is specific to this input route, version and save-state layout. A different menu, timing or opponent response can prevent validation.

The script counts `event.on_frameadvance` calls from 1. It sends the toss-only A press at callback 3300, then presses A at 3480, 4440, 5400 and 6360. A 13-callback Wii Remote acceleration pulse starts at offsets +32, +30, +30 and +32 respectively. [Nintendo’s control guide](https://csassets.nintendo.com/noaext/image/private/t_KA_PDF/Wii_Wii_Sports?_a=DATAg1AAZAA0#page=5) documents the A-button toss and motion serve. The timings here were measured with scripted inputs.

## Evidence

All event times below are callback offsets from the respective toss. Departure means the first drop in Z exceeding one unit. A bounce is inferred from a low followed by a rise on the far side. A return is a second Z sign change. A dash means none was observed by +145.

| Run | Serve | Swing | Departure | Outbound crossing | First bounce | Return crossing | Data |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| [A](run-A/evidence.txt) | 1 | 32 | 40 | 58 | 66 | 128 | Validation |
| A | 2 | 30 | 38 | 55 | 64 | 133 | Validation |
| A | 3 | 30 | 38 | 55 | 64 | — | [CSV](run-A/rally-3.csv) |
| A | 4 | 32 | 40 | 57 | 66 | 132 | [CSV](run-A/rally-4.csv) |
| [B](run-B/evidence.txt) | 1 | 32 | 40 | 57 | 66 | 135 | Validation |
| B | 2 | 30 | 38 | 56 | 64 | 124 | Validation |
| B | 3 | 30 | 38 | 56 | 64 | 133 | [CSV](run-B/rally-3.csv) |
| B | 4 | 32 | 40 | 57 | 66 | 128 | [CSV](run-B/rally-4.csv) |

Each CSV has 140 consecutive callbacks from +6 through +145. `callback` is the run-local emulation callback index and `serve_offset` is relative to A. The remaining columns hold raw X, Y and Z. Only serves 3 and 4 are persisted, each after passing its own motion and pointer checks. The four CSVs contain 560 observations. Independent checks confirmed continuity of the indices, finite values, toss ascent, diagonal motion and far-side bounces. Swapping Y/Z, reversing time, inserting a discontinuity or NaN, and shifting the expected swing by ten callbacks all failed the motion check.

## Search and exclusions

1. During discovery I compared in-memory snapshots before and after A, screened changing aligned floats for an arc, then compared adjacent triplets across tosses and swings. In an idle control the selected triplet held steady for 120 callbacks. With A alone, Y peaked at +38 with less than one unit of X or Z drift. The [discovery excerpts](discovery.txt) include these controls and comparisons. In the comparison tuples the fields are the count of large changes in depth speed, peak absolute depth step, crossing offsets, low offsets, starting X, minimum Z and early peak Y.
2. The repeatable search uses the observed first-toss bounds. At +24 it takes one transient `savestate.save_to_bytes()` snapshot. It checks the [fork’s RAM layout](https://github.com/Felk/dolphin/blob/a22afcb10b97c251e17e46f2982d4e37729d32a1/Source/Core/Core/HW/Memmap.cpp#L293-L340) and scans just the 24 MiB of retail MEM1 and 64 MiB of MEM2. It tests aligned XYZ triplets with 15 < X < 45, 18 < Y < 32 and 122 ≤ Z < 124, then cross-checks against [Felk’s live reads](https://github.com/Felk/dolphin/blob/a22afcb10b97c251e17e46f2982d4e37729d32a1/Source/Core/Scripting/Python/Modules/memorymodule.cpp#L107). It caps matches at 256. No save-state dump or image is kept.
3. The scan took 65 ms in A and 61 ms in B. Both produced 70 candidates, then 24 after the toss-only control. One triplet passed the motion tests on both sides. The tests require a timed response to swing, an outbound crossing, a low followed by a rise, diagonal travel and bounded depth steps. Addresses such as `0x91C023A8` and `0x91C02B3C` tracked the toss but made larger steps and reached the first low earlier. `0x92139BDC` sometimes matched the selected triplet, then diverged on returns.
4. For candidate X address `a`, the observed 32-bit word at `a + 0x78` was `0x9213AA38`, equal to `a - 0x1F8`. That location and its counterpart 0x1054 bytes earlier both held `0x803C40C8`. The script verifies these relationships and rejects missing or ambiguous matches. The scan never starts from the reported X address. No relocation occurred in the tested runs, so relocation support and a fixed global pointer chain remain unproven.

**Limits.** The triplet is a strong ball-position signal during active play. A synchronized copy can account for the observations. Nearby copies sometimes lead by one callback, and a position can persist after a point. The experiment does not prove which copy the physics engine updates first or establish correspondence to displayed frames. It validates only the specified windows, with no image capture, visual tracking, game-memory writes or emulator changes.

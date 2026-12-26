# cycle5 zero-to-Pro benchmark

Use the existing native ARM64 MM-4 Dolphin build, configured local game and Sidecar. This run uses three fresh isolated single-Mii profiles. It never writes to the normal Dolphin profile or previous benchmark careers. Each worker plays continuously at uncapped speed, with the original stagger of 0, 5 and 10 seconds. The Terminal monitor shows saved level, match results and in-match counters.

The [Wii Sports instruction booklet](https://csassets.nintendo.com/noaext/image/private/t_KA_PDF/Wii_Wii_Sports?_a=DATC1RAAZAA0#page=4) puts Pro above 1,000 skill. A qualifying result requires a completed match, a changed private tennis save, and both the results panel and the saved score above 1,000. The report checks that the displayed level and saved float differ by less than one. No badge image is required or captured.

## Stopped run · 26 December 2026

All three started at zero. The user stopped the run after 33m 14s of benchmark time, about 33m 55s including downtime. No player reached Pro. These are partial results. No completion time can be inferred.

| Mii | Match record | Peak | Last save |
| --- | ---: | ---: | ---: |
| Fern | 14–11 | 957 | 931 |
| Leaf | 19–8 | 817 | 792 |
| Moss | 17–10 | 773 | 773 |

The launcher paused once when the original level reader encountered decorated names. Private saves were verified and resumed after 50 matches. The observer now handles the three extra glyphs before the level label. Missing opponent names in the diagnostic session were recovered from duplicate panel strings in the logs. The controller remained frozen. Unfinished matches are excluded from scores. The benchmark clock includes their time and the second boot. The approximate real clock additionally includes about 41 seconds between launcher sessions.

The three Miis won 108/138 service games and 7/79 receiving games. The game credited a valid first return on 241/436 receiving points. The other 195 were 153 misses and 42 faults. Of the misses, 150 had a nonzero native motion command during the point. This does not establish when or whether the game registered a swing. At starting levels below 700, mean gain was +48.2 per match (45 matches). At 700 or above it was +9.6 (34 matches). These are descriptive splits across different opponents.

[Progression chart](results/progression.svg) · [Match data](results/progression.csv) · [Totals](results/summary.csv) · [Time breakdown](results/timing.csv) · [Host](results/host.csv)

Rebuild the partial report from the stopped local profiles without launching Dolphin.

```sh
rtk proxy python3.14 -B -m mayhem.pro.report build/bf/cycle5-pro --partial
rtk proxy python3.14 -B -m mayhem.pro.chart
```

## Run from the repository root

Use a different new directory for each independent run. The original benchmark is under `build/bf/cycle5-pro`.

```sh
rtk proxy python3.14 -B -u -m mayhem.pro.run build/bf/cycle5-pro-repeat
```

Each player stops independently at its first verified Pro score. If interrupted, add `--resume` to reuse the player saves. Resume requires a matching experiment manifest and excludes downtime from the clock. Start fresh for uninterrupted timing.

```sh
rtk proxy python3.14 -B -m mayhem.pro.report build/bf/cycle5-pro-repeat build/bf/cycle5-pro-repeat/report
rtk proxy python3.14 -B -m mayhem.pro.chart build/bf/cycle5-pro-repeat/report
```

## Method

The launcher verifies the frozen BF input, vision, fast-serve and deterministic-controller manifests. It selects `cycle5` through the same live path as the last control cohort, with no reception or fifth-approach overrides. The DIC trigger and input schedule are unchanged. The score observer has no role in swing decisions.

Each career starts at a verified zero. The common clock starts just before spawning the workers, so elapsed time includes the stagger, boot, menus, rematches, gameplay and saving. Individual rates use time to the first qualifying save for that Mii. The batch rate divides the total gain by three times the wall minutes through final process exit. Opponent draws, extended points, host load and the number of active workers affect timing.

To run a shorter race, add `--first` to both run and report. This stops the group at the first verified Pro result. Only matches saved by that time count. In that mode all three rates use the same duration and the other players' times to Pro are unknown.

In `timing.csv`, worker seconds sum each player's time through its last verified save. These times overlap. Live fields run from the first live ball field to the point decision. The estimate of real seconds in rallies weights each match duration by its live field fraction, assuming uniform speed within that match. Other in-match time includes setup and transitions. The two- and three-game totals exclude menus between matches.

The audit checks score transitions, native command polls, serve-velocity measurements, player identity and final private save values. A fast serve exceeds 6 game units per field over the first three live intervals. Game outcomes in the match table are in chronological order, with 1 for won and 0 for lost. Performance summaries use only completed, saved matches. No frames, game files or user saves are included in the reports.

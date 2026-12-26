# Reception and long-rally trials

The saved [cycle5](../deterministic/motion.py) is the primary control. The original diagonal (`d0x1`) is a second control. These are optional session-local experiments on the existing native ARM64 MM-4 build. No change to the original controllers, DIC, fast serve, emulator, progression saves or default launchers.

## Decision

**Keep cycle5 unchanged.** The combined phase reversals gained 15.7% less skill per Mii per wall minute on fresh profiles. The separate slow-recenter test did not improve exact-replay reception wins. No candidate has been promoted and the optional trial launcher defaults to cycle5.

| Three concurrent Miis, two matches each | cycle5 | Reverse first reception and fifth approach |
|---|---:|---:|
| Matches won | 6/6 | 5/6 |
| Games won | 12/17 | 10/16 |
| Points won | 60/100 | 55/99 |
| 2–0 matches / 4–0 games | 1 / 2 | 1 / 1 |
| Points won serving | 48/65 | 44/67 |
| Points won receiving | 12/35 | 11/32 |
| Valid first receptions | 16/35 | 15/32 |
| Fast serves | 65/65 | 67/67 |
| Unreturned serves | 12 | 15 |
| Points reaching approach five, won | 8/11 | 3/9 |
| Total seconds after approach five | 98.36 | 108.91 |
| Median / P95 live seconds | 2.45 / 16.92 | 2.44 / 16.32 |
| Longest live point, seconds | 46.43 | 53.90 |
| Fern / Leaf / Moss, saved displayed levels | 187 / 209 / 196 | 123 / 192 / 191 |
| Total skill / wall seconds | 592 / 147.37 | 506 / 149.34 |
| Skill per Mii per wall minute | **80.34** | **67.76** |
| Skill per pooled minute to final scores | 90.30 | 77.98 |

Each timed arm had its own newly created profiles, identical Mii identities and starting skill zero. Wall time includes boot, the launch stagger, menus and waiting for the last save. The pooled rate divides total gain by the sum of times to each Mii's final score. Scoring and skill were independently checked against point transitions, score panels and private saves. Neither batch had thermal or pressure warnings or increased swap. Peak aggregate footprints were 2,318 and 2,313 MiB. See [timed summary](results/live.csv), [profiles](results/profiles.csv), [match scores and opponents](results/matches.csv) and [per-point data](results/live-points.csv).

These are small sequential cohorts with different trajectories and later opponents. Both substitutions passed their command checks. The reception substitution fired on all 32 opponent serves and zero of our 67 serves. The fifth substitution fired nine times. Eighteen of the 20 live points reaching approach five started on our serve. Early-skill data do not establish high-level performance. The earlier 91.6 skill/min cycle5 batch was a different draw and is excluded here.

### Exploratory second control

Standard diagonal won 6/6, four by 2–0. It earned 569 skill in 159.37 s, or 71.41 per Mii/min. It won 61/93 points, including 22/39 receiving and 39/54 serving, with a 26.83 s P95 and 80.98 s maximum. Its ten late rallies consumed 223.81 s after the fifth trigger compared with 98.36 s over 11 such points for cycle5. Both use identical motions until approach five. Their matched 24 receptions had identical opening outcomes and scores. The difference in live receiving rates cannot be attributed to first-swing behavior.

Across the three timed runs, all 186 serves were fast. The teams won 17/18 matches, six by 2–0. Six of 47 games were 4–0 wins. No match was an eight-point sweep. The two acquisition runs were excluded from these totals. Repeated boots are important because the time spent on just one long point can change the ranking.

## What changes

[Return](motion.py) delegates gate selection, phase, counters and neutral commands to the frozen response. The first qualifying visual gate starts a new approach, as does a gap exceeding 60 fields between qualifying gates. The count describes visible approaches, not game contacts. There are no game-state inputs to swing timing. Issuing our own scripted toss disables the reception override. On a gate dropout the target returns to center immediately. An altered angle or return speed persists through release until the next approach or expiration of the 60-field gap.

The original cycle starts every eligible burst with ++ on approaches one through four, then −+, −−, +−, ++ on approaches five through eight and repeats that rotation. The opposite target follows on the next field. Signs are Dolphin swing-target X and Y. They are not outgoing ball directions. The two selected changes invert only the initial phase for their designated approach.

* `rx-d2x1` starts −− on the first approach of an opponent serve. Later approaches follow cycle5.
* `late-d3x1` starts +− on approach five only. The standard cycle resumes on six.
* `rx-d2x1+late-d3x1` combines both substitutions. Neither changes the 1 m, 40 m/s outward and return, 90° native settings, 30 Hz alternation or DIC trigger.

The [comparison plan](protocol.md) describes selection and the fresh comparisons. The [screen](results/screen.csv) replays all 14 archived receptions and seven starts that reached five approaches under cycle5. No off-target changes are scored as improvements. In the [detailed trials](results/screen-points.csv), duration is the full point starting at live play for a serve or the restored decision start for a mid-rally checkpoint. For the fifth-approach comparison we subtract the identical number of preceding fields on each pair. The nearest-rank P95 can be the maximum in small groups.

## Reproduce

Use the configured Apple Silicon machine with Sidecar connected, existing local game and MM-4 build, BF reception checkpoints, and T1–T4 library. Run from the repository root. Use fresh directories for live profiles and worker output. A successful stage exits its workers. The source collector creates compressed local savestates limited to eight receptions and five late rallies per Mii, with overlaps stored once. It writes no images or videos. New boots can draw different trajectories. Use the existing source folder to repeat exactly the same matched starts.

```sh
rtk proxy shasum -a 256 -c mayhem/returns/results/frozen.sha256
rtk proxy python3.14 -B -m mayhem.returns.test
rtk proxy python3.14 -B -u -m mayhem.returns.run screen build/return/screen-new
rtk proxy python3.14 -B -m mayhem.returns.analysis screen build/return/screen-new
rtk proxy python3.14 -B -u -m mayhem.returns.run source build/bf/return-source-new --matches 2
rtk proxy python3.14 -B -u -m mayhem.returns.run check build/return/check-new --source build/bf/return-source-new
rtk proxy python3.14 -B -u -m mayhem.returns.prefix collect build/bf/return-source-new build/return/logged-new
rtk proxy python3.14 -B -m mayhem.returns.prefix merge build/bf/return-source-new build/return/check-new build/return/logged-new build/return/reconciled-new
rtk proxy python3.14 -B -u -m mayhem.returns.run match build/bf/return-control-new --arm cycle5 --matches 2
rtk proxy python3.14 -B -u -m mayhem.returns.run match build/bf/return-both-new --arm rx-d2x1+late-d3x1 --matches 2
rtk proxy python3.14 -B -m mayhem.returns.careers build/bf/return-control-new build/bf/return-both-new
```

The original run used the same paths without `-new`. Reports regenerate the numerical CSVs here. Keep a copy before reanalyzing different boots. Source acquisition includes checkpoint overhead, separate from the two live timing cohorts. The launcher never reuses a populated career directory. For an interrupted screen or check use a new output and `--resume PREVIOUS_FOLDER`, then supply both worker folders in order to the analyzer.

### Restore audit and supplementary experiment

The initial checkpoint collector followed the existing library's toss+8 convention. This starts the reconstructed scene at +10 and misses part of the live DIC history. On all 11 new own-serve checkpoints the shortened replay fired at +31 while the recorded live input fired at +30 or +32. The [input audit](results/toss-audit.csv) shows the mismatch and correction. The prefix replay restores only the original serve command delay from our own input log, before any return policy decisions. It does not use telemetry to decide timing. It reproduces every launch, yet **none of those 11 points** match the entire original cycle5 run on the audited outcome, gate counts and timing. Three never reach the fifth approach again. The eight internally paired cases in the late rows of [check.csv](results/check.csv) are diagnostic only. The original and corrected runs are retained. No own-serve correction is applied to the opponent receptions.

Receptions use the earlier BF opponent-serve restore. All 24 match the initial incoming ball. Two diverge in later duration or command count. The [restore audit](results/restores.csv) flags each mismatch. On 22 matched replays the reference and 10 m/s reception each won 10 and returned 14 opening shots. Reversing the first pulse won nine and returned 11. On all 24, slower recentering gained five wins and lost four relative to cycle5. The first-pulse change gained three and lost four. [Paired results](results/pairs.csv) include every eligible start. The two substitutions were locked before acquiring these data.

For an additional comparison on complete histories, start two fields before the scripted toss. Replay the same six fields of A and let DIC decide when to swing. Hash every field of subsequent controller output, including neutral targets, frame index, gate role and target phase. Compare the reference with live play, then require identical prefixes across controllers up to the fifth visual trigger. Retain the first five qualifying points per profile regardless of winner. This supplementary protocol was added after the initial restore discrepancies and uses the same frozen return policies.

```sh
rtk proxy python3.14 -B -u -m mayhem.returns.pre source build/bf/return-pre-new
rtk proxy python3.14 -B -u -m mayhem.returns.pre replay build/bf/return-pre-new build/return/pre-new
rtk proxy python3.14 -B -m mayhem.returns.pre_report build/bf/return-pre-new build/return/pre-new
```

### Full-history results

All nine own-serve starts and one of two opponent-serve starts matched their live command fingerprints, entry, score change and duration. The remaining opponent-serve point (Fern-2-7) ended at 274 fields on replay versus 1,120 live and never reached the intervention. All arms on the ten verified starts had identical command histories until the fifth approach. See the [fingerprints](results/pre/traces.csv), [individual outcomes](results/pre/pairs.csv) and [verified comparison](results/pre/verified.csv).

| After fifth trigger | Won | Gained / lost vs cycle5 | Total fields | Median s | P95 s |
|---|---:|---:|---:|---:|---:|
| cycle5 | 6/10 | — | 4,409 | 4.40 | 27.98 |
| Standard diagonal | 9/10 | 3 / 0 | 4,263 | 4.59 | 22.92 |
| Fifth-phase reversal | 6/10 | 2 / 2 | 8,491 | 8.12 | 60.68 |

The reversal used 93% more time after the fifth trigger. Standard diagonal had three additional wins and saved only 146 fields (2.44 s total). Its median was slightly higher than cycle5's. Two additional wins came from Moss, one from Leaf and none from Fern. This is a small conditional sample, clustered within three profiles. It cannot establish faster progression across entire careers.

To check the additional standard-diagonal live batch, use the same setup after the two planned batches. This is exploratory and was chosen after the ten matched long rallies.

```sh
rtk proxy python3.14 -B -u -m mayhem.returns.run match build/bf/return-standard-new --arm d0x1 --matches 2
rtk proxy python3.14 -B -m mayhem.returns.careers build/bf/return-control-new build/bf/return-both-new build/bf/return-standard-new
```

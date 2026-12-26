#!/bin/sh
# Headless checks. All outputs land outside the original experiments.
set -eu
cd "$(dirname "$0")/.."
sh live/build.sh
work=$(mktemp -d "${1:-$PWD/build/live}/check.XXXXXXXX")
/usr/bin/clang++ -std=c++17 -O3 -arch arm64 -Ivision benchmarks/interface.cpp build/live/tracker.o -o "$work/interface"
"$work/interface"
echo "Standalone C++ interface passed"

# Check the extracted definitions against the original frozen source bytes.
sed -n '1,227p' archive/milestone4/dic.cpp | cmp - vision/frozen/dic.inc
sed -n '6,75p' archive/milestone6/recovery.cpp | cmp - vision/frozen/recovery.inc
sed -n '8,92p;138p' archive/milestone7.2/tracker.cpp | cmp - vision/frozen/engine.inc
cmp archive/milestone7.2/appearance.h vision/frozen/appearance.h
cmp archive/fmt-clang.patch emulator/patches/fmt-clang.patch
cmp archive/milestone2/frame-info.patch emulator/patches/frame-info.patch
test -r archive/milestone2/sequence/telemetry.csv
python3 -B archive/milestone2/check.py archive/milestone2/startup archive/milestone2/sequence

old=archive/milestone8/results
set -- "$old"/validate-*
for run in $(tail -n +2 "$old/runs.csv" | cut -d, -f1); do
    set -- "$@" "$old/$run"
done
python3 -B benchmarks/report.py "$work/report" "$@"
for file in accuracy.csv latency.csv runs.csv summary.csv validation.csv; do
    cmp "$old/$file" "$work/report/$file"
done
echo "M8 tables match"
python3 -B benchmarks/replay.py > "$work/replay.csv"
cmp benchmarks/expected.csv "$work/replay.csv"
echo "All 60 archived sequences match."
if [ "$#" -eq 0 ]; then echo "Results in $work"; fi

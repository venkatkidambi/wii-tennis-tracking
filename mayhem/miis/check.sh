#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
src=mayhem/miis
out=build/mm1
sh "$src/build.sh"
/usr/bin/clang++ -O2 -std=c++17 -arch arm64 -Wall -Wextra \
    "$src/players.cpp" "$src/test.cpp" -o "$out/test"
python3 -B -c 'import sys
from mayhem.miis.replay import ROOT, pixels
paths = sorted((ROOT / "archive/milestone7/clips/A1").glob("*.png"))
sys.stdout.buffer.write(pixels(paths[14]))' | "$out/test"
python3 -B "$src/replay.py"
python3 -B "$src/report.py"
for table in accuracy blackouts clips samples; do
    cmp "$src/results/$table.csv" "$out/tables/$table.csv"
done
# Ignore RSS and wall-clock time when comparing numerical outputs.
cut -d, -f1-3,5 "$src/results/runs.csv" > "$out/expected.csv"
cut -d, -f1-3,5 "$out/tables/runs.csv" | cmp "$out/expected.csv" -
echo "All Mii replay hashes and scores match."


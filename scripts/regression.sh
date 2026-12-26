#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
case "${1:-}" in ""|--full) ;; *) echo "Use ./tennis check [--full]" >&2; exit 2 ;; esac
work=$(mktemp -d "$PWD/build/check.XXXXXXXX")
echo "Scratch directory (kept on failure): $work"
for boot in rl0/results/boot*; do python3 -B rl0/report.py "$boot"; done
/usr/bin/clang++ -arch arm64 -std=c++17 -O3 -Wall -Ivision rl1/test.cpp -o "$work/kinematics"
"$work/kinematics"
python3.14 -B rl1/test.py
python3 -B rl1/report.py rl1/results/boot*
python3 -B rl2/check.py
python3 -B rl2/report.py rl2/results/train rl2/results/held
python3 -B rl2/extended.py rl2/results rl2/results/train rl2/results/held > "$work/extended.txt"
grep RL2_EXTENDED_REPLAY_PASS "$work/extended.txt"
python3 -B rl3/report.py --csv "$work/trajectories.csv"
cmp rl3/results/trajectories.csv "$work/trajectories.csv"
python3 -B -m rl4.test
mkdir "$work/rl4" "$work/rl5"
ln -s "$PWD/rl4/results/episodes.csv.gz" "$work/rl4/"
ln -s "$PWD/rl5/results/evidence.json.gz" "$work/rl5/"
python3 -B -m rl4.report "$work/rl4"
python3 -B -m rl5.report --native --out "$work/rl5"
for file in rl4/results/curve.csv rl4/results/learning.svg rl5/results/*.csv rl5/results/*.svg; do
    cmp "$file" "$work/${file%%/*}/${file##*/}"
done
if [ "${1:-}" = --full ]; then
    sh benchmarks/check.sh "$work"
    python3 -B archive/rl/rl1/starts.py > "$work/starts.csv"
    cmp rl1/results/starts.csv "$work/starts.csv"
    python3 -B rl2/library.py
    (cd rl2/results/calls && shasum -a 256 --quiet -c SHA256SUMS)
fi
rm -r "$work"
echo "Regression checks passed"

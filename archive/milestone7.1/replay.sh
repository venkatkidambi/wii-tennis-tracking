#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
shasum -a 256 -c milestone7/frozen.sha256
(cd milestone7/results && shasum -a 256 -c tracks.sha256)
mkdir -p build/m71
/usr/bin/clang++ -std=c++17 -arch arm64 -O3 -Wall -Wextra -Wpedantic milestone7.1/observe.cpp -o build/m71/observe
for p in B3 B4 C4 D1 D4; do
    ffmpeg -v error -nostdin -threads 1 -pattern_type glob -i "milestone7/clips/$p/*.png" \
      -threads 1 -pix_fmt rgb24 -f rawvideo pipe:1 | build/m71/observe 344 370 >"build/m71/$p.csv"
done
python3 -IB milestone7.1/audit.py

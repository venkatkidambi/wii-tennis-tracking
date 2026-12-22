#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
sh scripts/verify-vision.sh
mkdir -p build/rl1
/usr/bin/clang++ -arch arm64 -std=c++17 -O3 -Wall -Ivision -bundle -undefined dynamic_lookup \
  $(python3.14-config --includes) rl1/vision.cpp vision/tracker.cpp -o build/rl1/rl1_vision.so
file build/rl1/rl1_vision.so

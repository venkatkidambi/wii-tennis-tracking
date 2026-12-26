#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
sh scripts/verify-vision.sh
test -f build/rl1/rl1_vision.so || sh rl1/build.sh
mkdir -p build/mm2
/usr/bin/clang++ -arch arm64 -std=c++17 -O3 -Wall -bundle -undefined dynamic_lookup \
    $(python3.14-config --includes) mayhem/mm2/auto.cpp mayhem/miis/players.cpp -o build/mm2/mm2_miis.so
file build/mm2/mm2_miis.so

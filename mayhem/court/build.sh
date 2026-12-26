#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
test -f build/mm2/mm2_miis.so && test -f build/rl1/rl1_vision.so || sh mayhem/mm2/build.sh
mkdir -p build/court
/usr/bin/clang++ -arch arm64 -O3 -Wall -Wextra -std=c++17 -bundle -undefined dynamic_lookup \
    $(python3.14-config --includes) mayhem/court/court.cpp -o build/court/court_rgb.so
file build/court/court_rgb.so

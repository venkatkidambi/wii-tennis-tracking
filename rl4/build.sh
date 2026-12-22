#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
sh scripts/verify-vision.sh
test -f build/rl1/rl1_vision.so || sh rl1/build.sh
mkdir -p build/rl4
/usr/bin/clang++ -arch arm64 -std=c++17 -O3 -Wall -Wextra -dynamiclib rl4/dqn.cpp -o build/rl4/dqn.dylib
/usr/bin/clang++ -arch arm64 -std=c++17 -O2 -Wall -Wextra -fobjc-arc -dynamiclib rl4/tile.mm -framework Cocoa -o build/rl4/tile.dylib
file build/rl4/*.dylib

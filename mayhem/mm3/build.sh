#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
test -f build/mm2/mm2_miis.so && test -f build/rl1/rl1_vision.so || sh mayhem/mm2/build.sh
mkdir -p build/mm3
# Reuse the existing native timer. Choose the first external screen when
# available, falling back to the primary if Sidecar disconnects during play.
grep -q 'NSScreen.screens.firstObject.visibleFrame' rl4/tile.mm
sed 's/NSScreen.screens.firstObject.visibleFrame/(NSScreen.screens.count>1 ? NSScreen.screens[1] : NSScreen.screens.firstObject).visibleFrame/;s/RL-4 Worker/MM-3 Worker/' \
  rl4/tile.mm > build/mm3/tile.mm
/usr/bin/clang++ -arch arm64 -std=c++17 -O2 -Wall -Wextra -fobjc-arc -dynamiclib \
  build/mm3/tile.mm -framework Cocoa -o build/mm3/tile.dylib
/usr/bin/clang++ -arch arm64 -std=c++17 -Wall -O3 -bundle -undefined dynamic_lookup \
  $(python3.14-config --includes) mayhem/mm3/hands.cpp -o build/mm3/mm3_hands.so
file build/mm3/mm3_hands.so

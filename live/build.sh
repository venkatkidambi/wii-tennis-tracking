#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
shasum -a 256 -c vision/frozen.sha256
mkdir -p build/live
/usr/bin/clang++ -arch arm64 -O3 -std=c++17 -Wall -Wextra -c vision/tracker.cpp -o build/live/tracker.o
/usr/bin/clang++ -arch arm64 -O3 -std=c++17 -Wall -Wextra -fobjc-arc \
    -bundle -undefined dynamic_lookup -Ivision $(python3.14-config --includes) \
    live/overlay.mm build/live/tracker.o -o build/live/tennis_live.so \
    -framework Cocoa -framework QuartzCore -framework Metal -framework IOKit
file build/live/tennis_live.so

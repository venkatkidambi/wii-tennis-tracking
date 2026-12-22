#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p build/m8
shasum -a 256 -c milestone7.3/tracker.sha256
shasum -a 256 -c milestone7.2/frozen.sha256
# Include the exact private types and engine, dropping only the CLI entry point.
sed '/^int main(/,$d' milestone7.2/tracker.cpp > build/m8/frozen.inc
/usr/bin/clang++ -arch arm64 -O3 -std=c++17 -Wall -Wextra -fobjc-arc \
    -bundle -undefined dynamic_lookup -Imilestone7.2 -Ibuild/m8 \
    $(python3.14-config --includes) milestone8/live.mm -o build/m8/tennis_live.so \
    -framework Cocoa -framework QuartzCore -framework Metal -framework IOKit
file build/m8/tennis_live.so

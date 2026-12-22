#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p build/m72
/usr/bin/clang++ -arch arm64 -std=c++17 -O3 -Wall -Wextra -Wpedantic milestone7.2/tracker.cpp -o build/m72/tracker
file build/m72/tracker

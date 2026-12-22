#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p build/m7
/usr/bin/clang++ -arch arm64 -std=c++17 -O3 -Wall -Wextra -Wpedantic milestone7/tracker.cpp -o build/m7/tracker
file build/m7/tracker

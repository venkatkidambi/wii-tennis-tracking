#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p build/m6
for name in recovery test; do
    /usr/bin/clang++ -std=c++17 -arch arm64 -O3 -Wall -Wextra -Wpedantic "milestone6/$name.cpp" -o "build/m6/$name"
done
file build/m6/recovery
build/m6/test

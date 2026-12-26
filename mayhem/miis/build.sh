#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
mkdir -p build/mm1
/usr/bin/clang++ -O3 -std=c++17 -arch arm64 -Wall -Wextra "$@" \
    mayhem/miis/players.cpp mayhem/miis/replay.cpp -o build/mm1/replay


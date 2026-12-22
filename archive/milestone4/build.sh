#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p build/m4
/usr/bin/clang++ -std=c++17 -O3 -arch arm64 -Wall -Wextra -Wpedantic milestone4/dic.cpp -o build/m4/dic
file build/m4/dic

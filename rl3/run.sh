#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export RL3_HOME="${RL3_HOME:-$PWD/build/rl3}"
test -f build/rl1/rl1_vision.so || sh rl1/build.sh
case "$1" in capture|evaluate) script="rl3/$1.py" ;; *) exit 2 ;; esac
case "$2" in train|validation|held) export RL3_SPLIT="$2" ;; *) exit 2 ;; esac
shift 2
test "$#" -gt 0
for boot in "$@"; do
  case "$boot" in ''|*[!0-9]*) exit 2 ;; esac
  export RL3_BOOT="$boot"
  sh rl0/run.sh "$script"
done

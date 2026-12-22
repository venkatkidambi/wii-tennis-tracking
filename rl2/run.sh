#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export RL2_LIBRARY="${RL2_LIBRARY:-$PWD/build/rl2/library}"
test -f build/rl1/rl1_vision.so || sh rl1/build.sh
case "${1:-}" in
  capture)
    case "$2" in train|held) ;; *) exit 2 ;; esac
    case "$3" in ""|*[!a-zA-Z0-9]*) echo "Expected an alphanumeric boot ID" >&2; exit 2 ;; esac
    export RL2_SPLIT="$2" RL2_DEST="$RL2_LIBRARY/$3"
    test ! -e "$RL2_DEST" || { echo "Capture directory exists. Use a new library." >&2; exit 1; }
    exec sh rl0/run.sh archive/rl/rl2/capture.py ;;
  smoke)
    export RL2_KEYS="$2"
    exec sh rl0/run.sh rl2/smoke.py ;;
  probe|score)
    export RL2_MODE="$1" RL2_KEYS="$2"
    exec sh rl0/run.sh archive/rl/rl2/probe.py ;;
  sweep|demo)
    export RL2_MODE="$1" RL2_KEYS="$2"
    exec sh rl0/run.sh archive/rl/rl2/experiment.py ;;
  *) echo "Expected capture, sweep, probe, score, smoke or demo" >&2; exit 2 ;;
esac

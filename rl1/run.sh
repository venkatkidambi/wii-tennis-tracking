#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
sh rl1/build.sh
case "${1:-demo}" in
  demo) exec sh rl0/run.sh rl1/example.py ;;
  validate)
    log=$(sh rl0/run.sh rl1/validate.py) || { printf '%s\n' "$log" >&2; exit 1; }
    printf '%s\n' "$log"
    run=$(printf '%s\n' "$log" | head -n 1)
    exec python3 -B rl1/report.py "$run" ;;
  *) echo "Use demo or validate" >&2; exit 1 ;;
esac

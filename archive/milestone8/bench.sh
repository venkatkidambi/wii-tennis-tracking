#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
case "$1" in
    all) sh milestone8/run.sh validate 0.0; speeds="0.0 1.0" ;;
    capped) speeds=1.0 ;;
    fast) speeds=0.0 ;;
    validate) exec sh milestone8/run.sh validate 0.0 ;;
    *) exit 2 ;;
esac
for speed in $speeds; do
    for mode in baseline bench bench baseline; do
        sh milestone8/run.sh "$mode" "$speed"
    done
done

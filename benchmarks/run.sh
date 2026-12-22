#!/bin/sh
# Independent profiles and a new report on every invocation.
set -eu
cd "$(dirname "$0")/.."
sh live/build.sh
M8_PARENT=$(mktemp -d "$PWD/build/live/batch.XXXXXXXX")
export M8_PARENT
case "${1:-check}" in
    check)
        sh live/launch.sh smoke 0.0
        sh live/launch.sh validate 0.0
        sh live/launch.sh baseline 1.0
        sh live/launch.sh bench 1.0
        speeds="" ;;
    all) sh live/launch.sh validate 0.0; speeds="0.0 1.0" ;;
    capped) speeds=1.0 ;;
    fast) speeds=0.0 ;;
    validate) sh live/launch.sh validate 0.0; speeds="" ;;
    *) exit 2 ;;
esac
for speed in $speeds; do
    for mode in baseline bench bench baseline; do
        sh live/launch.sh "$mode" "$speed"
    done
done
set --
for dir in "$M8_PARENT"/*; do
    if [ -f "$dir/run.csv" ]; then set -- "$@" "$dir"; fi
done
python3 -B benchmarks/report.py "$M8_PARENT/report" "$@"
echo "$M8_PARENT/report"

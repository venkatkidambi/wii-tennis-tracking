#!/bin/sh
# Final choice. One pass, native measurements plus visually verified predictions.
set -eu
cd "$(dirname "$0")/.."
if [ "$#" != 2 ]; then
    echo 'Usage: milestone7/run.sh SEED_U SEED_V < video.rgb > track.csv' >&2
    exit 2
fi
exec build/m7/tracker verified "$1" "$2" 1

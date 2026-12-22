#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
if [ "$#" != 2 ]; then
    echo "Usage: milestone7.2/run.sh SEED_U SEED_V < video.rgb > track.csv" >&2
    exit 2
fi
exec build/m72/tracker combined "$1" "$2" 1

#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
case "${1:-demo}" in
    play|demo|manual|validate) ;;
    *) echo "Usage: sh milestone8/launch.sh [play|demo|manual|validate]"; exit 2;;
esac
sh milestone8/build.sh
exec sh milestone8/run.sh "${1:-demo}" 1.0

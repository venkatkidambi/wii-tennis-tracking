#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
shasum -a 256 -c milestone7.3/design.sha256
while [ "$#" -gt 0 ]; do
  jobs=""
  for i in 1 2 3; do
    if [ "$#" -gt 0 ]; then
      sh milestone7.3/boot.sh "$1" &
      jobs="$jobs $!"
      shift
    fi
  done
  for pid in $jobs; do wait "$pid"; done
done

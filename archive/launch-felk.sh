#!/bin/sh
set -eu
root=$(cd "$(dirname "$0")" && pwd)
exec "$root/build/Binaries/DolphinQt.app/Contents/MacOS/DolphinQt" \
  --user "$root/User" --video_backend Metal "$@"

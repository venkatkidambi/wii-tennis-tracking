#!/bin/sh
set -eu
cd "$(dirname "$0")"
# Keep the original source, build and profiles intact. Use a local APFS clone.
dst="$PWD/build/m3"
mkdir -p "$dst"
if [ ! -d "$dst/felk-dolphin" ]; then
  cp -cR felk-dolphin "$dst/"
fi
if [ ! -L "$dst/.deps" ]; then ln -s "$PWD/.deps" "$dst/.deps"; fi
patch="$PWD/milestone2/frame-info.patch"
if ! git -C "$dst/felk-dolphin" apply --reverse --check "$patch" 2>/dev/null; then
  git -C "$dst/felk-dolphin" apply "$patch"
fi
patch="$PWD/milestone3/gx.patch"
if ! git -C "$dst/felk-dolphin" apply --reverse --check "$patch" 2>/dev/null; then
  git -C "$dst/felk-dolphin" apply "$patch"
fi
sed 's/local\.felk\.dolphin/local.felk.probe/' build-felk.sh > "$dst/build-felk.sh"
exec sh "$dst/build-felk.sh"

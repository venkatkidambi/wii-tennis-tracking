#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
# The annotated vision-v1.0 tag may be local to the original workspace.
vision=c703454c821ddae85b0654b3cb9316ce69e3edad
if git show-ref --verify --quiet refs/tags/vision-v1.0; then
    test "$(git rev-parse 'vision-v1.0^{commit}')" = "$vision"
fi
shasum -a 256 -c vision/frozen.sha256
git diff --exit-code "$vision" -- vision acquisition emulator live

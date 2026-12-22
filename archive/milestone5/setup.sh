#!/bin/sh
# For fresh installs, use only the Torch dependencies pinned for this Mac.
set -eu
cd "$(dirname "$0")/.."
python3 -IB -c 'import platform,sys; assert platform.machine()=="arm64" and sys.version_info[:2]==(3,14)'
mkdir -p build/m5
if [ ! -d build/m5/py ]; then
    python3 -IB -m pip install --target build/m5/py --no-deps --no-compile -r milestone5/requirements.txt
fi
weights=build/m5/tapir_checkpoint_panning.pt
if [ ! -f "$weights" ]; then
    curl -fLSs --retry 2 -o "$weights.part" https://storage.googleapis.com/dm-tapnet/tapir_checkpoint_panning.pt
    mv "$weights.part" "$weights"
fi
shasum -a 256 -c milestone5/model.sha256

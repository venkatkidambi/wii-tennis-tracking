#!/bin/sh
# Build the pinned Felk + M2 Metal backend in its own tree.
set -eu
cd "$(dirname "$0")/.."
root=$PWD
rev=a22afcb10b97c251e17e46f2982d4e37729d32a1
mkdir -p build/emulator
cd build/emulator
if [ ! -d felk-dolphin ]; then
  cp -cR "$root/felk-dolphin" .
fi
test "$(git -C felk-dolphin rev-parse HEAD)" = "$rev" || {
  echo "Expected Felk revision $rev" >&2
  exit 1
}
if [ ! -L .deps ]; then ln -s "$root/.deps" .deps; fi
apply_once() {
  patch="$root/emulator/patches/$2"
  if ! git -C "$1" apply --reverse --check "$patch" 2>/dev/null; then
    git -C "$1" apply "$patch"
  fi
}
apply_once felk-dolphin/Externals/fmt/fmt fmt-clang.patch
apply_once felk-dolphin frame-info.patch

export PATH="$PWD/.deps/tools/cmake/data/bin:$PWD/.deps/tools/bin:$PATH"
python=/opt/homebrew/opt/python@3.14/Frameworks/Python.framework/Versions/3.14
# Qt 6.8 assumes an AGL link stub exists. Modern SDKs omit it and Dolphin uses no AGL symbols.
# libusb must use pipe + fcntl on macOS 26 even when the build SDK advertises pipe2.
cmake -S felk-dolphin -B build -G Ninja \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_OSX_ARCHITECTURES=arm64 \
  -DCMAKE_OSX_DEPLOYMENT_TARGET=14.0 -DCMAKE_PREFIX_PATH="$PWD/.deps" \
  -DPython3_LIBRARY="$python/lib/libpython3.14.dylib" -DPython3_INCLUDE_DIR="$python/include/python3.14" \
  -DSDL2_DIR=/opt/homebrew/lib/cmake/SDL2 \
  '-DWrapOpenGL_AGL:STRING=$<0:AGL>' \
  -DHAVE_PIPE2:BOOL=OFF \
  -DENABLE_QT=ON -DENABLE_GENERIC=OFF -DENABLE_VULKAN=OFF \
  -DENABLE_TESTS=OFF -DUSE_SANITIZERS=OFF -DENABLE_NOGUI=OFF -DENABLE_CLI_TOOL=OFF \
  -DENABLE_LLVM=OFF -DENCODE_FRAMEDUMPS=OFF -DUSE_MGBA=OFF \
  -DUSE_RETRO_ACHIEVEMENTS=OFF -DUSE_DISCORD_PRESENCE=OFF -DUSE_UPNP=OFF \
  -DENABLE_AUTOUPDATE=OFF -DENABLE_ANALYTICS=OFF -DMACOS_CODE_SIGNING=OFF
cmake --build build --target dolphin-emu --parallel "${JOBS:-10}"

# Give the local bundle its own macOS preferences and leave game associations alone.
app="$PWD/build/Binaries/DolphinQt.app"
plist="$app/Contents/Info.plist"
plutil -replace CFBundleIdentifier -string local.felk.capture "$plist"
if plutil -extract CFBundleDocumentTypes xml1 -o /dev/null "$plist" 2>/dev/null; then
  plutil -remove CFBundleDocumentTypes "$plist"
fi
mkdir -p User
if [ ! -e build/Binaries/User ]; then
  ln -s ../../User build/Binaries/User
fi
touch build/Binaries/portable.txt
felk-dolphin/Tools/mac-codesign.sh -e "$PWD/felk-dolphin/Source/Core/DolphinQt/DolphinEmu.entitlements" - "$app"
codesign --verify --deep --strict "$app"
file "$app/Contents/MacOS/DolphinQt"

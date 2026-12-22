# Native Dolphin

The build uses the existing [Felk checkout](https://github.com/Felk/dolphin/tree/a22afcb10b97c251e17e46f2982d4e37729d32a1) in `felk-dolphin/` at revision `a22afcb10b97c251e17e46f2982d4e37729d32a1` with its initialized submodules. These local inputs and the tools under `.deps/` are not vendored. On this Mac the toolchain is Apple Clang, macOS SDK, Homebrew Python 3.14 with headers, SDL2, LZO, Qt Base/SVG 6.8.3, CMake 3.31.10 and Ninja 1.13.2. Qt lives under `.deps/`, CMake under `.deps/tools/cmake/data/bin` and Ninja under `.deps/tools/bin`.

Run `rtk proxy sh emulator/build.sh` from the root. It uses a local APFS copy under `build/emulator/`, applies the existing fmt compatibility and timestamped XFB patches once, builds the ARM64 Release target and verifies the ad-hoc signature. It leaves the M2 app under `build/m2/` alone. The old GX research probe stays in the archive. The copy persists across incremental builds. Update the copy explicitly if the checkout changes.

The active executable is `build/emulator/build/Binaries/DolphinQt.app/Contents/MacOS/DolphinQt`. The live launcher passes Metal, native resolution, single-core emulation, explicit XFB settings, an isolated user directory and the embedded script. The test `rtk proxy sh live/launch.sh smoke` checks ARM64, Python, emulated Wii boot constants and three frame-advance callbacks and exits automatically.

The configured SDK needs the original AGL and libusb workarounds. Qt's resource compiler also needs normal macOS CPU feature access. A restricted build sandbox can hide ARM NEON. See [original environment notes](../archive/README.md).

# Felk Dolphin on Apple Silicon

Open Terminal in this directory. If the fork is already running, use its game list or quit it before starting another instance on the same profile. Run `rtk proxy ./launch-felk.sh` for the GUI or use the following command to start Wii Sports directly.

```sh
rtk proxy ./launch-felk.sh --exec "$HOME/Documents/Emulation/Wii:Gamecube/Wii Sports (USA) (Rev 1).rvz"
```

The launcher runs the local `build/Binaries/DolphinQt.app` executable with Metal and an explicit `--user` path. This workspace’s `User/` holds its configuration, Wii NAND, saves, and cache. It starts with a separate profile and the same game search directory as regular Dolphin. Keep `User/` if rebuilding. The app also has a portable marker and a relative link to that directory beside the bundle. Keep the bundle in place so the marker still works.

## Check scripting

The GUI offers **View → Scripting → Add New Script**. For a console check, run

```sh
rtk proxy ./launch-felk.sh --script "$PWD/smoke.py" \
  -C Logger.Logs.Scripting=True -C Logger.Options.Verbosity=4 -C Logger.Options.WriteToConsole=True \
  --exec "$HOME/Documents/Emulation/Wii:Gamecube/Wii Sports (USA) (Rev 1).rvz"
```

Look for `FELK_SMOKE_PASS` in Terminal, then quit Dolphin normally. The script checks the host architecture and reads only the boot word and MEM1 size on frame-advance callbacks 1, 60, and 120. Expected values come from [Dolphin’s Wii boot setup](https://github.com/Felk/dolphin/blob/a22afcb10b97c251e17e46f2982d4e37729d32a1/Source/Core/Core/Boot/Boot_BS2Emu.cpp#L461-L463). The callback counts emulation events. It does not sample pixels or establish which frame was displayed.

### Verified on this Mac

On macOS 26.7.3 the Wii Sports USA Rev 1 disc booted in batch mode with a disposable profile at `build/Validation/`. The [runtime log](build/runtime.log) records embedded Python 3.14.4 and `0x0d15ea5e` and `0x01800000` at all three checks. The test reported `FELK_SMOKE_PASS` and exited with status 0. A [one-second process sample](build/runtime.sample.txt) shows ARM64 and active `Metal::StateTracker::DrawIndexed` calls. This check stopped during startup, before playing a match.

The regular Dolphin executable, preferences and files in its Config, Wii, GC and StateSaves directories matched all 48 pre-test SHA-256 checksums. The two manifests are in `build/regular-{before,after}.sha256`.

## Build

Quit the fork and run `rtk proxy ./build-felk.sh` to rebuild and sign from this checkout. It uses 10 build jobs by default. The build targets arm64 Release with the ARM64 JIT. The [fork](https://github.com/Felk/dolphin/tree/a22afcb10b97c251e17e46f2982d4e37729d32a1) links scripting unconditionally through CMake’s Python development package. The app bundles the native interpreter library. Keep Homebrew `python@3.14` installed for its standard library.

The workspace contains the shallow source clone in `felk-dolphin/` and local build tools in `.deps/`. CMake 3.31.10 and Ninja 1.13.2 came from PyPI. Qt Base and SVG 6.8.3 came from [Qt’s macOS archives](https://download.qt.io/online/qtsdkrepository/mac_x64/desktop/qt6_683/qt6_683/qt.qt6.683.clang_64/). The build uses Apple Clang 21, the macOS SDK, and existing Homebrew SDL2 and LZO. No global toolchain switch is needed.

The only source patch is in the pinned fmt submodule. Apple Clang 21 rejected a constant expression when two conversions of a compile-time format string produced different pointers. The checker now uses the same string view as the parser. The patch is already applied. To restore it after resetting that submodule, run `rtk git -C felk-dolphin/Externals/fmt/fmt apply "$PWD/fmt-clang.patch"`.

Two CMake settings address the installed SDK. The build omits Qt’s extra AGL link flag because the SDK lacks that framework stub. It also sets `HAVE_PIPE2=OFF` so libusb uses its existing `pipe` and `fcntl` fallback. The macOS 27 SDK declares `pipe2`, but calling it on macOS 26 caused the initial launch to crash.

The build script assigns the generated bundle a separate identifier, removes its file type claims and signs it locally with Dolphin’s JIT entitlements. Automatic updates, analytics, Vulkan, FFmpeg encoding, mGBA, RetroAchievements, Discord, UPnP, LLVM disassembly, tests and extra frontends are disabled.

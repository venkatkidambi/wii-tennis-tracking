#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export ROOT="$PWD"
script="${1:-rl0/validate.py}"
test -f "$script" || { echo "Expected an embedded Python script relative to the repository root" >&2; exit 1; }
game="$HOME/Documents/Emulation/Wii:Gamecube/Wii Sports (USA) (Rev 1).rvz"
app="$ROOT/build/emulator/build/Binaries/DolphinQt.app/Contents/MacOS/DolphinQt"
test -x "$app" || { echo "Build Dolphin with sh emulator/build.sh" >&2; exit 1; }
test -r "$game" || { echo "Missing $game" >&2; exit 1; }
mkdir -p build/rl0
RL0_RUN=$(mktemp -d "$ROOT/build/rl0/run.XXXXXXXX")
export RL0_RUN
echo "$RL0_RUN"
if [ "$script" = rl0/validate.py ]; then
  shasum -a 256 -c vision/frozen.sha256
  /usr/bin/clang++ -arch arm64 -std=c++17 -O3 -Wall -Ivision -bundle -undefined dynamic_lookup \
    $(python3.14-config --includes) rl0/tracker.cpp vision/tracker.cpp -o "$RL0_RUN/rl0_tracker.so"
fi
mkdir -p "$RL0_RUN/User/Config" "$RL0_RUN/User/Load"
# SDIOSlot0 opens this path on state load even with no card inserted.
# A sparse placeholder avoids formatting 128 MiB for every isolated boot.
/usr/sbin/mkfile -n 128m "$RL0_RUN/User/Load/WiiSD.raw"
printf '[Wiimote1]\nSource = 1\nExtension = None\n' > "$RL0_RUN/User/Config/WiimoteNew.ini"
"$app" --batch --no-python-subinterpreters --user "$RL0_RUN/User" --video_backend Metal --exec "$game" \
  --script "$ROOT/$script" -C Dolphin.Display.RenderToMain=True \
  -C Dolphin.Core.EmulationSpeed="0.0" -C Dolphin.Core.CPUThread=False \
  -C Dolphin.Core.WiiSDCard=False -C Dolphin.Core.WiiSDCardAllowWrites=False \
  -C Dolphin.DSP.Volume="0" -C Dolphin.Interface.ConfirmStop=False -C Graphics.Hardware.VSync=False \
  -C Graphics.Settings.InternalResolution=1 -C Graphics.Settings.FrameDumpsResolutionType=2 \
  -C Graphics.Enhancements.ForceTextureFiltering=1 \
  -C Graphics.Hacks.ImmediateXFBEnable=False -C Graphics.Hacks.SkipDuplicateXFBs=False \
  -C Graphics.Hacks.EarlyXFBOutput=True -C Logger.Logs.Scripting=True \
  -C Logger.Options.Verbosity=4 -C Logger.Options.WriteToConsole=True \
  > "$RL0_RUN/dolphin.log" 2>&1 || { tail -20 "$RL0_RUN/dolphin.log"; exit 1; }
grep -aE 'Script stdout:|Script stderr:' "$RL0_RUN/dolphin.log" | tail -14
grep -aq 'Script stdout: RL0_COMPLETE' "$RL0_RUN/dolphin.log"
if [ "$script" = rl0/validate.py ]; then
  python3 -B rl0/report.py "$RL0_RUN"
fi

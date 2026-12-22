#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export ROOT="$PWD" PLAN="$1" MODE="$2" SWING=32
case "$MODE" in baseline) backend=Null;; record) backend=Metal;; *) exit 2;; esac
game="$HOME/Documents/Emulation/Wii:Gamecube/Wii Sports (USA) (Rev 1).rvz"
app="$ROOT/build/m2/build/Binaries/DolphinQt.app/Contents/MacOS/DolphinQt"
test -x "$app" && test -r "$game" || exit 1
mkdir -p build/m7
CAPTURE_RUN=$(mktemp -d "$ROOT/build/m7/$MODE-$PLAN.XXXXXXXX")
export CAPTURE_RUN
echo "$CAPTURE_RUN"
mkdir -p "$CAPTURE_RUN/User/Config" "$CAPTURE_RUN/frames"
printf '[Wiimote1]\nSource = 1\nExtension = None\n' > "$CAPTURE_RUN/User/Config/WiimoteNew.ini"
"$app" --batch --no-python-subinterpreters --user "$CAPTURE_RUN/User" --video_backend "$backend" --exec "$game" \
  --script "$ROOT/milestone7/acquire.py" -C Dolphin.Display.RenderToMain=True \
  -C Dolphin.Core.EmulationSpeed=0.0 -C Dolphin.Core.CPUThread=False \
  -C Dolphin.DSP.Volume=0 -C Dolphin.Interface.ConfirmStop=False -C Graphics.Hardware.VSync=False \
  -C Graphics.Settings.InternalResolution=1 -C Graphics.Settings.FrameDumpsResolutionType=2 -C Graphics.Hacks.ImmediateXFBEnable=False \
  -C Graphics.Hacks.SkipDuplicateXFBs=False -C Graphics.Hacks.EarlyXFBOutput=True \
  -C Logger.Logs.Scripting=True -C Logger.Options.Verbosity=4 -C Logger.Options.WriteToConsole=True \
  > "$CAPTURE_RUN/dolphin.log" 2>&1
grep -aE 'Script stdout:|Script stderr:' "$CAPTURE_RUN/dolphin.log" | tail -12
grep -aq 'Script stdout: SESSION_PASS' "$CAPTURE_RUN/dolphin.log"

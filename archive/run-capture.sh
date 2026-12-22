#!/bin/sh
set -eu
cd "$(dirname "$0")"
game="${2:-$HOME/Documents/Emulation/Wii:Gamecube/Wii Sports (USA) (Rev 1).rvz}"
app="$PWD/build/m2/build/Binaries/DolphinQt.app/Contents/MacOS/DolphinQt"
test -x "$app" || { echo "Run ./build-capture.sh first" >&2; exit 1; }
test -r "$game" || { echo "Missing Wii Sports USA Rev 1 disc" >&2; exit 1; }
export MODE="${1:-record}" SWING="${SWING:-32}"
case "$MODE" in
  baseline|acquire|probe|record) script=capture.py ;;
  startup) script=milestone2/startup.py ;;
  *) echo "Expected baseline, acquire, probe, record or startup" >&2; exit 1 ;;
esac
case "$SWING" in 30|32) ;; *) echo "Swing offset must be 30 or 32" >&2; exit 1;; esac
export CAPTURE_RUN
CAPTURE_RUN=$(mktemp -d "$PWD/build/m2/$MODE.XXXXXXXX")
echo "Trial directory $CAPTURE_RUN"
mkdir -p "$CAPTURE_RUN/User/Config" "$CAPTURE_RUN/frames"
printf '[Wiimote1]\nSource = 1\nExtension = None\n' > "$CAPTURE_RUN/User/Config/WiimoteNew.ini"
# Raw XFB at 1x. Observe duplicate swaps as well as distinct frames.
"$app" --batch --no-python-subinterpreters --user "$CAPTURE_RUN/User" --video_backend Metal --exec "$game" \
  --script "$PWD/$script" -C Dolphin.Core.EmulationSpeed=0.0 -C Dolphin.Core.CPUThread=False \
  -C Dolphin.DSP.Volume=0 -C Dolphin.Interface.ConfirmStop=False -C Graphics.Hardware.VSync=False \
  -C Graphics.Settings.InternalResolution=1 -C Graphics.Settings.FrameDumpsResolutionType=2 -C Graphics.Hacks.ImmediateXFBEnable=False \
  -C Graphics.Hacks.SkipDuplicateXFBs=False -C Graphics.Hacks.EarlyXFBOutput=True \
  -C Logger.Logs.Scripting=True -C Logger.Options.Verbosity=4 -C Logger.Options.WriteToConsole=True \
  > "$CAPTURE_RUN/dolphin.log" 2>&1
grep -aE 'Script stdout:|Script stderr:' "$CAPTURE_RUN/dolphin.log" || true
grep -aq 'Script stdout: CAPTURE_PASS' "$CAPTURE_RUN/dolphin.log"
python3 milestone2/check.py "$CAPTURE_RUN"

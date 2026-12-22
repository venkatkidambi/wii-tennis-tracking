#!/bin/sh
set -eu
cd "$(dirname "$0")"
game="${2:-$HOME/Documents/Emulation/Wii:Gamecube/Wii Sports (USA) (Rev 1).rvz}"
export ROOT="$PWD" SWING="${SWING:-32}" MODE=record
backend=m2
task=${1:-record}
case "$task" in
  scan) script=scan.py; MODE=baseline ;;
  record) script=matrices.py ;;
  verify) script=matrices.py; backend=m3 ;;
  *) echo "Expected scan, record or verify" >&2; exit 1 ;;
esac
case "$SWING" in 30|32) ;; *) echo "Swing offset must be 30 or 32" >&2; exit 1;; esac
app="$ROOT/build/$backend/build/Binaries/DolphinQt.app/Contents/MacOS/DolphinQt"
test -x "$app" || { echo "Missing $app" >&2; exit 1; }
test -r "$game" || { echo "Missing Wii Sports USA Rev 1 disc" >&2; exit 1; }
mkdir -p build/m3
export CAPTURE_RUN
CAPTURE_RUN=$(mktemp -d "$PWD/build/m3/$task.XXXXXXXX")
echo "Trial directory $CAPTURE_RUN"
if [ "$backend" = m3 ]; then export GX_TRACE="$CAPTURE_RUN/gx.bin"; fi
mkdir -p "$CAPTURE_RUN/User/Config" "$CAPTURE_RUN/frames"
printf '[Wiimote1]\nSource = 1\nExtension = None\n' > "$CAPTURE_RUN/User/Config/WiimoteNew.ini"
"$app" --batch --no-python-subinterpreters --user "$CAPTURE_RUN/User" --video_backend Metal --exec "$game" \
  --script "$ROOT/milestone3/$script" -C Dolphin.Core.EmulationSpeed=0.0 -C Dolphin.Core.CPUThread=False \
  -C Dolphin.DSP.Volume=0 -C Dolphin.Interface.ConfirmStop=False -C Graphics.Hardware.VSync=False \
  -C Graphics.Settings.InternalResolution=1 -C Graphics.Settings.FrameDumpsResolutionType=2 -C Graphics.Hacks.ImmediateXFBEnable=False \
  -C Graphics.Hacks.SkipDuplicateXFBs=False -C Graphics.Hacks.EarlyXFBOutput=True \
  -C Logger.Logs.Scripting=True -C Logger.Options.Verbosity=4 -C Logger.Options.WriteToConsole=True \
  > "$CAPTURE_RUN/dolphin.log" 2>&1
grep -aE 'Script stdout:|Script stderr:' "$CAPTURE_RUN/dolphin.log" || true
grep -aq 'Script stdout: CAPTURE_PASS' "$CAPTURE_RUN/dolphin.log"
python3 milestone2/check.py "$CAPTURE_RUN"
if [ "$MODE" = record ]; then
  python3 -B milestone3/project.py "$CAPTURE_RUN"
  if [ "$backend" = m3 ]; then python3 -B milestone3/gx.py "$CAPTURE_RUN"; fi
fi

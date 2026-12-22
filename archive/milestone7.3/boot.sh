#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export ROOT="$PWD" PLAN="$1" MODE=record SWING=32
backend=Metal
shasum -a 256 -c milestone7.2/frozen.sha256 >/dev/null
shasum -a 256 -c milestone7.3/tracker.sha256 >/dev/null
case "$PLAN" in menu*) script=menu;; *) script=acquire;; esac
game="$HOME/Documents/Emulation/Wii:Gamecube/Wii Sports (USA) (Rev 1).rvz"
app="$ROOT/build/m2/build/Binaries/DolphinQt.app/Contents/MacOS/DolphinQt"
test -x "$app" && test -r "$game" || exit 1
mkdir -p build/m73
CAPTURE_RUN=$(mktemp -d "$ROOT/build/m73/$MODE-$PLAN.XXXXXXXX")
export CAPTURE_RUN
echo "$CAPTURE_RUN"
mkdir -p "$CAPTURE_RUN/User/Config" "$CAPTURE_RUN/frames"
printf '[Wiimote1]\nSource = 1\nExtension = None\n' > "$CAPTURE_RUN/User/Config/WiimoteNew.ini"
if [ "$script" = acquire ]; then
    mkfifo "$CAPTURE_RUN/stream"
    ffmpeg -v error -nostdin -f rawvideo -pixel_format rgb24 -video_size 640x456 -framerate 60 -i "$CAPTURE_RUN/stream" -an -c:v libx264rgb -preset veryfast -threads 3 -crf 0 "$CAPTURE_RUN/rgb.mkv" &
    encoder=$!
fi
"$app" --batch --no-python-subinterpreters --user "$CAPTURE_RUN/User" --video_backend "$backend" --exec "$game" \
  --script "$ROOT/milestone7.3/$script.py" -C Dolphin.Display.RenderToMain=True \
  -C Dolphin.Core.EmulationSpeed=0.0 -C Dolphin.Core.CPUThread=False \
  -C Dolphin.DSP.Volume=0 -C Dolphin.Interface.ConfirmStop=False -C Graphics.Hardware.VSync=False \
  -C Graphics.Settings.InternalResolution=1 -C Graphics.Settings.FrameDumpsResolutionType=2 -C Graphics.Hacks.ImmediateXFBEnable=False \
  -C Graphics.Hacks.SkipDuplicateXFBs=False -C Graphics.Hacks.EarlyXFBOutput=True \
  -C Logger.Logs.Scripting=True -C Logger.Options.Verbosity=4 -C Logger.Options.WriteToConsole=True \
  > "$CAPTURE_RUN/dolphin.log" 2>&1
grep -aE 'Script stdout:|Script stderr:' "$CAPTURE_RUN/dolphin.log" | tail -12
grep -aq 'Script stdout: SESSION_PASS' "$CAPTURE_RUN/dolphin.log"
if [ "$script" = acquire ]; then
    wait "$encoder"
fi

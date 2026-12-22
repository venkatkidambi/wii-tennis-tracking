#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export ROOT="$PWD" M8_MODE="$1" M8_SPEED="$2"
game="$HOME/Documents/Emulation/Wii:Gamecube/Wii Sports (USA) (Rev 1).rvz"
app="$ROOT/build/m2/build/Binaries/DolphinQt.app/Contents/MacOS/DolphinQt"
test -x "$app" && test -r "$game" && test -r build/m8/tennis_live.so || exit 1
M8_RUN=$(mktemp -d "$ROOT/build/m8/$M8_MODE-$M8_SPEED.XXXXXXXX")
export M8_RUN
echo "$M8_RUN"
mkdir -p "$M8_RUN/User/Config"
ini="$M8_RUN/User/Config/WiimoteNew.ini"
volume=0
case "$M8_MODE" in
    play)
        volume=70
        # Only copy the selected controller bindings into a new temporary profile.
        if [ -n "${M8_WIIMOTE_INI:-}" ]; then
            cp "$M8_WIIMOTE_INI" "$ini"
        else
            sed 's/^Extension = .*/Extension = None/' "$ROOT/User/Config/WiimoteNew.ini" > "$ini"
        fi ;;
    demo|manual|baseline|bench|validate)
        printf '[Wiimote1]\nSource = 1\nExtension = None\n' > "$ini" ;;
    *) exit 2 ;;
esac
"$app" --batch --no-python-subinterpreters --user "$M8_RUN/User" --video_backend Metal --exec "$game" \
  --script "$ROOT/milestone8/live.py" -C Dolphin.Display.RenderToMain=True \
  -C Dolphin.Core.EmulationSpeed="$M8_SPEED" -C Dolphin.Core.CPUThread=False \
  -C Dolphin.DSP.Volume="$volume" -C Dolphin.Interface.ConfirmStop=False -C Graphics.Hardware.VSync=False \
  -C Graphics.Settings.InternalResolution=1 -C Graphics.Settings.FrameDumpsResolutionType=2 \
  -C Graphics.Hacks.ImmediateXFBEnable=False -C Graphics.Hacks.SkipDuplicateXFBs=False \
  -C Graphics.Hacks.EarlyXFBOutput=True -C Logger.Logs.Scripting=True \
  -C Logger.Options.Verbosity=4 -C Logger.Options.WriteToConsole=True \
  > "$M8_RUN/dolphin.log" 2>&1 || { tail -20 "$M8_RUN/dolphin.log"; exit 1; }
grep -aE 'Script stdout:|Script stderr:' "$M8_RUN/dolphin.log" | tail -14
case "$M8_MODE" in play) exit 0;; esac
grep -aq 'Script stdout: LIVE_PASS' "$M8_RUN/dolphin.log"

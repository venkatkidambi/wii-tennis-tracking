#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export ROOT="$PWD" M8_MODE="${1:-demo}" M8_SPEED="${2:-1.0}"
game="$HOME/Documents/Emulation/Wii:Gamecube/Wii Sports (USA) (Rev 1).rvz"
app="$ROOT/build/emulator/build/Binaries/DolphinQt.app/Contents/MacOS/DolphinQt"
test -x "$app" || { echo "Build Dolphin with sh emulator/build.sh" >&2; exit 1; }
test -r "$game" || { echo "Missing $game" >&2; exit 1; }
script=live/session.py
if [ "$M8_MODE" = smoke ]; then
    script=emulator/smoke.py
elif [ "$#" -lt 2 ]; then
    sh live/build.sh
fi
mkdir -p build/live
M8_RUN=$(mktemp -d "${M8_PARENT:-$ROOT/build/live}/$M8_MODE-$M8_SPEED.XXXXXXXX")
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
    demo|manual|baseline|bench|validate|smoke)
        printf '[Wiimote1]\nSource = 1\nExtension = None\n' > "$ini" ;;
    *) exit 2 ;;
esac
"$app" --batch --no-python-subinterpreters --user "$M8_RUN/User" --video_backend Metal --exec "$game" \
  --script "$ROOT/$script" -C Dolphin.Display.RenderToMain=True \
  -C Dolphin.Core.EmulationSpeed="$M8_SPEED" -C Dolphin.Core.CPUThread=False \
  -C Dolphin.DSP.Volume="$volume" -C Dolphin.Interface.ConfirmStop=False -C Graphics.Hardware.VSync=False \
  -C Graphics.Settings.InternalResolution=1 -C Graphics.Settings.FrameDumpsResolutionType=2 \
  -C Graphics.Hacks.ImmediateXFBEnable=False -C Graphics.Hacks.SkipDuplicateXFBs=False \
  -C Graphics.Hacks.EarlyXFBOutput=True -C Logger.Logs.Scripting=True \
  -C Logger.Options.Verbosity=4 -C Logger.Options.WriteToConsole=True \
  > "$M8_RUN/dolphin.log" 2>&1 || { tail -20 "$M8_RUN/dolphin.log"; exit 1; }
grep -aE 'Script stdout:|Script stderr:' "$M8_RUN/dolphin.log" | tail -14
case "$M8_MODE" in
    play) exit 0 ;;
    smoke) grep -aq 'Script stdout: FELK_SMOKE_PASS' "$M8_RUN/dolphin.log"; exit ;;
esac
grep -aq 'Script stdout: LIVE_PASS' "$M8_RUN/dolphin.log"

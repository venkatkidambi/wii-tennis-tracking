#!/bin/sh
set -eu
cd "$(dirname "$0")"
game="${1:-$HOME/Documents/Emulation/Wii:Gamecube/Wii Sports (USA) (Rev 1).rvz}"
test -r "$game" || { echo "Missing Wii Sports USA Rev 1 disc" >&2; exit 1; }
export TENNIS_RUN
TENNIS_RUN=$(mktemp -d "$PWD/build/tennis.XXXXXXXX")
echo "Trial directory $TENNIS_RUN"
mkdir -p "$TENNIS_RUN/User/Config"
printf '[Wiimote1]\nSource = 1\nExtension = None\n' > "$TENNIS_RUN/User/Config/WiimoteNew.ini"

# Use the existing binary with a disposable guest profile. No screen data is used.
"$PWD/build/Binaries/DolphinQt.app/Contents/MacOS/DolphinQt" \
  --batch --user "$TENNIS_RUN/User" --video_backend Null --exec "$game" \
  --script "$PWD/tennis.py" -C Dolphin.Core.EmulationSpeed=0.0 \
  -C Dolphin.DSP.Volume=0 -C Dolphin.Interface.ConfirmStop=False \
  -C Logger.Logs.Scripting=True -C Logger.Logs.FileMon=True \
  -C Logger.Options.Verbosity=4 -C Logger.Options.WriteToConsole=True \
  > "$TENNIS_RUN/dolphin.log" 2>&1
grep -aE 'RPTnsScene/tns_Field|Script stdout:|Script stderr:' "$TENNIS_RUN/dolphin.log" || true
grep -aq 'Script stdout: TENNIS_PASS' "$TENNIS_RUN/dolphin.log"

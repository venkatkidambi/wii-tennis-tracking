"""Run from a terminal with python3 -B -u -m rl6.run."""
import argparse
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from rl5.frozen import ROOT,verify


def mirror(folder):
    # Stock Terminal for launches from an IDE. A nonblocking pipe keeps
    # display output off disk and allows the window to close independently.
    fifo = folder/"summary"
    os.mkfifo(fifo)
    fd = os.open(fifo,os.O_RDWR|os.O_NONBLOCK)
    cmd = folder/"RL6.command"
    cmd.write_text("""#!/bin/sh
printf '\\033]0;RL-6 Autonomous Tennis\\007\\033[8;9;113t\\033[3;7;32t'
exec cat "$(dirname "$0")/summary"
""")
    cmd.chmod(0o700)
    subprocess.run(["/usr/bin/open","-a","Terminal",str(cmd)],check=True)
    return fd


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--points",type=int,default=0,help="stop after N points, zero for continuous play")
    parser.add_argument("--terminal",action="store_true",help="also display the summary in Terminal.app")
    args = parser.parse_args()
    if args.points<0:
        parser.error("expected a nonnegative point count")
    verify()
    launcher = (ROOT/"rl0/run.sh").read_text()
    # Use the same native binary, isolated profile, Metal and RL-0 graphics flags.
    # Stream only script messages to stdout instead of persisting Dolphin logs.
    command,separator,_ = launcher.partition('  > "$RL0_RUN/dolphin.log"')
    if not separator or not command.rstrip().endswith(chr(92)):
        raise RuntimeError("unexpected RL-0 launch command")
    command = command.rstrip()[:-1].replace('EmulationSpeed="0.0"','EmulationSpeed="1.0"')
    command = command.replace("Display.RenderToMain=True","Display.RenderToMain=False")
    if 'EmulationSpeed="1.0"' not in command or 'Display.RenderToMain=False' not in command:
        raise RuntimeError("expected visible normal-speed renderer")
    with TemporaryDirectory(prefix="rl6.",dir="/private/tmp") as temp:
        fd = mirror(Path(temp)) if args.terminal else None
        try:
            env = dict(os.environ,RL6_POINTS=str(args.points))
            with subprocess.Popen(["sh","-c",command,"rl0/run.sh","rl6/session.py"],
                      cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                      text=True,errors="replace") as process:
                failed = False
                started = False
                for line in process.stdout:
                    if "Script stdout: RL6 " in line:
                        msg = line.split("Script stdout: RL6 ",1)[1].strip()
                        started = True
                        failed |= msg.startswith("FAIL")
                        print(msg,flush=True)
                        if fd is not None:
                            try:
                                os.write(fd,(msg+"\n").encode())
                            except BlockingIOError:
                                pass
                    elif "Script stderr:" in line or not started:
                        print(line.rstrip(),flush=True)
                if process.wait() or failed or not started:
                    raise SystemExit("Dolphin or RL-6 exited with an error")
        finally:
            if fd is not None:
                os.close(fd)


if __name__=="__main__":
    main()

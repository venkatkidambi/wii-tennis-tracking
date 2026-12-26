"""Relink only the three instrumented objects, with the original Ninja flags and frameworks."""
import json
from pathlib import Path
import shlex
import subprocess as sp

here = Path(__file__).resolve().parent
root = here.parents[1]
build = root/"build/emulator/build"
src = build.parent/"felk-dolphin/Source/Core"
out = root/"build/mm4"
out.mkdir(parents=True,exist_ok=True)
app = out/"DolphinQt.app"
base = build/"Binaries/DolphinQt.app"
exe = Path("Contents/MacOS/DolphinQt")


def run(*cmd,cwd=build):
    sp.run(cmd,cwd=cwd,check=True)


def libraries(binary):
    lines = sp.check_output(["otool","-L",binary],text=True).splitlines()
    return [line.strip().split(" (compatibility")[0] for line in lines[1:]]


run("clang++","-arch","arm64","-std=c++17","-O2","-Wall","-fobjc-arc","-dynamiclib",
    here/"host.mm","-framework","Cocoa","-framework","IOKit","-o",out/"host.dylib")
commands = json.loads((build/"compile_commands.json").read_text())
objects = []
for name in ("VideoCommon/Present.cpp","VideoCommon/FrameDumper.cpp","Scripting/Python/Modules/eventmodule.cpp"):
    source = src/name
    unit = out/source.name
    run("cp",source,unit)
    run("patch","-s",unit,here/(source.name+".patch"))
    [entry] = [e for e in commands if Path(e["file"])==source]
    cmd = shlex.split(entry["command"])
    obj = unit.with_suffix(".o")
    cmd[cmd.index("-o")+1] = str(obj)
    cmd[cmd.index(str(source))] = str(unit)
    run(*cmd,"-iquote",source.parent)
    objects.append(obj)

# Explicit objects take precedence over archive members. Keep every other object unchanged.
link = sp.check_output([root/".deps/tools/bin/ninja","-t","commands","dolphin-emu"],cwd=build,text=True)
cmd = shlex.split(link.splitlines()[-1].split(" && ")[1])
cmd[cmd.index("-o")+1] = str(out/"linked")
run(cmd[0],*objects,*cmd[1:],"-Wl,-export_dynamic")
if not app.exists():
    run("cp","-cR",base,app)
target = app/exe
run("mv",out/"linked",target)
bundled = {Path(s).name:s for s in libraries(base/exe) if s.startswith("@executable_path/")}
fix = ["install_name_tool","-add_rpath","@executable_path/../Frameworks/"]
for path in libraries(target):
    dest = bundled.get(Path(path).name)
    if dest and path!=dest:
        fix.extend(["-change",path,dest])
run(*fix,target)
run("codesign","--force","--sign","-","--timestamp=none","-o","runtime","--entitlements",
    src/"DolphinQt/DolphinEmu.entitlements",app)
run("codesign","--verify","--deep","--strict",app)
run("file",target)
assert set(libraries(target))==set(libraries(base/exe))

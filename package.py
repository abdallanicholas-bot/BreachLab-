"""Build a native, self-contained folder using the running platform."""
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
DIST=ROOT/"dist"
WORK=ROOT/"build"


def main():
    os.chdir(ROOT)
    if not (ROOT/"frontend/dist/index.html").exists():
        raise SystemExit("Build the frontend first.")
    WORK.mkdir(exist_ok=True)
    args=[sys.executable,"-m","PyInstaller","--clean","--noconfirm","--onedir",
          "--name","BreachLab","--noupx","--specpath",str(WORK),"--workpath",str(WORK),
          "--distpath",str(DIST),"--paths",str(ROOT/"backend"),
          "--add-data",str(ROOT/"backend/breachlab/migrations")+os.pathsep+"breachlab/migrations",
          "--add-data",str(ROOT/"frontend/dist")+os.pathsep+"frontend/dist",
          "--hidden-import","uvicorn.loops.asyncio","--hidden-import","uvicorn.protocols.http.h11_impl",
          "--exclude-module","playwright","--exclude-module","pytest","--exclude-module","tkinter",
          str(ROOT/"backend/desktop_entry.py")]
    subprocess.run(args,check=True)
    app=DIST/"BreachLab"
    for item in ("README.md","LICENSE","START_HERE.txt"):
        shutil.copy2(ROOT/item,app/item)
    licenses=app/"licenses"
    licenses.mkdir(exist_ok=True)
    for font in ("inter","jetbrains-mono"):
        shutil.copy2(ROOT/"frontend/node_modules/@fontsource-variable"/font/"LICENSE",licenses/(font+".txt"))
    for lib in ("react","react-dom","lucide-react","scheduler"):
        shutil.copy2(ROOT/"frontend/node_modules"/lib/"LICENSE",licenses/(lib+".txt"))
    system=platform.system()
    name="BreachLab-0.3.0-"+system+"-"+platform.machine()
    archive=shutil.make_archive(str(DIST/name),"zip" if system=="Windows" else "gztar",DIST,"BreachLab")
    print("Created",archive)


if __name__=="__main__":
    main()

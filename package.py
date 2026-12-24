"""Build a native, self-contained folder using the running platform."""
import argparse
import hashlib
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parent
DIST=ROOT/"dist"
WORK=ROOT/"build"


def verify_archive(archive):
    """Test a clean extraction of the archive we just built."""
    with tempfile.TemporaryDirectory(prefix="BreachLab install ") as tmp:
        if archive.endswith(".zip"):
            shutil.unpack_archive(archive, tmp)
        else:
            shutil.unpack_archive(archive, tmp, filter="data")
        app = Path(tmp) / "BreachLab"
        binary = app / ("BreachLab.exe" if os.name == "nt" else "BreachLab")
        if not binary.is_file() or not os.access(binary, os.X_OK):
            raise SystemExit("The extracted executable is missing or cannot run.")
        env = {**os.environ, "BREACHLAB_BINARY": str(binary), "BREACHLAB_BROWSER": "1"}
        subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_desktop.py", "-v"],
            cwd=ROOT / "backend", env=env, check=True,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Extract and test the built archive with Chromium")
    options = parser.parse_args()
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
    for item in ("README.md","LICENSE","START_HERE.txt","RELEASE.md"):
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
    print("Created", archive, flush=True)
    if options.verify:
        verify_archive(archive)
    with open(archive, "rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    Path(archive + ".sha256").write_text(f"{digest}  {Path(archive).name}\n", encoding="ascii")
    print("SHA-256", digest)


if __name__=="__main__":
    main()

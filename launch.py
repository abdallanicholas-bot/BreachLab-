"""Local installer and launcher for a trusted checkout or source ZIP."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
UI = ROOT / "frontend"
API = ROOT / "backend"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
STAMP = ENV / "breachlab-build.txt"


def build_id():
    fingerprint = hashlib.sha256()
    files = [API / "requirements.txt", UI / "package.json", UI / "package-lock.json",
             UI / "tsconfig.json", UI / "vite.config.ts", UI / "index.html"]
    for path in files + sorted((UI / "src").rglob("*")):
        if path.is_file():
            fingerprint.update(path.relative_to(ROOT).as_posix().encode())
            fingerprint.update(path.read_bytes())
    return fingerprint.hexdigest()


def install(version):
    npm, node = shutil.which("npm"), shutil.which("node")
    if not npm or not node:
        raise SystemExit("Install Node.js 24 with npm, reopen your terminal and retry.")
    if int(subprocess.check_output([node, "-p", "process.versions.node.split('.')[0]"])) < 24:
        raise SystemExit("Node.js 24 or newer is required by the launcher.")
    print("Installing local dependencies and building the interface…", flush=True)
    if not PYTHON.is_file():
        venv.create(ENV, with_pip=True)
    subprocess.run([PYTHON, "-m", "pip", "install", "-r", API / "requirements.txt"], check=True)
    subprocess.run([npm, "ci", "--no-audit", "--no-fund"], cwd=UI, check=True)
    subprocess.run([npm, "run", "build"], cwd=UI, check=True)
    STAMP.write_text(version, encoding="ascii")


def main():
    parser = argparse.ArgumentParser(description="Build and start a local BreachLab workspace")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--setup", action="store_true")
    parser.add_argument("--setup-only", action="store_true", help="Install and build without running the server")
    parser.add_argument("--rebuild", action="store_true")
    options = parser.parse_args()
    if sys.version_info < (3, 12):
        parser.error("Use Python 3.12 or newer.")
    if not 0 <= options.port <= 65535:
        parser.error("Port must be between 1 and 65535.")
    version = build_id()
    if (options.rebuild or not PYTHON.is_file() or not (UI / "dist/index.html").is_file()
            or not STAMP.exists() or STAMP.read_text(encoding="ascii") != version):
        install(version)
    if not options.setup_only:
        os.chdir(API)
        flags = [flag for flag,active in [("--no-browser",options.no_browser),("--setup",options.setup)] if active]
        os.execv(PYTHON, [str(PYTHON), "-m", "breachlab.desktop", "--port", str(options.port), *flags])


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit(f"Setup failed (exit {error.returncode}). Review the messages above and retry.") from None

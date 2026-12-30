#!/usr/bin/env python3
"""
NManager launcher.

This is the ONLY thing you need to run to play the game. It will, in order:

  1. Check that Python and Node are available (Node is only needed the very
     first time, to build the frontend).
  2. Create a Python virtual environment for the backend if one doesn't
     exist yet, and install its dependencies.
  3. Build the frontend (npm install + npm run build) if it hasn't been
     built yet, or if the source files have changed since the last build.
  4. Start the single backend server, which also serves the built frontend.
  5. Open your web browser to the game automatically.
  6. Keep running until you close this window or press Ctrl+C, at which
     point it shuts the server down cleanly.

You should not need to look at or understand any of the code below to play
the game -- just run this file (see PUBLISHING.txt for exactly how, on your
operating system) and everything else happens automatically.
"""

import os
import platform
import shutil
import socket
import hashlib
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND_DIR = ROOT / "backend"
FRONTEND_DIR = ROOT / "frontend"
FRONTEND_DIST = FRONTEND_DIR / "dist"
VENV_DIR = BACKEND_DIR / "venv"
PORT = 8000
URL = f"http://127.0.0.1:{PORT}"

IS_WINDOWS = platform.system() == "Windows"


def get_lan_ip():
    """Best-effort guess at this computer's IP address on the local WiFi/LAN
    network -- the address a phone on the same network would use to reach
    it, since '127.0.0.1' only means "this same computer" and doesn't work
    from anywhere else. Opens no real connection (UDP, nothing sent) --
    just asks the OS which local interface it would route through to reach
    the public internet, which is a reliable way to find the LAN-facing IP
    even on machines with multiple network adapters."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        return None
    finally:
        s.close()


def line(char="-", width=64):
    print(char * width)


def announce(message):
    line()
    print(message)
    line()


def fail(message):
    print()
    print("=" * 64)
    print("SOMETHING WENT WRONG")
    print("=" * 64)
    print(message)
    print()
    print("See PUBLISHING.txt for troubleshooting help, or share this message")
    print("if you're asking for help getting it fixed.")
    print()
    if IS_WINDOWS:
        input("Press Enter to close this window...")
    sys.exit(1)


def resolve_command(name):
    """Resolve a command name to its full path before handing it to
    subprocess.run(). This matters specifically on Windows: npm (and many
    other Node-ecosystem tools) is installed as a '.cmd' shim, not a '.exe'.
    shutil.which() correctly finds '.cmd' files (it understands PATHEXT),
    but subprocess.run(['npm', ...]) without shell=True often fails to
    *launch* a bare '.cmd' name on Windows, raising
    '[WinError 2] The system cannot find the file specified' even though
    npm is correctly installed and on PATH. Passing the fully resolved path
    (e.g. C:\\...\\npm.cmd) instead of the bare name avoids that failure."""
    resolved = shutil.which(name)
    return resolved if resolved else name


def run(cmd, cwd=None, env=None):
    """Run a command, streaming its output, and raise with a clear message
    if it fails. cmd is a list, e.g. ["npm", "install"]."""
    resolved_cmd = [resolve_command(cmd[0])] + cmd[1:]
    print(f"\n$ {' '.join(str(c) for c in cmd)}")
    try:
        result = subprocess.run(resolved_cmd, cwd=cwd, env=env)
    except FileNotFoundError as e:
        fail(f"Could not run '{cmd[0]}'. Is it installed and on your PATH?\n\n{e}")
    if result.returncode != 0:
        fail(f"Command failed (exit code {result.returncode}): {' '.join(str(c) for c in cmd)}")


def run_pip_install(py, requirements_path):
    """Like run(), but captures pip's output so we can recognize the
    'had to compile a package from source and failed' failure mode and
    explain it in plain language, instead of just dumping a wall of
    compiler/linker errors on the user.

    This happens most often when someone is on a brand-new Python version
    that's newer than what some package has a precompiled wheel for yet --
    pip falls back to building from source, which needs a C/Rust compiler
    toolchain that most people (reasonably) don't have installed."""
    cmd = [str(py), "-m", "pip", "install", "-r", str(requirements_path)]
    print(f"\n$ {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    output = (result.stdout or "") + (result.stderr or "")
    print(output)

    if result.returncode == 0:
        return

    wheel_build_failure = (
        "Failed building wheel" in output
        or "error: linker" in output
        or "Microsoft Visual C++" in output
        or "could not compile" in output
    )

    if wheel_build_failure:
        py_version = f"{sys.version_info.major}.{sys.version_info.minor}"
        fail(
            f"pip needed to compile a package from source and couldn't, because this\n"
            f"computer doesn't have a C/Rust build toolchain installed (that's normal --\n"
            f"most computers don't, and shouldn't need one just to play a game).\n\n"
            f"This usually means you're on a very new Python version ({py_version}) that some\n"
            f"package doesn't have a ready-to-use download for yet.\n\n"
            f"THE FIX: install a slightly older, well-supported Python version instead --\n"
            f"Python 3.12 is a safe choice. Get it from:\n"
            f"  https://www.python.org/downloads/release/python-3120/\n"
            f"(scroll down to 'Files' and pick the Windows installer for your system,\n"
            f"usually 'Windows installer (64-bit)'). During install, check the box that\n"
            f"says 'Add python.exe to PATH'.\n\n"
            f"Then delete the 'backend\\venv' folder inside this project, and run the\n"
            f"launcher again -- it will set everything up fresh using the new Python."
        )
    else:
        fail(f"Command failed (exit code {result.returncode}): {' '.join(cmd)}")


def check_python_version():
    if sys.version_info < (3, 10):
        fail(
            f"This needs Python 3.10 or newer. You have {sys.version.split()[0]}.\n"
            "Install a newer Python from https://www.python.org/downloads/ and try again."
        )


def check_node_available():
    if shutil.which("node") is None or shutil.which("npm") is None:
        fail(
            "Node.js (and npm) is required the first time you run this, to build the\n"
            "game's web interface. It looks like Node isn't installed, or isn't on your PATH.\n\n"
            "Install it from https://nodejs.org (choose the 'LTS' version), then run this\n"
            "launcher again."
        )


def venv_python_path():
    if IS_WINDOWS:
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python3"


def venv_pip_marker():
    """A small marker file we write after a successful 'pip install', so we
    can skip reinstalling every single launch (it's slow and needs no
    internet connection after the first time)."""
    return VENV_DIR / ".deps_installed"


def ensure_backend_ready():
    announce("Checking backend (Python) setup...")

    if not VENV_DIR.exists():
        print("Creating Python virtual environment (first run only)...")
        run([sys.executable, "-m", "venv", str(VENV_DIR)])

    py = venv_python_path()
    if not py.exists():
        fail(
            f"Expected to find a Python interpreter at:\n  {py}\n"
            "but it's missing. Try deleting the 'backend/venv' folder and running this again."
        )

    requirements = BACKEND_DIR / "requirements.txt"
    marker = venv_pip_marker()
    needs_install = (
        not marker.exists()
        or marker.stat().st_mtime < requirements.stat().st_mtime
    )
    if needs_install:
        print("Installing backend dependencies (first run only, needs internet)...")
        run([str(py), "-m", "pip", "install", "--quiet", "--upgrade", "pip"])
        run_pip_install(py, requirements)
        marker.write_text("ok")
    else:
        print("Backend dependencies already installed. Skipping.")


def compute_frontend_source_hash():
    """Hash of every file that affects the frontend build output (src/,
    public/, and the build config files) -- computed fresh on every launch.
    This deliberately replaces an earlier scheme that compared a manually-
    maintained ".build_version" string against a copy of itself in dist/:
    that only worked if every source change also remembered to bump the
    marker, and if it didn't, the launcher would silently keep serving an
    old build forever with no indication anything was wrong. A content hash
    can't go stale like that -- it always reflects what's actually on disk."""
    hasher = hashlib.sha256()
    watched_dirs = [FRONTEND_DIR / "src", FRONTEND_DIR / "public"]
    watched_files = [
        FRONTEND_DIR / "index.html",
        FRONTEND_DIR / "package.json",
        FRONTEND_DIR / "vite.config.js",
    ]
    paths = []
    for d in watched_dirs:
        if d.is_dir():
            paths.extend(p for p in d.rglob("*") if p.is_file())
    paths.extend(p for p in watched_files if p.is_file())
    for path in sorted(paths, key=lambda p: str(p.relative_to(FRONTEND_DIR))):
        hasher.update(str(path.relative_to(FRONTEND_DIR)).encode("utf-8"))
        hasher.update(path.read_bytes())
    return hasher.hexdigest()


def frontend_needs_build():
    if not FRONTEND_DIST.exists():
        return True
    index_html = FRONTEND_DIST / "index.html"
    if not index_html.exists():
        return True
    dist_hash_file = FRONTEND_DIST / ".build_hash"
    if not dist_hash_file.exists():
        # Covers both a genuinely first-ever build AND upgrading from the
        # old marker-file scheme, whose dist/ folders won't have this file
        # yet -- either way, the safe answer is to rebuild.
        return True
    return dist_hash_file.read_text().strip() != compute_frontend_source_hash()


def ensure_frontend_built():
    announce("Checking frontend (web interface) setup...")

    node_modules = FRONTEND_DIR / "node_modules"
    if not node_modules.exists():
        check_node_available()
        print("Installing frontend dependencies (first run only, needs internet)...")
        run(["npm", "install"], cwd=FRONTEND_DIR)
    else:
        print("Frontend dependencies already installed. Skipping.")

    if frontend_needs_build():
        check_node_available()
        print("Building the web interface (first run only, or after an update)...")
        run(["npm", "run", "build"], cwd=FRONTEND_DIR)
        (FRONTEND_DIST / ".build_hash").write_text(compute_frontend_source_hash())
    else:
        print("Web interface already built and up to date. Skipping.")


def wait_for_server(timeout_seconds=30):
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        try:
            urllib.request.urlopen(f"{URL}/api/saves", timeout=1)
            return True
        except Exception:
            time.sleep(0.5)
    return False


def start_server_and_open_browser():
    announce(f"Starting NManager at {URL} ...")

    py = venv_python_path()
    env = os.environ.copy()

    # Bind to 0.0.0.0 (all network interfaces), not just 127.0.0.1, so a
    # phone or tablet on the same WiFi network can also reach this computer
    # -- 127.0.0.1 only ever means "this same machine", which is fine for
    # the browser tab we open automatically below, but wouldn't work from
    # any other device.
    process = subprocess.Popen(
        [str(py), "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", str(PORT)],
        cwd=BACKEND_DIR,
        env=env,
    )

    try:
        if wait_for_server():
            print("\nServer is up. Opening your browser...")
            webbrowser.open(URL)
        else:
            print(
                f"\nThe server is taking longer than expected to start.\n"
                f"Once it's ready, open {URL} in your browser manually."
            )

        lan_ip = get_lan_ip()

        print()
        line("=")
        print(f"NManager is running at {URL}")
        if lan_ip:
            print()
            print(f"TO PLAY ON YOUR IPHONE OR IPAD:")
            print(f"  1. Make sure it's on the SAME WiFi network as this computer.")
            print(f"  2. Open Safari (must be Safari, not Chrome) and go to:")
            print(f"       http://{lan_ip}:{PORT}")
            print(f"  3. Tap the Share icon, then \"Add to Home Screen\".")
            print(f"     This adds an NManager icon that opens full-screen, like a real app.")
            print(f"  (If it won't connect, your computer's firewall may be blocking incoming")
            print(f"   connections the first time -- allow Python when prompted.)")
        print()
        print("Leave this window open while you play.")
        print("Close this window, or press Ctrl+C, to stop the game.")
        line("=")
        print()

        process.wait()
    except KeyboardInterrupt:
        print("\nStopping NManager...")
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
        print("Stopped.")


def main():
    print()
    announce("NManager — Cup Series League Sim")
    print("Setting things up. The first run takes a few minutes; after that,")
    print("starting the game takes just a few seconds.")

    check_python_version()
    ensure_backend_ready()
    ensure_frontend_built()
    start_server_and_open_browser()


if __name__ == "__main__":
    main()

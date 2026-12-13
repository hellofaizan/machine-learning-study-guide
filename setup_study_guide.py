#!/usr/bin/env python3
"""Set up Jupyter Notebook and download the course materials."""
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import venv

import download_courses
from guide_notebooks import NOTEBOOK_ENV
from guide_platform import WINDOWS, environment_bin, environment_python, lock_file


def ensure_windows_runtime():
    if not WINDOWS:
        return
    if sys.maxsize <= 2**32 or platform.machine().lower() not in {"amd64", "x86_64"}:
        raise OSError("Install 64-bit x86 Python to set up the Windows course environment.")
    import ctypes
    try:
        ctypes.WinDLL("msvcp140_1.dll")
    except OSError:
        print("Installing the Microsoft Visual C++ x64 runtime for TensorFlow…", flush=True)
        with TemporaryDirectory() as scratch:
            directory = Path(scratch)
            source = download_courses.https_file("https://aka.ms/vc14/vc_redist.x64.exe", directory)
            installer = source.rename(directory / "vc_redist.x64.exe")
            result = subprocess.run([installer, "/install", "/passive", "/norestart"])
            if result.returncode == 3010:
                raise OSError("Windows needs a restart to finish installing the C++ runtime. Rerun setup afterward.")
        try:
            ctypes.WinDLL("msvcp140_1.dll")
        except OSError as error:
            raise OSError("Install the Microsoft Visual C++ x64 runtime, then rerun setup.") from error


def install_notebook():
    NOTEBOOK_ENV.mkdir(exist_ok=True)
    with (NOTEBOOK_ENV / "setup.lock").open("a+b") as lock, TemporaryDirectory() as scratch:
        lock_file(lock)
        ensure_windows_runtime()
        uv = shutil.which("uv")
        if not uv:
            bootstrap = Path(scratch) / "bootstrap"
            venv.create(bootstrap, with_pip=True)
            subprocess.run([environment_python(bootstrap), "-m", "pip", "install", "uv>=0.8.22,<1"], check=True)
            uv = environment_bin(bootstrap) / ("uv.exe" if WINDOWS else "uv")
        python = environment_python(NOTEBOOK_ENV)
        if not python.is_file():
            subprocess.run([uv, "venv", "--allow-existing", "--python", "3.12", NOTEBOOK_ENV], check=True)
        # Keep Windows setup independent of Rust and MSVC Build Tools.
        wheels = ["--only-binary=:all:", "--no-binary=mitdeeplearning,gym,seqeval"] if WINDOWS else []
        subprocess.run(
            [uv, "pip", "install", "--python", python, "--torch-backend", "cpu", *wheels,
             "--build-constraints", Path(__file__).with_name("notebook-build-constraints.txt"),
             "-r", Path(__file__).with_name("notebook-requirements.txt")],
            check=True,
        )
        subprocess.run([uv, "pip", "check", "--python", python], check=True)


def main():
    parser = download_courses.course_parser(__doc__)
    args = parser.parse_args()
    try:
        if not args.verify:
            print("Setting up Jupyter Notebook and the course Python packages…", flush=True)
            install_notebook()
        return download_courses.download(args, parser, for_notebooks=True)
    except BlockingIOError:
        parser.exit(1, "Notebook setup is already running for this checkout.\n")
    except download_courses.DOWNLOAD_ERRORS as error:
        parser.exit(1, f"Setup failed. Rerun the command after resolving the error.\n{error}\n")


if __name__ == "__main__":
    sys.exit(main())

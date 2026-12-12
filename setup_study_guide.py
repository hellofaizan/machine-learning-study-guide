#!/usr/bin/env python3
"""Install the notebook environment, prepare course materials, and add the Linux launcher."""
import fcntl
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import venv

import download_courses
from guide_notebooks import NOTEBOOK_ENV


def install_notebook():
    NOTEBOOK_ENV.mkdir(exist_ok=True)
    with (NOTEBOOK_ENV / "setup.lock").open("a") as lock, TemporaryDirectory() as scratch:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        uv = shutil.which("uv")
        if not uv:
            bootstrap = Path(scratch) / "bootstrap"
            venv.create(bootstrap, with_pip=True)
            subprocess.run([bootstrap / "bin/python", "-m", "pip", "install", "uv"], check=True)
            uv = bootstrap / "bin/uv"
        python = NOTEBOOK_ENV / "bin/python"
        if not python.is_file():
            subprocess.run([uv, "venv", "--allow-existing", "--python", "3.12", NOTEBOOK_ENV], check=True)
        subprocess.run(
            [uv, "pip", "install", "--python", python, "--torch-backend", "cpu",
             "-r", Path(__file__).with_name("notebook-requirements.txt")],
            check=True,
        )
        subprocess.run([uv, "pip", "check", "--python", python], check=True)


def main():
    parser = download_courses.course_parser(__doc__, install_launcher=True)
    args = parser.parse_args()
    try:
        if not args.verify:
            print("Setting up Jupyter Notebook and the course Python packages…", flush=True)
            install_notebook()
        return download_courses.download(args, parser)
    except BlockingIOError:
        parser.exit(1, "Notebook setup is already running for this checkout.\n")
    except (OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Setup failed. Rerun the command after resolving the error.\n{error}\n")


if __name__ == "__main__":
    sys.exit(main())

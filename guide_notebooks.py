"""Open registered course notebooks in a local Jupyter Notebook server."""
from contextlib import suppress
import importlib.util
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Lock
from time import monotonic, sleep
from urllib.parse import quote

from guide_platform import WINDOWS, display_path, environment_python


NOTEBOOK_ENV = Path(__file__).resolve().with_name(".venv")


def is_notebook(path):
    return path.suffix.lower() == ".ipynb" and path.is_file()


class NotebookServer:
    def __init__(self, root, *, helpers=None):
        self.root = root
        self.helpers = helpers
        self.lock = Lock()
        self.closed = False
        self.runtime = None
        self.process = None
        self.port = None
        self.token = None

    def url_for(self, path):
        relative = path.relative_to(self.root).as_posix()
        with self.lock:
            if self.closed:
                raise OSError("The guide server is stopping.")
            if self.process is None or self.process.poll() is not None:
                self.start()
            return f"http://127.0.0.1:{self.port}/notebooks/{quote(relative)}?token={self.token}"

    def start(self):
        python = environment_python(NOTEBOOK_ENV)
        if not python.is_file():
            if importlib.util.find_spec("notebook") is None:
                raise OSError("Jupyter Notebook is unavailable. Run python3 setup_study_guide.py --skip-public.")
            python = Path(sys.executable)
        if self.runtime is None:
            self.runtime = TemporaryDirectory(prefix="ml-study-jupyter-")
        runtime = Path(self.runtime.name)
        log = runtime / "jupyter.log"
        self.token = secrets.token_urlsafe(24)
        tool_dirs = [str(python.parent)]
        if WINDOWS:
            tool_cache = self.root / ".course-downloads" / "tools"
            for executable in ("dot.exe", "ffmpeg.exe"):
                if tool := next((path for path in tool_cache.rglob(executable) if path.is_file()), None):
                    tool_dirs.append(display_path(tool.parent))
        env = {**os.environ, "JUPYTER_RUNTIME_DIR": str(runtime), "JUPYTER_CONFIG_DIR": str(runtime),
               "JUPYTER_TOKEN": self.token, "JUPYTER_PREFER_ENV_PATH": "1",
               "PATH": os.pathsep.join([*tool_dirs, os.environ.get("PATH", os.defpath)])}
        kernel = runtime / "kernels" / "python3" / "kernel.json"
        kernel.parent.mkdir(parents=True, exist_ok=True)
        spec = {"argv": [str(python), "-m", "ipykernel_launcher", "-f", "{connection_file}"],
                "display_name": "Python 3 (Study Guide)", "language": "python"}
        if self.helpers and (self.helpers / "miniai").is_dir():
            spec["env"] = {"PYTHONPATH": str(self.helpers)}
        kernel.write_text(json.dumps(spec), encoding="utf-8")
        env["JUPYTER_PATH"] = os.pathsep.join(filter(None, (str(runtime), env.get("JUPYTER_PATH"))))
        command = [python, "-m", "notebook", "--no-browser", "--ServerApp.ip=127.0.0.1",
                   "--ServerApp.port=0", "--ServerApp.base_url=/", f"--ServerApp.root_dir={self.root}",
                   "--ServerApp.terminals_enabled=False"]
        try:
            with log.open("w", encoding="utf-8") as output:
                self.process = subprocess.Popen(command, cwd=display_path(self.root), env=env, stdin=subprocess.DEVNULL,
                                                stdout=output, stderr=subprocess.STDOUT)
            info = runtime / f"jpserver-{self.process.pid}.json"
            deadline = monotonic() + 25
            while self.process.poll() is None and monotonic() < deadline:
                with suppress(FileNotFoundError, json.JSONDecodeError):
                    server = json.loads(info.read_text(encoding="utf-8"))
                    self.port = server["port"]
                    return
                sleep(0.1)
        except OSError as error:
            self.stop_process()
            raise OSError("Could not launch Jupyter Notebook. Rerun setup_study_guide.py.") from error
        self.stop_process()
        raise OSError(f"Jupyter Notebook did not start. See {log}. Rerun setup_study_guide.py if packages are missing.")

    def stop_process(self):
        process = self.process
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        self.process = None

    def close(self):
        with self.lock:
            self.closed = True
            self.stop_process()
            if self.runtime is not None:
                self.runtime.cleanup()
                self.runtime = None

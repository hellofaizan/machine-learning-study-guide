"""Open registered course notebooks in a local Jupyter Notebook server."""
from contextlib import suppress
from http.client import HTTPConnection, HTTPException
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

from guide_platform import WINDOWS, display_path, environment_python, linux_tool_directory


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
        launcher = "py -3.12" if WINDOWS else "python3"
        setup_hint = f"Run {launcher} setup_study_guide.py --skip-public from the project folder."
        if not python.is_file():
            if importlib.util.find_spec("notebook") is None:
                raise OSError(f"Jupyter Notebook is unavailable. {setup_hint}")
            python = Path(sys.executable)
        if self.runtime is not None:
            self.stop_process()
            self.runtime.cleanup()
        self.runtime = TemporaryDirectory(prefix="ml-study-jupyter-", ignore_cleanup_errors=WINDOWS)
        runtime = Path(self.runtime.name)
        log = runtime / "jupyter.log"
        self.token = secrets.token_urlsafe(24)
        tool_dirs = [str(python.parent)]
        cache = self.root / ".course-downloads"
        if WINDOWS:
            tool_cache = cache / "tools"
            for executable in ("dot.exe", "ffmpeg.exe"):
                if tool := next((path for path in tool_cache.rglob(executable) if path.is_file()), None):
                    tool_dirs.append(display_path(tool.parent))
        elif sys.platform.startswith("linux") and (tools := linux_tool_directory(cache)).is_dir():
            tool_dirs.append(str(tools))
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
            deadline = monotonic() + 45
            while self.process.poll() is None and monotonic() < deadline:
                # The Windows venv launcher starts Python as a child with a different PID.
                for info in runtime.glob("jpserver-*.json"):
                    with suppress(FileNotFoundError, json.JSONDecodeError):
                        server = json.loads(info.read_text(encoding="utf-8"))
                        self.port = server["port"]
                        return
                sleep(0.1)
        except OSError as error:
            self.stop_process()
            raise OSError(f"Could not launch Jupyter Notebook. {setup_hint}") from error
        token = self.token
        self.stop_process()
        detail = ""
        with suppress(OSError):
            detail = "\n".join(log.read_text(encoding="utf-8", errors="replace").replace(token, "[token]").splitlines()[-6:])
        message = f"Jupyter Notebook did not start. {setup_hint}"
        raise OSError(f"{message}\n{detail}" if detail else message)

    def stop_process(self):
        process = self.process
        if self.port is not None:
            connection = HTTPConnection("127.0.0.1", self.port, timeout=3)
            try:
                connection.request("POST", "/api/shutdown", headers={"Authorization": f"token {self.token}"})
                if connection.getresponse().status < 300 and process is not None:
                    process.wait(timeout=5)
            except (OSError, HTTPException, subprocess.TimeoutExpired):
                pass
            finally:
                connection.close()
        if process is not None and process.poll() is None:
            if WINDOWS:
                # Closing the launcher alone can leave its Jupyter child and kernels running.
                with suppress(OSError, subprocess.TimeoutExpired):
                    subprocess.run(["taskkill.exe", "/pid", str(process.pid), "/t", "/f"],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        self.process = None
        self.port = None

    def close(self):
        with self.lock:
            self.closed = True
            self.stop_process()
            if self.runtime is not None:
                self.runtime.cleanup()
                self.runtime = None

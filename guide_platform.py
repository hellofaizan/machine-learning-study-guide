"""Platform paths and file locks shared by the guide and its setup tools."""
import errno
import os
from pathlib import Path
import platform
import shlex


WINDOWS = os.name == "nt"
if WINDOWS:
    import msvcrt
else:
    import fcntl


def lock_file(handle):
    """Acquire an exclusive lock until the open file handle is closed."""
    if not WINDOWS:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return
    handle.seek(0)
    try:
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError as error:
        if error.errno in {errno.EACCES, errno.EAGAIN}:
            raise BlockingIOError(errno.EAGAIN, "File is locked") from error
        raise


def state_home():
    if override := os.environ.get("XDG_STATE_HOME"):
        return Path(override)
    if WINDOWS:
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    return Path.home() / ".local" / "state"


def library_path(path):
    path = path.expanduser().resolve()
    if not WINDOWS or str(path).startswith("\\\\?\\"):
        return path
    # Some offline lecture and lab paths exceed MAX_PATH with the default Windows policy.
    if str(path).startswith("\\\\"):
        return Path("\\\\?\\UNC\\" + str(path)[2:])
    return Path("\\\\?\\" + str(path))


def display_path(path):
    value = str(path)
    if WINDOWS:
        if value.startswith("\\\\?\\UNC\\"):
            return "\\\\" + value[8:]
        return value.removeprefix("\\\\?\\")
    return value


def terminal_path(path):
    value = display_path(path)
    if WINDOWS:
        return "'" + value.replace("'", "''") + "'"
    return shlex.quote(value)


def environment_bin(environment):
    return environment / ("Scripts" if WINDOWS else "bin")


def environment_python(environment):
    return environment_bin(environment) / ("python.exe" if WINDOWS else "python")


def linux_tool_directory(cache):
    return cache / "tools" / platform.machine().lower()

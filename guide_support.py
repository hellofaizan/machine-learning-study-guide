"""Course-map compatibility, local SQLite storage, and desktop app dispatch."""
import configparser
from contextlib import closing, contextmanager
import hashlib
import json
import mimetypes
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess

from guide_platform import WINDOWS, display_path, state_home

CATALOG_DIR = Path(__file__).with_name("catalog")
COURSE = json.loads((CATALOG_DIR / "ml-specialization.json").read_text(encoding="utf-8"))


def course_sources():
    return json.loads((CATALOG_DIR / "course-sources.json").read_text(encoding="utf-8"))


TEXT_TYPES = {".txt", ".md", ".srt", ".ipynb", ".py", ".csv", ".html", ".mplstyle"}
VIDEO_TYPES = {".mp4", ".m4v"}
EXERCISE_PREFIX = "exercise/ML-Specialization-Coursera/"
DEFAULT_APPS = [("xdg-open",), ("gio", "open")]
VLC_APPS = [("vlc",), ("flatpak", "run", "org.videolan.VLC")]
CODE_APPS = [
    ("code",), ("flatpak", "run", "com.visualstudio.code"),
    ("codium",), ("flatpak", "run", "com.vscodium.codium"),
]
FILE_ARGUMENT = re.compile(r"(?<!%)%[fFuU]")


def index_study_items():
    item_ids = set()
    for course in COURSE["courses"]:
        for week in course["weeks"]:
            for group in week["groups"]:
                for item in group["rows"]:
                    # Keep completion independent of the file index and search order.
                    key = json.dumps([week["id"], item["kind"], item["title"]])
                    item_id = hashlib.sha256(key.encode()).hexdigest()[:24]
                    item["progressId"] = item_id
                    item_ids.add(item_id)
    return item_ids


index_study_items()
FILE_VISIT_IDS = [hashlib.sha256(path.encode()).hexdigest()[:24] for path in COURSE["paths"]]


@contextmanager
def progress_store():
    directory = state_home() / "ml-course-map"
    directory.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(directory / "progress.sqlite3")) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS completed (
            course_root TEXT NOT NULL,
            item_id TEXT NOT NULL,
            PRIMARY KEY (course_root, item_id)
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS recent_visits (
            course_root TEXT NOT NULL,
            item_id TEXT NOT NULL,
            UNIQUE (course_root, item_id)
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS completion_days (
            course_root TEXT NOT NULL,
            item_id TEXT NOT NULL,
            study_day TEXT NOT NULL,
            PRIMARY KEY (course_root, item_id)
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS completion_undos (
            course_root TEXT NOT NULL,
            item_id TEXT NOT NULL,
            study_day TEXT NOT NULL,
            undone_at INTEGER NOT NULL,
            PRIMARY KEY (course_root, item_id)
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS study_checkins (
            course_root TEXT NOT NULL,
            study_day TEXT NOT NULL,
            PRIMARY KEY (course_root, study_day)
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS study_goals (
            course_root TEXT PRIMARY KEY,
            days_per_week INTEGER NOT NULL CHECK (days_per_week BETWEEN 1 AND 7)
        )""")
        # Keep dates in sync even if an older guide process is still open.
        db.execute("""CREATE TRIGGER IF NOT EXISTS record_completion_day AFTER INSERT ON completed BEGIN
            INSERT INTO completion_days VALUES (NEW.course_root, NEW.item_id, date('now', 'localtime'))
            ON CONFLICT (course_root, item_id) DO UPDATE SET study_day = excluded.study_day;
        END""")
        db.execute("""CREATE TRIGGER IF NOT EXISTS clear_completion_day AFTER DELETE ON completed BEGIN
            DELETE FROM completion_days WHERE course_root = OLD.course_root AND item_id = OLD.item_id;
        END""")
        # Observe the dates table so old and new versions can share progress safely.
        db.execute("""CREATE TRIGGER IF NOT EXISTS remember_completion_day
            AFTER DELETE ON completion_days BEGIN
            INSERT OR REPLACE INTO completion_undos
                VALUES (OLD.course_root, OLD.item_id, OLD.study_day, CAST(strftime('%s', 'now') AS INTEGER));
        END""")
        db.execute("""CREATE TRIGGER IF NOT EXISTS restore_completion_day
            AFTER INSERT ON completion_days BEGIN
            UPDATE completion_days SET study_day = COALESCE((
                SELECT study_day FROM completion_undos
                WHERE course_root = NEW.course_root AND item_id = NEW.item_id
                  AND undone_at >= CAST(strftime('%s', 'now') AS INTEGER) - 600
            ), NEW.study_day) WHERE course_root = NEW.course_root AND item_id = NEW.item_id;
            DELETE FROM completion_undos WHERE course_root = NEW.course_root AND item_id = NEW.item_id;
        END""")
        yield db


def indexed_path(root, relative):
    original = root / relative
    if relative.startswith(EXERCISE_PREFIX):
        direct = root / "exercise" / relative.removeprefix(EXERCISE_PREFIX)
        if direct.exists() or not original.exists():
            return direct
    return original


def available_commands(commands):
    for command in commands:
        if not shutil.which(command[0]):
            continue
        if command[0] == "flatpak":
            try:
                result = subprocess.run(
                    ["flatpak", "info", command[-1]], stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL, check=False, timeout=3,
                )
            except (OSError, subprocess.TimeoutExpired):
                continue
            if result.returncode:
                continue
        yield command


def preferred_apps(path):
    suffix = path.suffix.lower()
    if suffix in VIDEO_TYPES:
        return [("vlc", "VLC", vlc_commands())]
    if suffix in TEXT_TYPES - {".html"}:
        return [("code", "VS Code", CODE_APPS[:2]), ("codium", "VSCodium", CODE_APPS[2:])]
    return []


def vlc_commands():
    if not WINDOWS:
        return VLC_APPS
    folders = (os.environ.get(key) for key in ("ProgramFiles", "ProgramFiles(x86)"))
    return [("vlc.exe",), *((str(Path(folder) / "VideoLAN" / "VLC" / "vlc.exe"),)
                           for folder in folders if folder)]


def launch(path, command, name):
    cwd = path if path.is_dir() else path.parent
    if WINDOWS and not command:
        os.startfile(display_path(path))
    elif command[:2] == ("gio", "launch"):
        try:
            result = subprocess.run(
                [*command, str(path)], cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                check=False, timeout=5,
            )
        except subprocess.TimeoutExpired:
            return f"Open request sent to {name}."
        if result.returncode:
            raise ValueError(f"{name} could not open this file. Choose another app.")
    else:
        subprocess.Popen(
            [*command, display_path(path)], cwd=display_path(cwd),
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    return f"Open request sent to {name}."


def desktop_entries():
    data_home = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local/share")
    data_dirs = (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    flatpak_dirs = [str(Path.home() / ".local/share/flatpak/exports/share"), "/var/lib/flatpak/exports/share"]
    seen = set()
    for directory in dict.fromkeys([data_home, *data_dirs, *flatpak_dirs]):
        base = Path(directory) / "applications"
        if not base.is_absolute():
            continue
        for file in sorted(base.rglob("*.desktop")):
            desktop_id = "-".join(file.relative_to(base).parts)
            if desktop_id in seen:
                continue
            seen.add(desktop_id)
            config = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                config.read(file, encoding="utf-8")
                entry = config["Desktop Entry"]
            except (configparser.Error, OSError, UnicodeError, KeyError):
                continue
            if entry.get("Type") != "Application" or entry.get("Hidden") == "true":
                continue
            if entry.get("TryExec") and not shutil.which(entry["TryExec"]):
                continue
            name = entry.get("Name")
            if name:
                yield desktop_id, file, name, entry


def mime_handlers(path):
    mime_type = mimetypes.guess_type(path.name)[0]
    if path.suffix.lower() == ".ipynb":
        mime_type = "application/x-ipynb+json"
    if not mime_type:
        return None, set()
    try:
        result = subprocess.run(
            ["gio", "mime", mime_type], env={**os.environ, "LC_ALL": "C"},
            capture_output=True, text=True, errors="replace", timeout=3, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None, set()
    lines = result.stdout.splitlines()
    default = next((line.rsplit(": ", 1)[1] for line in lines if line.startswith("Default application") and ": " in line), None)
    registered = {line.strip() for line in lines if line.startswith(("\t", " ")) and line.strip().endswith(".desktop")}
    if default:
        registered.add(default)
    return default, registered


def app_choices(path):
    if WINDOWS:
        choices = [("default", "System default", (), "Use the Windows file association")]
        for key, name, commands in preferred_apps(path):
            if command := next(available_commands(commands), None):
                choices.append((key, name, command, "Suggested for this file"))
        return choices
    choices = []
    gio_available = shutil.which("gio")
    default_id, registered = mime_handlers(path) if gio_available else (None, set())
    desktops = list(desktop_entries()) if gio_available else []
    default_entry = next((app for app in desktops if app[0] == default_id), None)
    default_command = next(available_commands(DEFAULT_APPS), None)
    if default_entry:
        _, file, name, _ = default_entry
        choices.append(("default", name, ("gio", "launch", str(file)), "System default"))
    elif default_command:
        choices.append(("default", "System default", default_command, "Use your desktop's file association"))
    labels = {entry[1].casefold() for entry in choices}
    for key, name, commands in preferred_apps(path):
        command = next(available_commands(commands), None)
        if command and name.casefold() not in labels:
            choices.append((key, name, command, "Suggested for this file"))
            labels.add(name.casefold())
    recommended = []
    other = []
    for desktop_id, file, name, entry in desktops:
        if desktop_id == default_id or name.casefold() in labels:
            continue
        registered_app = desktop_id in registered
        if not registered_app and (entry.get("NoDisplay") == "true" or not FILE_ARGUMENT.search(entry.get("Exec", ""))):
            continue
        key = "desktop-" + hashlib.sha256(desktop_id.encode()).hexdigest()[:24]
        option = (key, name, ("gio", "launch", str(file)), "Registered for this file type" if registered_app else "")
        (recommended if registered_app else other).append(option)
    return choices + sorted(recommended, key=lambda option: option[1].casefold()) + sorted(other, key=lambda option: option[1].casefold())

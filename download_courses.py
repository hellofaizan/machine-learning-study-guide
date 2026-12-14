#!/usr/bin/env python3
"""Download the study guide’s offline course library or import local archives."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import closing
from dataclasses import dataclass
import gzip
import hashlib
from http.client import HTTPException
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import shutil
import stat
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from time import sleep
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import zipfile

from guide_platform import WINDOWS, display_path, library_path, linux_tool_directory, lock_file
from guide_support import course_sources
import ml_learning_path as guide


PROGRAMS = guide.PROGRAM_DIRECTORIES
DOWNLOAD_ERRORS = (OSError, ValueError, zipfile.BadZipFile, tarfile.TarError, subprocess.CalledProcessError)
ARCHIVE_SUFFIXES = (".zip", ".tar.gz", ".tar.xz", ".tar.bz2", ".tgz", ".tar")
WINDOWS_COURSE_NAMES = {
    "Course 2 - Improving Deep Neural Networks: Hyperparameter Tuning, Regularization":
    "Course 2 - Improving Deep Neural Networks - Hyperparameter Tuning, Regularization",
}
WINDOWS_INVALID_NAME = re.compile(
    r'[<>:"|?*\x00-\x1f]|[ .]$|^(?:CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|COM[1-9¹²³]|LPT[1-9¹²³]) *(?:\.|$)',
    re.IGNORECASE,
)
WINDOWS_DOWNLOAD_TOOLS = (
    ("https://github.com/aria2/aria2/releases/download/release-1.37.0/aria2-1.37.0-win-64bit-build1.zip",
     "67d015301eef0b612191212d564c5bb0a14b5b9c4796b76454276a4d28d9b288",
     {"aria2c": "aria2-1.37.0-win-64bit-build1/aria2c.exe"}),
    ("https://github.com/GyanD/codexffmpeg/releases/download/9.1/ffmpeg-9.1-essentials_build.zip",
     "b9bbbb3acece000cbeec994f856649354e52c773807841e78908374b24d658fd",
     {"ffmpeg": "ffmpeg-9.1-essentials_build/bin/ffmpeg.exe",
      "ffprobe": "ffmpeg-9.1-essentials_build/bin/ffprobe.exe"}),
    ("https://github.com/denoland/deno/releases/download/v2.9.9/deno-x86_64-pc-windows-msvc.zip",
     "efdeb5d780faba02b4af2dddaaae6b360c188f97f0e43774df56e0240b7aeade", {"deno": "deno.exe"}),
    ("https://github.com/yt-dlp/yt-dlp/releases/download/2026.12.12/yt-dlp.exe",
     "4ecf269cf8d492df9a1e5c8b52658a2b531bb18cb7739045229707fa3d8c76b6", {"yt-dlp": None}),
    ("https://gitlab.com/api/v4/projects/4207231/packages/generic/graphviz-releases/16.1.2/"
     "windows_10_cmake_Release_Graphviz-16.1.2-win64.zip",
     "0924501672e796e05d3b6dd402d518e352ed28e9329dc668f40ce52357aa9f4b",
     {"dot": "Graphviz-16.1.2-win64/bin/dot.exe"}),
)

LINUX_DOWNLOAD_TOOLS = {
    "x86_64": {
        "aria2c": ("https://github.com/abcfy2/aria2-static-build/releases/download/1.37.0/aria2-x86_64-linux-musl_static.zip",
                   "e0a09b12ef67f35f8a8e4fdddbec851d235b7c31da549d0578bff459032b499a"),
        "deno": ("https://github.com/denoland/deno/releases/download/v2.9.9/deno-x86_64-unknown-linux-gnu.zip",
                 "96d071a7efe3104f3aab665ea4cfd7be8268a9b0e1ecdb4648b0108da91dd909"),
        "ffmpeg": ("https://github.com/eugeneware/ffmpeg-static/releases/download/b6.1.1/ffmpeg-linux-x64.gz",
                   "bfe8a8fc511530457b528c48d77b5737527b504a3797a9bc4866aeca69c2dffa"),
        "ffprobe": ("https://github.com/eugeneware/ffmpeg-static/releases/download/b6.1.1/ffprobe-linux-x64.gz",
                    "25d9b6ccb05e3d9de9e04e31e2506d8dd7f9f0418981965ac6df12e8d3afd067"),
        "yt-dlp": ("https://github.com/yt-dlp/yt-dlp/releases/download/2026.12.12/yt-dlp_linux",
                   "57fb976d662123be366065e364f0f4a8924007c2988c7b1ca3b309201333cc7a"),
    },
    "aarch64": {
        "aria2c": ("https://github.com/abcfy2/aria2-static-build/releases/download/1.37.0/aria2-aarch64-linux-musl_static.zip",
                   "0c681a89a40e0f82d1f5137608e86257eb0af201459c002941ea098f2b8c26b6"),
        "deno": ("https://github.com/denoland/deno/releases/download/v2.9.9/deno-aarch64-unknown-linux-gnu.zip",
                 "038787cef2029b4c8260abfea17bbfd7b7af2d62e023d4d629d0006848c36df1"),
        "ffmpeg": ("https://github.com/eugeneware/ffmpeg-static/releases/download/b6.1.1/ffmpeg-linux-arm64.gz",
                   "754a678672298bc68156adff58aa7385a592c2b30b1d0ae8750c45c915c4bac0"),
        "ffprobe": ("https://github.com/eugeneware/ffmpeg-static/releases/download/b6.1.1/ffprobe-linux-arm64.gz",
                    "2ab6aba60ee84412dff9188720703376cb4e7aaf7e0b5e43aa8249f2acae5bf8"),
        "yt-dlp": ("https://github.com/yt-dlp/yt-dlp/releases/download/2026.12.12/yt-dlp_linux_aarch64",
                   "13bfe554bc33a4c476a57f95484ddc3003a67d57381002ce2193005b84cbb81a"),
    },
}


@dataclass(frozen=True)
class Package:
    name: str
    source: str
    destination: Path
    marker: str
    pdf: bool = False


def github(repo, revision):
    return f"https://codeload.github.com/{repo}/zip/{revision}"


def public_packages(root):
    ml, dl, mit, fast = (root / PROGRAMS[key] for key in PROGRAMS)
    yield Package("Machine Learning Specialization exercises",
                  github("karkir0003/ML-Specialization-Coursera", "31d01b28e0e76632c67a8db84974118bec9df946"),
                  ml / "exercise", "Course 1 - Supervised Machine Learning (Regression and Classification)/Week 3/labs/C1_W3_Lab08_Overfitting_Soln.ipynb")
    yield Package("Deep Learning Specialization exercises",
                  github("karkir0003/Deep-Learning-Specialization-Coursera", "70fa1f349e6e82c019197e3007505f016e43d9d4"),
                  dl / "exercise", "Course 5 - Sequence Models")
    yield Package("MIT labs", github("MITDeepLearning/introtodeeplearning", "e44754eac7a61d489fb07a68245bfbb290823228"),
                  mit / "exercise", "lab3/LLM_Finetuning.ipynb")
    yield Package("fast.ai Part 1", github("fastai/course22", "230390584ba5b990e20487d68681a9ec5b258eff"),
                  fast / "exercise", "01-jupyter-notebook-101.ipynb")
    yield Package("fast.ai Part 2", github("fastai/course22p2", "df9323235bc395b5c2f58a3d08b83761947b9b93"),
                  fast / "exercise" / "Part 2", "nbs/01_matmul.ipynb")
    yield Package("fast.ai book", github("fastai/fastbook", "971f0289c3d0bda81868d3c028a832c6ee380b58"),
                  fast / "exercise" / "Book", "01_intro.ipynb")
    for number in range(1, 10):
        name = f"6S191_MIT_DeepLearning_L{number}.pdf"
        yield Package(f"MIT slides {number}", "https://introtodeeplearning.com/2026/slides/" + name,
                      mit / "slides", name, pdf=True)


def sha256(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


class HTTPSRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, newurl):
        if urlsplit(newurl).scheme != "https":
            raise ValueError("Remote downloads must redirect to HTTPS.")
        return super().redirect_request(request, fp, code, message, headers, newurl)


def transfer_with_python(url, partial):
    opener = build_opener(HTTPSRedirect())
    for attempt in range(4):
        offset = partial.stat().st_size if partial.is_file() else 0
        headers = {"Range": f"bytes={offset}-"} if offset else {}
        try:
            with opener.open(Request(url, headers=headers), timeout=45) as response:
                if response.status == 206:
                    content_range = response.headers.get("Content-Range", "")
                    match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", content_range)
                    if not match or int(match[1]) != offset or int(match[2]) != int(match[3]) - 1:
                        raise OSError("The server returned an unexpected byte range.")
                    expected = int(match[3])
                else:
                    offset = 0
                    length = response.headers.get("Content-Length")
                    expected = int(length) if length is not None else None
                with partial.open("ab" if offset else "wb") as output:
                    shutil.copyfileobj(response, output, 1024 * 1024)
                    if expected is not None and output.tell() != expected:
                        raise OSError("The HTTPS response was incomplete.")
            return
        except (OSError, HTTPException) as error:
            if isinstance(error, HTTPError):
                error.close()
                if error.code == 416 and offset:
                    partial.unlink()
            if attempt == 3:
                raise OSError(f"HTTPS transfer failed. Retry to resume any partial data. {error}") from error
            sleep(2 ** attempt)


def transfer_with_curl(curl, url, partial):
    command = [
        curl, "--fail", "--location", "--silent", "--show-error", "--proto", "=https",
        "--proto-redir", "=https", "--connect-timeout", "20", "--speed-limit", "1024",
        "--speed-time", "45", "--retry", "3", "--retry-all-errors", "--output", display_path(partial),
    ]
    result = subprocess.run([*command, "--continue-at", "-", "--", url], stderr=subprocess.DEVNULL)
    if result.returncode in {22, 33, 36} and partial.exists() and partial.stat().st_size:
        # Some servers reject Range or return 416 for a fully transferred partial file.
        partial.unlink()
        result = subprocess.run([*command, "--", url], stderr=subprocess.DEVNULL)
    if result.returncode:
        raise OSError(f"Transfer failed (curl {result.returncode}). Retry to resume any partial data.")


def https_file(url, cache, digest=None):
    if urlsplit(url).scheme != "https":
        raise ValueError("Remote archives must use HTTPS.")
    complete = cache / hashlib.sha256(url.encode()).hexdigest()
    if complete.is_file() and (not digest or sha256(complete) == digest):
        return complete
    partial = complete.with_suffix(".part")
    if curl := shutil.which("curl"):
        transfer_with_curl(curl, url, partial)
    else:
        transfer_with_python(url, partial)
    if digest and sha256(partial) != digest:
        partial.unlink()
        raise ValueError("SHA-256 mismatch. Check that the URL and digest refer to the same archive.")
    partial.replace(complete)
    return complete


def prepare_windows_tools(cache, programs, *, for_notebooks=False):
    if not WINDOWS:
        return {}
    wanted = {"aria2c"} if "dl" in programs else set()
    if {"ml", "mit", "fast"}.intersection(programs):
        wanted.update(("ffmpeg", "deno", "yt-dlp"))
    if for_notebooks:
        wanted.update(("ffmpeg", "dot"))
    tools = {}
    for url, digest, members in WINDOWS_DOWNLOAD_TOOLS:
        if not wanted.intersection(members):
            continue
        # Keep each tool's DLLs and plugins beside its executable.
        destination = cache / "tools" / digest[:12]
        executables = {name: member or f"{name}.exe" for name, member in members.items()}
        if not all(present(destination / relative) for relative in executables.values()):
            print(f"Setting up {next(iter(members))} for Windows…", flush=True)
            archive = https_file(url, cache, digest)
            destination.parent.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=destination.parent) as scratch:
                stage = Path(scratch)
                if url.endswith(".zip"):
                    unpack(archive, stage)
                else:
                    relative, = executables.values()
                    shutil.copyfile(archive, stage / relative)
                if not all(present(stage / relative) for relative in executables.values()):
                    raise ValueError(f"The Windows tool archive is missing an executable: {url}")
                merge(stage, destination)
            archive.unlink()
        tools.update({name: display_path(destination / relative) for name, relative in executables.items()})
    return tools


def install_linux_tool(cache, directory, name, url, digest):
    executable = directory / name
    stamp = directory / f"{name}.sha256"
    digest_bytes = digest.encode()
    if present(executable) and os.access(executable, os.X_OK) and stamp.is_file() and stamp.read_bytes() == digest_bytes:
        return str(executable)
    print(f"Setting up {name} for Linux…", flush=True)
    archive = https_file(url, cache, digest)
    directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=directory) as scratch:
        staged = Path(scratch) / name
        if url.endswith(".zip"):
            with zipfile.ZipFile(archive) as package, package.open(name) as incoming, staged.open("wb") as outgoing:
                shutil.copyfileobj(incoming, outgoing)
        elif url.endswith(".gz"):
            with gzip.open(archive, "rb") as incoming, staged.open("wb") as outgoing:
                shutil.copyfileobj(incoming, outgoing)
        else:
            shutil.copyfile(archive, staged)
        staged.chmod(0o755)
        staged.replace(executable)
        staged.write_bytes(digest_bytes)
        staged.replace(stamp)
    archive.unlink()
    return str(executable)


def prepare_linux_tools(cache, *, streaming, torrent):
    if not sys.platform.startswith("linux"):
        return {}
    directory = linux_tool_directory(cache)
    available = LINUX_DOWNLOAD_TOOLS.get(directory.name, {})
    tools = {}
    wanted = set()
    if torrent:
        if aria := shutil.which("aria2c"):
            tools["aria2c"] = aria
        else:
            wanted.add("aria2c")
    if streaming:
        wanted.update(("deno", "yt-dlp"))
        ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
        if ffmpeg and ffprobe and Path(ffmpeg).parent == Path(ffprobe).parent:
            tools.update(ffmpeg=ffmpeg, ffprobe=ffprobe)
        else:
            wanted.update(("ffmpeg", "ffprobe"))
    for name in sorted(wanted & available.keys()):
        tools[name] = install_linux_tool(cache, directory, name, *available[name])
    return tools


def archive_path(name, *, windows=WINDOWS):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name or PureWindowsPath(name).drive:
        raise ValueError("Archive contains an unsafe path.")
    if windows:
        parts = [WINDOWS_COURSE_NAMES.get(part, part) for part in path.parts]
        if any(WINDOWS_INVALID_NAME.search(part) for part in parts):
            raise ValueError(f"Archive path is invalid on Windows: {name}")
        return PurePosixPath(*parts)
    return path


def unpack(archive, target, public_links=False):
    """Extract regular files into a fresh staging folder before touching the course library."""
    is_zip = zipfile.is_zipfile(archive)
    opener = zipfile.ZipFile if is_zip else tarfile.open
    with opener(archive) as source:
        members = source.infolist() if is_zip else source.getmembers()
        if not members:
            raise ValueError("The archive has no files.")
        paths = [archive_path(entry.filename if is_zip else entry.name) for entry in members]
        sizes = [entry.file_size if is_zip else entry.size for entry in members]
        if sum(sizes) > shutil.disk_usage(target).free:
            raise OSError("Insufficient free space for this archive.")
        aliases = []
        for entry, path in zip(members, paths):
            if ".git" in path.parts:
                continue
            folder = entry.is_dir() if is_zip else entry.isdir()
            if is_zip:
                mode = stat.S_IFMT(entry.external_attr >> 16)
                regular = mode in (0, stat.S_IFREG)
            else:
                regular = entry.isfile()
            out = target.joinpath(*path.parts)
            if folder:
                out.mkdir(parents=True, exist_ok=True)
            elif regular and path.parts:
                out.parent.mkdir(parents=True, exist_ok=True)
                with closing(source.open(entry) if is_zip else source.extractfile(entry)) as incoming, out.open("xb") as file:
                    shutil.copyfileobj(incoming, file, 1024 * 1024)
            elif public_links and is_zip and mode == stat.S_IFLNK:
                aliases.append((out, source.read(entry).decode()))
            else:
                raise ValueError("Archive contains a symbolic link or special file.")
        # Pinned public snapshots use a few aliases. Publish their in-tree targets as
        # ordinary files, leaving broken and cyclic aliases out of the library.
        for out, relative in aliases:
            out.parent.mkdir(parents=True, exist_ok=True)
            try:
                original = (out.parent / relative).resolve(strict=True)
            except (FileNotFoundError, RuntimeError):
                continue
            if not original.is_relative_to(target.resolve()):
                raise ValueError("Public archive contains an out-of-tree link.")
            if out.is_relative_to(original):
                continue
            if original.is_dir():
                shutil.copytree(original, out, copy_function=link_or_copy)
            else:
                link_or_copy(original, out)


def redirected(path):
    if not WINDOWS:
        return path.is_symlink()
    try:
        return bool(path.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    except FileNotFoundError:
        return False


def link_or_copy(source, target):
    try:
        os.link(source, target)
    except OSError as error:
        if not WINDOWS or getattr(error, "winerror", None) not in {1, 17, 50}:
            raise
        # A Windows volume without hard links can still publish via an exclusive rename.
        target = Path(target)
        with TemporaryDirectory(dir=target.parent) as scratch:
            pending = Path(scratch) / "download"
            shutil.copyfile(source, pending)
            pending.rename(target)


def merge(staged, destination):
    """Publish verified files, preserving each existing file or folder."""
    if redirected(destination):
        raise OSError(f"Destination is a symbolic link: {destination}")
    destination.mkdir(parents=True, exist_ok=True)
    for source in staged.iterdir():
        target = destination / source.name
        if redirected(target):
            raise OSError(f"Destination is a symbolic link: {target}")
        if source.is_dir():
            if target.exists() and not target.is_dir():
                raise OSError(f"Expected a folder: {target}")
            merge(source, target)
        else:
            try:
                link_or_copy(source, target)
            except FileExistsError:
                if not target.is_file():
                    raise OSError(f"Expected a file: {target}") from None


def top_folder(stage, marker):
    if (stage / marker).exists():
        return stage
    wrappers = [path for path in stage.iterdir() if path.is_dir() and (path / marker).exists()]
    if len(wrappers) != 1:
        raise ValueError(f"Archive layout is missing {marker}.")
    return wrappers[0]


def install_public(pkg, cache):
    if pkg.pdf:
        current = pkg.destination / pkg.marker
        if current.is_file():
            with current.open("rb") as file:
                if file.read(5) == b"%PDF-":
                    return
            raise ValueError(f"An existing file is not a PDF: {current}")
    elif (pkg.destination / pkg.marker).exists():
        return
    archive = https_file(pkg.source, cache)
    pkg.destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=cache) as scratch:
        stage = Path(scratch) / "content"
        stage.mkdir()
        try:
            if pkg.pdf:
                with archive.open("rb") as file:
                    if file.read(5) != b"%PDF-":
                        raise ValueError("The URL did not return a PDF.")
                shutil.copyfile(archive, stage / pkg.marker)
            else:
                unpack(archive, stage, public_links=True)
                stage = top_folder(stage, pkg.marker)
        except (ValueError, OSError, zipfile.BadZipFile, tarfile.TarError):
            archive.unlink(missing_ok=True)
            raise
        merge(stage, pkg.destination)


def import_archive(key, source, checksum, root, cache):
    if not Path(source).drive and urlsplit(source).scheme:
        if not checksum:
            raise ValueError("Supply --sha256 for a remote archive.")
        archive = https_file(source, cache, checksum)
    else:
        archive = Path(source).expanduser()
        if checksum and sha256(archive) != checksum:
            raise ValueError("SHA-256 mismatch in the local archive.")
    with TemporaryDirectory(dir=cache) as scratch:
        stage = Path(scratch) / "content"
        stage.mkdir()
        unpack(archive, stage)
        marker = dict(ml="1. machine-learning", dl="1. Neural Networks and Deep Learning",
                      mit="lectures", fast="lectures")[key]
        staged = top_folder(stage, marker)
        if not guide.visible_files(staged, guide.VIDEO_SUFFIX):
            raise ValueError("Archive has no lesson videos in the expected format.")
        merge(staged, root / PROGRAMS[key])


def present(path):
    return path.is_file() and path.stat().st_size > 0


def publish_file(staged, target, root):
    for parent in target.relative_to(root).parents:
        if redirected(root / parent):
            raise OSError(f"Destination is a symbolic link: {root / parent}")
    if redirected(target):
        raise OSError(f"Destination is a symbolic link: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        link_or_copy(staged, target)
    except FileExistsError:
        if not present(target):
            raise OSError(f"Expected a nonempty file: {target}") from None


def video_jobs(root, manifest, programs):
    if "ml" in programs:
        ml = root / PROGRAMS["ml"]
        for index, sources in manifest["ml_videos"].items():
            path = ml / guide.legacy.COURSE["paths"][int(index)]
            if not present(path):
                yield path, sources
    for key in ("mit", "fast"):
        if key not in programs:
            continue
        program = root / PROGRAMS[key] / "lectures"
        if key == "mit":
            videos = [(program, f"{n:02d}", title, video_id)
                      for n, (title, video_id) in enumerate(guide.MIT_LECTURES, 1)]
        else:
            videos = [(program / f"Part {part}", prefix,
                       "Data ethics" if prefix == "08a" else guide.FAST_TITLES[int(prefix) - 1],
                       video_id)
                      for part, entries in enumerate(manifest["fast_videos"], 1)
                      for prefix, video_id in entries.items()]
        for folder, prefix, title, video_id in videos:
            if not any(present(path) for path in folder.glob(f"{prefix} *")
                       if path.suffix.lower() in guide.VIDEO_SUFFIX):
                yield folder / f"{prefix} - {title}.mp4", [f"https://www.youtube.com/watch?v={video_id}"]


def direct_video(url):
    source = urlsplit(url)
    return source.hostname == "video.deeplearning.ai" and source.path.endswith(".mp4")


def install_video(path, sources, root, cache, tools):
    failures = []
    stream_sources = []
    for url in sources:
        if not direct_video(url):
            stream_sources.append(url)
            continue
        try:
            video = https_file(url, cache)
            with video.open("rb") as file:
                header = file.read(8)
            if header[4:] != b"ftyp":
                video.unlink()
                raise ValueError("The official video URL did not return an MP4.")
            publish_file(video, path, root)
            video.unlink()
            return
        except (ValueError, OSError) as error:
            failures.append(str(error))
    if not stream_sources:
        raise OSError(failures[-1] if failures else "No video source was configured.")
    downloader = tools.get("yt-dlp") or shutil.which("yt-dlp")
    ffmpeg = tools.get("ffmpeg") or shutil.which("ffmpeg")
    if not downloader or not ffmpeg:
        raise OSError("Install yt-dlp and FFmpeg to download the streaming sources.")
    job_id = hashlib.sha256(str(path.relative_to(root)).encode()).hexdigest()
    stage = cache / "videos" / job_id
    stage.mkdir(parents=True, exist_ok=True)
    command = [downloader, "--ignore-config", "--no-playlist", "--no-overwrites",
               "--ffmpeg-location", str(Path(ffmpeg).parent),
               "--no-progress", "--socket-timeout", "20", "--retries", "2",
               "--fragment-retries", "2", "--concurrent-fragments", "4",
               "--abort-on-unavailable-fragments", "--merge-output-format", "mp4"]
    if deno := tools.get("deno") or shutil.which("deno"):
        command += ["--js-runtimes", f"deno:{deno}"]
    elif shutil.which("node"):
        command += ["--js-runtimes", "node", "--remote-components", "ejs:github"]
    for url in stream_sources:
        # Keep partial files separate when switching mirrors.
        name = hashlib.sha256(url.encode()).hexdigest()[:16]
        mp4 = "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]"
        hls = "bv[ext=mp4][protocol*=m3u8]+ba[protocol*=m3u8][language^=en]"
        http = "bv*[ext=mp4]+ba[ext=m4a][language^=en]"
        formats = [(720, f"{hls}/{http}/{mp4}"), (360, f"{http}/{hls}/{mp4}")]
        for attempt, (resolution, format_spec) in enumerate(formats):
            stem = stage / f"{name}-{attempt}"
            result = subprocess.run(
                [*command, "-S", f"vcodec:h264,res:{resolution}", "-f", format_spec,
                 "-o", f"{display_path(stem)}.%(ext)s", "--", url],
                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, encoding="utf-8", errors="replace",
            )
            video = stem.with_suffix(".mp4")
            if not result.returncode and present(video):
                publish_file(video, path, root)
                shutil.rmtree(stage)
                return
            failures.extend(line for line in result.stderr.splitlines() if line.startswith("ERROR:"))
    detail = failures[-1] if failures else "yt-dlp produced no MP4"
    raise OSError(detail)


def dl_torrent_files(aria, metadata, info_hash, course_folders):
    result = subprocess.run([*aria, "--show-files", display_path(metadata)], capture_output=True,
                            encoding="utf-8", check=True,
                            env={**os.environ, "LC_ALL": "C"})
    if f"Info Hash: {info_hash}" not in result.stdout.splitlines():
        raise ValueError("The torrent metadata has a different info hash.")
    rows = re.findall(r"^\s*(\d+)\|\./([^\n]+)\n\s*\|[^\n]+?\(([0-9,]+)\)\s*$",
                      result.stdout, re.MULTILINE)
    files = {}
    for index, name, size in rows:
        path = archive_path(name)
        if (len(path.parts) < 3 or path.parts[0] != "Coursera - Deep Learning Specialization"
                or path.parts[1] not in course_folders or path in files):
            raise ValueError(f"Unexpected torrent path: {path}")
        files[path] = int(index), int(size.replace(",", ""))
    if len(files) != 1042 or {path.parts[1] for path in files} != set(course_folders):
        raise ValueError("The torrent metadata is missing Deep Learning Specialization files.")
    return files


def install_dl_lectures(root, cache, manifest, tools):
    folders = dict(zip(manifest["dl_torrent"]["slugs"],
                       (f"{n}. {title}" for n, (title, _) in enumerate(guide.DL_COURSES, 1)), strict=True))
    destination = root / PROGRAMS["dl"]
    if all(sum(1 for path in guide.visible_files(destination / name / "lectures", guide.VIDEO_SUFFIX)
               if not path.name.endswith("-extended-description-mixed.mp4") and present(path)) >= target
           for name, target in zip(folders.values(), guide.OFFLINE_TARGETS["dl"][0], strict=True)):
        return
    command = tools.get("aria2c") or shutil.which("aria2c")
    if not command:
        raise OSError("Install aria2 to download the Deep Learning Specialization lectures.")
    cache = cache / "dl-torrent"
    cache.mkdir(exist_ok=True)
    info_hash = manifest["dl_torrent"]["hash"]
    metadata = cache / (info_hash + ".torrent")
    aria = [command, "--no-conf", f"--dir={display_path(cache)}", f"--dht-file-path={display_path(cache / 'dht.dat')}",
            "--seed-time=0", "--bt-stop-timeout=90", "--summary-interval=30",
            "--console-log-level=warn", "--file-allocation=none", "--auto-file-renaming=false"]
    if not metadata.is_file():
        tracker = "&tr=".join(quote(url, safe="") for url in manifest["dl_torrent"]["trackers"])
        magnet = f"magnet:?xt=urn:btih:{info_hash}&tr={tracker}"
        if subprocess.run([*aria, "--bt-metadata-only=true", "--bt-save-metadata=true", magnet]).returncode:
            raise OSError("Could not fetch torrent metadata. Rerun when peers are available.")
    files = dl_torrent_files(aria, metadata, info_hash, folders)
    downloaded = {path: cache / (f"files/{index}" if WINDOWS else path)
                  for path, (index, _) in files.items()}
    required = sum(max(0, size - (downloaded[path].stat().st_size if downloaded[path].is_file() else 0))
                   for path, (_, size) in files.items())
    if shutil.disk_usage(cache).free < required:
        raise OSError(f"Free at least {required / 1024**3:.1f} GiB for the remaining torrent files.")
    if WINDOWS:
        # aria2's Windows build uses MAX_PATH. Download by file index, then publish the original names.
        aria.extend(f"--index-out={index}=files/{index}" for index, _ in files.values())
    if subprocess.run([*aria, "--continue=true", "--check-integrity=true", display_path(metadata)]).returncode:
        raise OSError("The torrent is incomplete. Rerun to resume when peers are available.")
    for path, (_, size) in files.items():
        if not downloaded[path].is_file() or downloaded[path].stat().st_size != size:
            raise ValueError(f"Missing or incomplete torrent file: {path}")
    for path in files:
        target = destination / folders[path.parts[1]] / "lectures" / Path(*path.parts[2:])
        publish_file(downloaded[path], target, root)
    shutil.rmtree(cache / ("files" if WINDOWS else "Coursera - Deep Learning Specialization"))


def install_data_file(path, url, size, root, cache):
    if present(path):
        return
    asset = https_file(url, cache)
    if asset.stat().st_size != size:
        asset.unlink()
        raise ValueError(f"Source returned an unexpected file size for {path.name}.")
    publish_file(asset, path, root)
    asset.unlink()


def install_ml_supplemental(root, cache, manifest):
    program = root / PROGRAMS["ml"]
    assets = [(program / "exercise" / relative, url, size)
              for relative, url, size in manifest["ml_optional_files"]]
    assets.extend((program / relative, url, size) for relative, url, size in manifest["ml_slide_files"])
    jobs = ((path.name, install_data_file, (path, url, size, root, cache))
            for path, url, size in assets if not present(path))
    if run_downloads(jobs, report_success=False):
        raise OSError("Some Machine Learning optional labs or slides are missing.")


def install_dl_data(root, cache, manifest):
    exercise = root / PROGRAMS["dl"] / "exercise"
    errors = False
    for directory, url, marker, count in manifest["dl_data_archives"]:
        destination = exercise / directory
        if present(destination / marker) and sum(p.is_file() for p in destination.rglob("*")) >= count:
            continue
        try:
            archive = https_file(url, cache)
            with TemporaryDirectory(dir=cache) as scratch:
                stage = Path(scratch)
                try:
                    unpack(archive, stage)
                    content = top_folder(stage, marker)
                    if sum(p.is_file() for p in content.rglob("*")) < count:
                        raise ValueError("Dataset archive is incomplete.")
                except (ValueError, OSError, zipfile.BadZipFile, tarfile.TarError):
                    archive.unlink(missing_ok=True)
                    raise
                destination.parent.mkdir(parents=True, exist_ok=True)
                merge(content, destination)
            archive.unlink()
        except DOWNLOAD_ERRORS as error:
            print(f"Deep Learning dataset {directory}: {error}", flush=True)
            errors = True

    paths = [(exercise / archive_path(relative), file_id, size)
             for relative, file_id, size in manifest["dl_data_files"]]
    jobs = ((path.name, install_data_file, (
                path, f"https://drive.usercontent.google.com/download?id={file_id}&export=download&confirm=t",
                size, root, cache,
            )) for path, file_id, size in paths if not present(path))
    errors |= run_downloads(jobs, workers=6, report_success=False)
    if errors:
        raise OSError("Some Deep Learning lab data is missing. Rerun to retry.")


def copy_dl_slides(root):
    program = root / PROGRAMS["dl"]
    for number, (name, _) in enumerate(guide.DL_COURSES, 1):
        for slide in sorted((program / "exercise").glob(f"Course {number} - */Week */notes/C{number}_W*.pdf")):
            destination = program / f"{number}. {name}" / "slides" / slide.name
            if not present(destination):
                publish_file(slide, destination, root)


def run_downloads(jobs, *, workers=5, report_success=True):
    failed = False
    with ThreadPoolExecutor(max_workers=workers) as pool:
        pending = {pool.submit(action, *args): name for name, action, args in jobs}
        for job in as_completed(pending):
            name = pending[job]
            try:
                job.result()
            except DOWNLOAD_ERRORS as error:
                print(f"{name}: {error}", flush=True)
                failed = True
            else:
                if report_success:
                    print(f"{name}: ready", flush=True)
    return failed


def verify(root, programs=PROGRAMS):
    coverage = [entry for entry in guide.Library(root, defer_exercises=True).offline_coverage()
                if entry["key"] in programs]
    for program in coverage:
        state = "ready" if program["ready"] else "partial"
        print(f"{program['key']:4} {state:7} {program['videos']}/{program['videoTarget']} offline lectures, "
              f"{program['notebooks']}/{program['notebookTarget']} notebooks")
    return all(program["ready"] for program in coverage)


def assignments(values, parser):
    result = {}
    for value in values:
        key, sep, item = value.partition("=")
        if not sep or not item or key not in PROGRAMS or key in result:
            parser.error(f"Expected one KEY=VALUE for each of: {', '.join(PROGRAMS)}")
        result[key] = item
    return result


def archives_in(directory, explicit=()):
    found = {}
    for key in PROGRAMS:
        if key in explicit:
            continue
        matches = [path for suffix in ARCHIVE_SUFFIXES if (path := directory / (key + suffix)).is_file()]
        if len(matches) > 1:
            raise ValueError(f"Multiple archives match {key!r} in {directory}. Use --archive {key}=FILE to choose one.")
        if matches:
            found[key] = str(matches[0])
    if not found and not explicit:
        raise ValueError(f"No course archives named ml, dl, mit, or fast found in {directory}.")
    return found


def course_parser(description=__doc__):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--root", type=Path, default=guide.DEFAULT_ROOT, help="Course library directory")
    parser.add_argument("--archive", action="append", default=[], metavar="KEY=FILE_OR_HTTPS")
    parser.add_argument("--sha256", action="append", default=[], metavar="KEY=SHA256")
    parser.add_argument("--skip-public", action="store_true", help="Only import the supplied archives")
    parser.add_argument("--skip-videos", action="store_true", help="Download exercises, datasets, and slides only")
    parser.add_argument("--only", nargs="+", choices=PROGRAMS, metavar="PROGRAM",
                        help="Select ml, dl, mit, or fast (default: all four)")
    parser.add_argument("--verify", action="store_true", help="Report local coverage without downloading")
    parser.add_argument("--archives-dir", type=Path, help="Import archives named ml, dl, mit, or fast from this folder")
    return parser


def create_course_folders(root, programs):
    ml_courses = sorted({name.split("/", 1)[0] for name in guide.legacy.COURSE["paths"]})
    dl_courses = (f"{number}. {name}" for number, (name, _) in enumerate(guide.DL_COURSES, 1))
    layout = {
        "ml": ["slides", *ml_courses],
        "dl": ["exercise", *(f"{course}/{folder}" for course in dl_courses for folder in ("lectures", "slides"))],
        "mit": ["lectures", "slides", "exercise"],
        "fast": ["lectures/Part 1", "lectures/Part 2", "exercise"],
    }
    for key in programs:
        for relative in layout[key]:
            directory = root
            for component in (PROGRAMS[key], *relative.split("/")):
                directory /= component
                if redirected(directory):
                    raise OSError(f"Destination is a symbolic link or junction: {directory}")
                directory.mkdir(exist_ok=True)


def download(args, parser, *, for_notebooks=False):
    sources = assignments(args.archive, parser)
    if args.archives_dir:
        try:
            sources = {**archives_in(args.archives_dir.expanduser(), sources), **sources}
        except ValueError as error:
            parser.error(str(error))
    hashes = assignments(args.sha256, parser)
    if hashes.keys() - sources.keys() or any(not re.fullmatch("[a-fA-F0-9]{64}", value) for value in hashes.values()):
        parser.error("Each SHA-256 must contain 64 hexadecimal digits and match an archive key.")
    root = library_path(args.root)
    programs = args.only or PROGRAMS
    if args.verify:
        return 0 if verify(root, programs) else 2
    cache = root / ".course-downloads"
    if redirected(cache):
        raise OSError(f"Download cache is a symbolic link or junction: {cache}")
    cache.mkdir(parents=True, exist_ok=True)
    failed = False
    with (cache / "download.lock").open("a+b") as lock:
        try:
            lock_file(lock)
        except BlockingIOError:
            parser.error("A download is already running for this library.")
        for key, source in sources.items():
            try:
                import_archive(key, source, hashes.get(key, "").lower(), root, cache)
                print(f"{key}: archive imported", flush=True)
            except (OSError, ValueError, zipfile.BadZipFile, tarfile.TarError) as error:
                print(f"{key}: {error}", flush=True)
                failed = True
        create_course_folders(root, dict.fromkeys([*programs, *sources]))
        video_programs = () if args.skip_public or args.skip_videos else programs
        tools = prepare_windows_tools(cache, video_programs, for_notebooks=for_notebooks) if WINDOWS else {}
        if not args.skip_public:
            manifest = course_sources()
            selected = [root / PROGRAMS[key] for key in programs]
            failed |= run_downloads((pkg.name, install_public, (pkg, cache))
                                    for pkg in public_packages(root)
                                    if any(pkg.destination.is_relative_to(path) for path in selected))
            extras = []
            if "ml" in programs:
                extras.append(("Machine Learning optional labs and slides", install_ml_supplemental, (root, cache, manifest)))
            if "dl" in programs:
                extras.extend([("Deep Learning lab data", install_dl_data, (root, cache, manifest)),
                               ("Deep Learning slides", copy_dl_slides, (root,))])
            if not args.skip_videos:
                videos = list(video_jobs(root, manifest, programs))
                if not WINDOWS:
                    tools = prepare_linux_tools(
                        cache, streaming=any(not direct_video(url) for _, urls in videos for url in urls),
                        torrent="dl" in programs,
                    )
                if "dl" in programs:
                    extras.append(("Deep Learning lectures", install_dl_lectures, (root, cache, manifest, tools)))
                extras.extend((path.name, install_video, (path, urls, root, cache, tools))
                              for path, urls in videos)
            failed |= run_downloads(extras)
    ready = verify(root, programs)
    if failed:
        return 1
    return 0 if ready or args.skip_public or args.skip_videos else 2


def main():
    parser = course_parser()
    try:
        return download(parser.parse_args(), parser)
    except DOWNLOAD_ERRORS as error:
        parser.exit(1, f"Download failed. Rerun to continue.\n{error}\n")


if __name__ == "__main__":
    raise SystemExit(main())

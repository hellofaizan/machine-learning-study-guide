#!/usr/bin/env python3
"""Download public materials and import authorized offline course archives."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import dataclass
import fcntl
import hashlib
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
import zipfile

import ml_learning_path as guide


PROGRAMS = dict(ml=guide.ML_DIR, dl=guide.DL_DIR, mit=guide.MIT_DIR, fast=guide.FAST_DIR)
EXPECTED = {
    "ml": ((42, 63, 46), 68),
    "dl": ((47, 37, 24, 52, 37), 29),
    "mit": ((9,), 24),
    "fast": ((9, 17), 113),
}
ARCHIVE_SUFFIXES = (".zip", ".tar.gz", ".tar.xz", ".tar.bz2", ".tgz", ".tar")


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
    mit, fast = (root / PROGRAMS[key] for key in ("mit", "fast"))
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


def https_file(url, cache, digest=None):
    if urlsplit(url).scheme != "https":
        raise ValueError("Remote archives must use HTTPS.")
    if not shutil.which("curl"):
        raise OSError("curl is required for HTTPS downloads.")
    complete = cache / hashlib.sha256(url.encode()).hexdigest()
    if complete.is_file() and (not digest or sha256(complete) == digest):
        return complete
    partial = complete.with_suffix(".part")
    command = [
        "curl", "--fail", "--location", "--silent", "--show-error", "--proto", "=https",
        "--proto-redir", "=https", "--connect-timeout", "20", "--speed-limit", "1024",
        "--speed-time", "45", "--retry", "3", "--retry-all-errors", "--output", str(partial),
    ]
    result = subprocess.run([*command, "--continue-at", "-", "--", url], stderr=subprocess.DEVNULL)
    if result.returncode in {22, 33, 36} and partial.exists() and partial.stat().st_size:
        # Some servers reject Range or return 416 for a fully transferred partial file.
        partial.unlink()
        result = subprocess.run([*command, "--", url], stderr=subprocess.DEVNULL)
    if result.returncode:
        raise OSError(f"Transfer failed (curl {result.returncode}). Retry to resume any partial data.")
    if digest and sha256(partial) != digest:
        partial.unlink()
        raise ValueError("SHA-256 mismatch. Check that the URL and digest refer to the same archive.")
    partial.replace(complete)
    return complete


def archive_path(name):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name:
        raise ValueError("Archive contains an unsafe path.")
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
                shutil.copytree(original, out, copy_function=os.link)
            else:
                os.link(original, out)


def merge(staged, destination):
    """Publish verified files, preserving each existing file or folder."""
    if destination.is_symlink():
        raise OSError(f"Destination is a symbolic link: {destination}")
    destination.mkdir(parents=True, exist_ok=True)
    for source in staged.iterdir():
        target = destination / source.name
        if target.is_symlink():
            raise OSError(f"Destination is a symbolic link: {target}")
        if source.is_dir():
            if target.exists() and not target.is_dir():
                raise OSError(f"Expected a folder: {target}")
            merge(source, target)
        else:
            try:
                os.link(source, target)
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
    url = urlsplit(source)
    if url.scheme:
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


def verify(root):
    catalog = guide.Library(root, defer_exercises=True)
    passed = True
    for key, folder in PROGRAMS.items():
        base = root / folder
        sections = [section for section in catalog.sections
                    if section["id"] == key or section["id"].startswith(key + "-")]
        video_counts = tuple(sum(any(link["action"] == "play" for link in item["links"])
                                 for week in section["units"] for item in week["items"])
                             for section in sections)
        notebooks = len(guide.visible_files(base / "exercise", {".ipynb"}))
        expected_videos, expected_notebooks = EXPECTED[key]
        ready = (len(video_counts) == len(expected_videos)
                 and all(count >= expected for count, expected in zip(video_counts, expected_videos))
                 and notebooks >= expected_notebooks)
        print(f"{key:4} {'ready' if ready else 'partial':7} {sum(video_counts)}/{sum(expected_videos)} offline lectures, "
              f"{notebooks}/{expected_notebooks} notebooks")
        passed &= ready
    return passed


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=guide.DEFAULT_ROOT, help="Course library directory")
    parser.add_argument("--archive", action="append", default=[], metavar="KEY=FILE_OR_HTTPS")
    parser.add_argument("--sha256", action="append", default=[], metavar="KEY=SHA256")
    parser.add_argument("--skip-public", action="store_true", help="Only import the supplied archives")
    parser.add_argument("--verify", action="store_true", help="Report local coverage without downloading")
    parser.add_argument("--archives-dir", type=Path, help="Import archives named ml, dl, mit, or fast from this folder")
    parser.add_argument("--install-launcher", action="store_true", help="Add the downloaded library to the Linux app menu")
    args = parser.parse_args()
    sources = assignments(args.archive, parser)
    if args.archives_dir:
        try:
            sources = {**archives_in(args.archives_dir.expanduser(), sources), **sources}
        except ValueError as error:
            parser.error(str(error))
    hashes = assignments(args.sha256, parser)
    if hashes.keys() - sources.keys() or any(not re.fullmatch("[a-fA-F0-9]{64}", value) for value in hashes.values()):
        parser.error("Each SHA-256 must contain 64 hexadecimal digits and match an archive key.")
    root = args.root.expanduser().resolve()
    if args.verify:
        return 0 if verify(root) else 2
    cache = root / ".course-downloads"
    cache.mkdir(parents=True, exist_ok=True)
    failed = False
    with (cache / "download.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error("A download is already running for this library.")
        for key, source in sources.items():
            try:
                import_archive(key, source, hashes.get(key, "").lower(), root, cache)
                print(f"{key}: archive imported", flush=True)
            except (OSError, ValueError, zipfile.BadZipFile, tarfile.TarError) as error:
                print(f"{key}: {error}", flush=True)
                failed = True
        if not args.skip_public:
            with ThreadPoolExecutor(max_workers=5) as pool:
                jobs = [(pkg, pool.submit(install_public, pkg, cache)) for pkg in public_packages(root)]
                for pkg, job in jobs:
                    try:
                        job.result()
                        print(f"{pkg.name}: ready", flush=True)
                    except (OSError, ValueError, zipfile.BadZipFile, tarfile.TarError) as error:
                        print(f"{pkg.name}: {error}", flush=True)
                        failed = True
    verify(root)
    if args.install_launcher and not failed:
        subprocess.run([sys.executable, "-B", str(guide.HERE / "ml_learning_path.py"),
                        "--root", str(root), "--install-launcher"], check=True)
        print("Open Machine Learning Study Guide from your app menu.")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())

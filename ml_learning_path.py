#!/usr/bin/env python3
"""Open the local Machine Learning Study Guide."""
import argparse
from contextlib import contextmanager, suppress
import fcntl
import hashlib
from http.client import HTTPConnection, HTTPException
import json
import mimetypes
import os
from pathlib import Path
import re
import secrets
import shlex
import shutil
import sqlite3
import subprocess
import sys
from threading import Lock, Thread
from time import sleep
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlsplit
from urllib.request import urlopen
import webbrowser

from guide_activity import dashboard, record_activity
import guide_support as legacy

HERE = Path(__file__).resolve().parent
APP_ID = "ml-learning-path"
ML_DIR = "Machine Learning Specialization"
DL_DIR = "Deep Learning Specialization"
MIT_DIR = "MIT 6.S191 - Introduction to Deep Learning"
FAST_DIR = "fast.ai - Practical Deep Learning for Coders"
DEFAULT_ROOT = HERE
PROGRAM_DIRECTORIES = dict(ml=ML_DIR, dl=DL_DIR, mit=MIT_DIR, fast=FAST_DIR)
OFFLINE_TARGETS = {
    "ml": ((42, 63, 46), 68),
    "dl": ((47, 37, 24, 52, 37), 29),
    "mit": ((9,), 24),
    "fast": ((9, 17), 113),
}

ML_URL = "https://www.deeplearning.ai/specializations/machine-learning"
DL_URL = "https://www.coursera.org/specializations/deep-learning"
MIT_URL = "https://introtodeeplearning.com/2026/"
FAST_URL = "https://course.fast.ai/"
DL_COURSES = (
    ("Neural Networks and Deep Learning", "Build forward and backward propagation with NumPy."),
    ("Improving Deep Neural Networks", "Practice regularization, initialization, optimization, and tuning."),
    ("Structuring Machine Learning Projects", "Use error analysis and metrics to decide what to improve."),
    ("Convolutional Neural Networks", "Apply CNNs to image classification, detection, and segmentation."),
    ("Sequence Models", "Work with RNNs, attention, and Transformers."),
)
FAST_TITLES = (
    "Getting started", "Deployment", "Neural net foundations", "Natural language processing",
    "From-scratch model", "Random forests", "Collaborative filtering", "Convolutions",
    "Stable Diffusion", "Diving Deeper", "Matrix multiplication", "Mean shift clustering",
    "Backpropagation and MLPs", "Backpropagation", "Autoencoders", "The Learner framework",
    "Initialization and normalization", "Accelerated SGD and ResNets", "DDPM and dropout",
    "Mixed precision", "DDIM", "Karras et al. (2022)", "Super-resolution",
    "Attention and Transformers", "Latent diffusion",
)
FAST_PART1_NOTEBOOKS = {1: (0, 1), 2: (2, 3), 3: (4,), 5: (5, 6), 6: (7,), 8: (8, 9, 10)}
LAB_TITLES = ("Python and music generation", "Facial detection and debiasing", "Fine-tune an LLM")
MIT_LECTURES = (
    ("Introduction to Deep Learning", "II4giR4vOOo"), ("Deep Sequence Modeling", "d02VkQ9MP44"),
    ("Deep Computer Vision", "pqIcoskUuWs"), ("Deep Generative Modeling", "R8V8CbuxryI"),
    ("Deep Reinforcement Learning", "1ij3dweHu-0"), ("New Frontiers", "ev7cLSd-ySE"),
    ("The Three Laws of AI", "XKOpA7iaJvg"), ("AI for Science", "rZACoZD8AG8"),
    ("Secrets to Massively Parallel Training", "UZZD9d9YqnQ"),
)
ML_OPTIONAL_LABS = {
    "Derivatives lab": ("Backpropagation", "C2_W2_Derivatives.ipynb"),
    "Backpropagation lab": ("Backpropagation", "C2_W2_Backprop.ipynb"),
    "PCA and data visualization lab": ("PCA and data visualization", "C3_W2_Lab01_PCA_Visualization_Examples.ipynb"),
    "State-action value function lab": ("State-action value function", "State-action value function example.ipynb"),
}
ML_LAB_ARCHIVE = "https://github.com/mohadeseh-ghafoori/Coursera-Machine-Learning-Specialization"
ASSETS = {
    "assets/guide.css", "assets/guide.js", "assets/activity.js", "assets/guide-icon.svg", "assets/plyr/plyr.css", "assets/plyr/plyr.min.js",
    "assets/plyr/plyr.svg", "assets/plyr/blank.mp4",
    "assets/markdown/renderer.js", "assets/markdown-viewer.js",
}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
       "connect-src 'self'; media-src 'self'; img-src 'self' data: https:; base-uri 'none'; frame-ancestors 'none'")
VIDEO_SUFFIX = {".mp4", ".m4v"}
READING_SUFFIX = {".html", ".pdf", ".txt", ".pptx", ".doc"}
MARKDOWN_SUFFIX = {".md", ".markdown"}
CHUNK = 256 * 1024


def title_for(name):
    name = re.sub(r"^\d+[a-z]?[._ -]+", "", name, flags=re.I)
    name = re.sub(r"\s+\[[\w-]{11}\]$", "", name)
    name = re.sub(r"(?:_instructions|\.en)$", "", name)
    name = name.replace("_", " ").replace("-", " ")
    acronyms = {s.lower(): s for s in ("AI", "ML", "CNN", "RNN", "LSTM", "GRU", "NLP", "YOLO", "GAN", "GPU", "LLM", "MNIST", "PyTorch")}
    title = " ".join(acronyms.get(word.lower(), word) for word in name.split())
    return title[:1].upper() + title[1:]


def natural(path):
    return tuple(int(part) if part.isdigit() else part for part in re.split(r"(\d+)", str(path).casefold()))


def visible_files(root, suffixes):
    return sorted((p for p in root.rglob("*") if p.suffix.lower() in suffixes and p.is_file()
                   and not any(part.startswith(".") for part in p.relative_to(root).parts)), key=natural)


def study_item(title, kind, links=(), *, optional=False, group="", note="", item_id=None):
    return dict(title=title, kind=kind, links=[link for link in links if link], optional=optional,
                group=group, note=note, id=item_id)


def unit(title, items):
    return dict(title=title, items=items)


@contextmanager
def resume_store():
    with legacy.progress_store() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS guide_resume (
            guide_root TEXT NOT NULL,
            key TEXT NOT NULL,
            value TEXT NOT NULL,
            PRIMARY KEY (guide_root, key)
        )""")
        yield db


class Library:
    def __init__(self, root, *, defer_exercises=False):
        self.root = root.resolve()
        self.files = []
        self.file_ids = {}
        self.keys = {}
        self.weeks = set()
        self.step_weeks = {}
        self.video_keys = set()
        self.visit_keys = set()
        self.course_ids = set()
        self.legacy_visit_keys = {}
        self.legacy_visit_weeks = {}
        self.sections = []
        self.exercise_roots = []
        self.exercise_folders = {}
        self.exercise_files = []
        self._exercise_lock = Lock()
        self._exercises_ready = False
        self.build()
        if not defer_exercises:
            self.ensure_exercises()

    def ensure_exercises(self):
        with self._exercise_lock:
            if not self._exercises_ready:
                self.index_exercises()
                self._exercises_ready = True

    def index_exercises(self):
        roots, folders, indexed_files = [], {}, []
        for name in (ML_DIR, DL_DIR, MIT_DIR, FAST_DIR):
            root = self.root / name
            base = root / "exercise"
            if not base.is_dir():
                continue
            if not base.resolve().is_relative_to(root.resolve()):
                continue
            base_id = self.link(root, base, "Exercises", "browse")["file"]
            first_file = len(indexed_files)
            for directory, subdirectories, files in os.walk(base):
                folder = Path(directory)
                folder_id = self.link(root, folder, "Exercises", "browse")["file"]
                subdirectories[:] = sorted((n for n in subdirectories
                                            if not n.startswith(".") and n != "__pycache__"
                                            and not (folder / n).is_symlink()), key=natural)
                entries = []
                for entries_are_folders, names in ((True, subdirectories), (False, sorted(files, key=natural))):
                    for filename in names:
                        if filename.startswith(".") or filename.endswith(".pyc") or (folder / filename).is_symlink():
                            continue
                        path = folder / filename
                        link = self.link(root, path, filename, "browse" if entries_are_folders else "open")
                        if not link or (not entries_are_folders and not path.is_file()):
                            continue
                        entry = dict(file=link["file"], name=filename, folder=entries_are_folders,
                                     relative=str(path.relative_to(base)), program=name)
                        entries.append(entry)
                        if not entries_are_folders:
                            entry["visitKey"] = link["visitKey"]
                            if link.get("markdown"):
                                entry["markdown"] = True
                crumbs = [{"name": name, "file": base_id}]
                for parent in reversed(folder.relative_to(base).parents):
                    if not parent.parts:
                        continue
                    parent_path = base / parent
                    crumbs.append({"name": parent_path.name, "file": self.file_ids[root, parent_path.resolve()]})
                ancestors = list(dict.fromkeys([folder_id, *(crumb["file"] for crumb in crumbs)]))
                for entry in entries:
                    if "visitKey" in entry:
                        indexed_files.append({**entry, "parent": folder_id, "ancestors": ancestors})
                folders[folder_id] = {
                    "title": name if folder == base else folder.name,
                    "entries": entries,
                    "crumbs": crumbs,
                }
            roots.append(dict(name=name, file=base_id, count=len(indexed_files) - first_file))
        self.exercise_roots, self.exercise_folders, self.exercise_files = roots, folders, indexed_files

    def link(self, root, path, label, action="view"):
        if path is None:
            return None
        try:
            location = path.resolve(strict=True)
            relative = location.relative_to(root.resolve())
        except (OSError, ValueError):
            return None
        index_key = (root, location)
        if index_key not in self.file_ids:
            self.file_ids[index_key] = len(self.files)
            self.files.append(index_key)
        link = dict(label=label, action=action, file=self.file_ids[index_key])
        if location.is_file():
            if location.suffix.lower() in MARKDOWN_SUFFIX:
                link["markdown"] = True
                if action == "view":
                    link["action"] = "open"
            file_key = hashlib.sha256(f"{root.name}/{relative}".encode()).hexdigest()[:24]
            self.visit_keys.add(file_key)
            link["visitKey"] = file_key
            if action == "play":
                self.video_keys.add(file_key)
                link["resumeKey"] = file_key
        return link

    def path(self, index):
        if not 0 <= index < len(self.files):
            raise FileNotFoundError
        root, path = self.files[index]
        current = path.resolve(strict=True)
        current.relative_to(root.resolve())
        return current

    def markdown_path(self, index, relative=None):
        source = self.path(index)
        if not source.is_file() or source.suffix.lower() not in MARKDOWN_SUFFIX:
            raise FileNotFoundError
        root = self.files[index][0].resolve()
        requested = source if relative is None else root / relative
        parts = requested.relative_to(root).parts
        if any(part.startswith(".") for part in parts):
            raise FileNotFoundError
        path = requested.resolve(strict=True)
        if not path.is_file() or any(part.startswith(".") for part in path.relative_to(root).parts):
            raise FileNotFoundError
        return path, root

    def add(self, key, name, tier, description, units, root, links=(), source=None):
        self.course_ids.add(key)
        for index, u in enumerate(units, 1):
            week = f"{key}/w{index}"
            self.weeks.add(week)
            for item in u["items"]:
                for link in item["links"]:
                    if link["action"] == "play":
                        link["course"] = key
                if item["id"]:
                    progress_key = str(root), item["id"]
                    self.keys[f"{key}-{item['id']}"] = progress_key
                    item["id"] = f"{key}-{item['id']}"
                    self.step_weeks[item["id"]] = week
        self.sections.append(dict(id=key, title=name, tier=tier, description=description,
                                  units=units, links=[link for link in links if link], source=source))

    def tracked(self, root, path, title, kind, links, **options):
        key = hashlib.sha256(f"{kind}:{path.relative_to(root)}".encode()).hexdigest()[:24]
        return study_item(title, kind, links, item_id=key, **options)

    def video(self, root, path, title, *, optional=False, group="", links=()):
        stem = path.stem
        described = next(iter(sorted(path.parent.glob(stem + "_*-extended-description-mixed.mp4"))), None)
        actions = (
            self.link(root, path, "Play", "play"),
            self.link(root, path, "Open in VLC", "vlc"),
            self.link(root, path.with_name(stem + ".en.txt"), "Transcript"),
            self.link(root, described, "Audio-described video", "play"),
            *links,
        )
        item = self.tracked(root, path, title, "Video", actions, optional=optional, group=group)
        caption = self.link(root, path.with_name(stem + ".en.srt"), "Captions", "captions")
        if caption:
            for action in item["links"]:
                if action["action"] == "play":
                    action["captions"] = caption["file"]
        return item

    def notebook(self, root, path, *, optional=False, group="", title=None):
        solution = "solutions" in path.relative_to(root).parts
        return self.tracked(root, path, title or title_for(path.stem), "Notebook", (
            self.link(root, path, "Open notebook", "open"),
            self.link(root, path.parent, "Lab folder", "browse"),
        ), optional=optional or solution, group=group, note="Worked solution" if solution else "")

    def build(self):
        ml = self.root / ML_DIR
        dl = self.root / DL_DIR
        mit = self.root / MIT_DIR
        fast = self.root / FAST_DIR
        if (ml / "1. machine-learning").is_dir():
            self.build_ml(ml)
        if ml.is_dir() or dl.is_dir():
            self.add("project", "Build one small ML project", "core",
                     "Practice evaluating a real model before moving on to deep learning.",
                     [unit("Project checklist", [self.tracked(
                         self.root, self.root / "project", "Train and evaluate a baseline", "Project", (),
                         note="Pick a small dataset, split it before preprocessing, fit a simple baseline, "
                              "measure performance on held-out data, and write down what you would improve.",
                     )])], self.root)
        if dl.is_dir():
            self.build_dl(dl)
        if fast.is_dir():
            self.build_fast(fast)
        if mit.is_dir():
            self.build_mit(mit)

    def build_ml(self, root):
        kinds = {"video": "Video", "quiz": "Quiz", "lab": "Notebook", "task": "Notebook",
                "reading": "Reference", "online": "Online lab"}
        descriptions = ("Learn regression, classification, and gradient descent.",
                        "Study neural networks, evaluation, decision trees, and ensembles.",
                        "Cover clustering, anomaly detection, recommender systems, and reinforcement learning.")
        for course, description in zip(legacy.COURSE["courses"], descriptions):
            number = course["number"]
            weeks = []
            for week in course["weeks"]:
                items = []
                exercise_dir = legacy.indexed_path(root, legacy.COURSE["paths"][week["exercise_dir"]])
                for group in week["groups"]:
                    for row in group["rows"]:
                        def local(key):
                            index = row.get(key)
                            return legacy.indexed_path(root, legacy.COURSE["paths"][index]) if index is not None else None

                        path = local("path")
                        links = []
                        kind = "Assignment" if row["kind"] == "task" else kinds[row["kind"]]
                        if row["kind"] == "video":
                            play = self.link(root, path, "Play", "play")
                            caption = self.link(root, local("captions"), "Captions", "captions")
                            if play and caption:
                                play["captions"] = caption["file"]
                            links += [play, self.link(root, path, "Open in VLC", "vlc"),
                                      self.link(root, local("text"), "Transcript")]
                        elif row["kind"] in {"lab", "task"}:
                            links += [self.link(root, path, "Open notebook", "open")]
                        elif row["kind"] == "online":
                            lab_parts = ML_OPTIONAL_LABS.get(row["title"])
                            notebook = exercise_dir.joinpath("labs", *lab_parts) if lab_parts else None
                            copied = self.link(root, notebook, "Open notebook", "open")
                            if copied:
                                kind = "Notebook"
                                links.extend([copied, self.link(root, notebook.parent, "Lab folder", "browse"),
                                              dict(label="Notebook archive ↗", action="external", url=ML_LAB_ARCHIVE)])
                            else:
                                links.append(dict(label="Open on Coursera", action="external", url=course["url"]))
                        else:
                            links.append(self.link(root, path, "Open"))
                        primary = next((link for link in links if link and "visitKey" in link), None)
                        if primary and row.get("path") is not None:
                            previous_id = legacy.FILE_VISIT_IDS[row["path"]]
                            self.legacy_visit_keys[previous_id] = primary["visitKey"]
                            self.legacy_visit_weeks[previous_id] = f"ml-{number}/w{week['number']}"
                        links += [self.link(root, local("folder"), "Lab folder", "browse")]
                        items.append(study_item(row["title"], kind, links,
                                                optional=row["optional"], group=group["name"],
                                                note="Worked example" if row.get("solution") else "",
                                                item_id=row["progressId"]))
                lecture_dir = legacy.indexed_path(root, legacy.COURSE["paths"][week["lecture_dir"]])
                weeks.append({**unit(f"Week {week['number']} · {week['name']}", items), "links": [
                    link for link in (self.link(root, lecture_dir, "Lecture folder", "open"),
                                      self.link(root, exercise_dir, "Exercise folder", "browse")) if link]})
            links = [self.link(root, root / "exercise", "Exercise library", "browse")]
            if number == 1:
                links.extend([
                    self.link(root, root / "ML_Specialization_Course_Map.pdf", "ML course map PDF"),
                    self.link(root, root / "Code", "Your ML code", "open"),
                ])
            self.add(f"ml-{number}", course["name"], "core", description, weeks, root, links, course["url"])

    def build_dl(self, root):
        for number, (name, description) in enumerate(DL_COURSES, 1):
            lecture_root = root / f"{number}. {name}"
            exercise = next(iter(sorted((root / "exercise").glob(f"Course {number} - *"))), None)
            if not lecture_root.is_dir():
                continue
            weeks = []
            for folder in sorted((lecture_root / "lectures").glob("[0-9][0-9]_*"), key=natural):
                if not folder.is_dir():
                    continue
                week_no = int(folder.name[:2])
                resources = title_for(folder.name).lower() == "resources"
                items = []
                links = [self.link(root, folder, "Lecture folder", "open")]
                for path in visible_files(folder, VIDEO_SUFFIX | READING_SUFFIX):
                    if path.name.endswith(("-extended-description-mixed.mp4", ".en.txt", "_merged.doc")):
                        continue
                    relative = path.relative_to(folder)
                    group = title_for(relative.parts[0]) if len(relative.parts) > 1 else ""
                    optional = resources or bool(re.search(
                        r"optional|heroes-of-deep-learning|conversations|references|acknowledg|end-of-access",
                        str(relative), re.I,
                    ))
                    if path.suffix.lower() in VIDEO_SUFFIX:
                        items.append(self.video(root, path, title_for(path.stem), optional=optional, group=group))
                    else:
                        items.append(study_item(title_for(path.stem), "Reference", [
                            self.link(root, path, "Open"),
                        ], optional=True, group=group))
                if not resources and exercise:
                    local = next(iter(sorted(exercise.glob(f"Week {week_no} -*"))), None)
                    if local:
                        items.extend(self.dl_exercises(root, local))
                        links.append(self.link(root, local, "Exercise folder", "browse"))
                    slides = lecture_root / "slides" / f"C{number}_W{week_no}.pdf"
                    if slides.is_file():
                        items.append(study_item("Annotated slides", "Slides", [self.link(root, slides, "View PDF")],
                                                optional=True, group="Review"))
                weeks.append({**unit("Resources" if resources else f"Week {week_no} · {title_for(folder.name)}", items),
                              "links": [link for link in links if link]})
            self.add(f"dl-{number}", name, "core", description, weeks, root,
                     [self.link(root, exercise, "Exercises and datasets", "browse")], DL_URL)

    def dl_exercises(self, root, folder):
        items = []
        for path in visible_files(folder, {".ipynb"}):
            relative = path.relative_to(folder)
            if path.name.startswith("._") or not any(part in {"labs", "bonus", "quizzes"} for part in relative.parts):
                continue
            bonus = "bonus" in relative.parts
            quiz = "quizzes" in relative.parts
            items.append(self.notebook(root, path, optional=bonus, group="Bonus notebooks" if bonus else
                                       ("Quizzes and case studies" if quiz else "Programming assignments")))
        quizzes = folder / "quizzes"
        pages = visible_files(quizzes, {".png", ".jpg", ".pdf", ".md"})
        if pages:
            items.append(self.tracked(root, quizzes, "Quiz or case study", "Quiz", (
                self.link(root, pages[0], "First page"),
                self.link(root, quizzes, "All quiz files", "browse"),
            ), group="Quizzes and case studies"))
        return items

    def build_mit(self, root):
        exercise = root / "exercise"
        units = []
        videos = {path.name.split(" ", 1)[0]: path for path in visible_files(root / "lectures", VIDEO_SUFFIX)}
        for number, (name, video_id) in enumerate(MIT_LECTURES, 1):
            path = videos.get(f"{number:02d}")
            pdf = root / "slides" / f"6S191_MIT_DeepLearning_L{number}.pdf"
            slides = self.link(root, pdf, "Slides")
            if path:
                name = re.sub(r"^MIT 6\.S191[：:]\s*", "", title_for(path.stem))
                item = self.video(root, path, name, optional=number >= 7, links=(slides,))
            else:
                item = study_item(name, "Video", (
                    dict(label="Watch online ↗", action="external", url=f"https://www.youtube.com/watch?v={video_id}"),
                    slides,
                ), optional=number >= 7)
            units.append(unit(f"Lecture {number} · {name}", [item]))
            if number in {2, 4, 6}:
                lab = number // 2
                units.append(unit(f"Lab {lab} · {LAB_TITLES[lab - 1]}", [
                    self.notebook(root, p) for p in visible_files(exercise / f"lab{lab}", {".ipynb"})
                ]))
        extras = [self.notebook(root, p, optional=True) for p in visible_files(exercise / "xtra_labs", {".ipynb"})]
        if extras:
            units.append(unit("Additional labs", extras))
        self.add("mit", "MIT 6.S191 · Introduction to Deep Learning", "optional",
                 "Use this short survey before Andrew Ng’s deep learning courses or review selected topics alongside them.",
                 units, root, [self.link(root, exercise, "Lab library", "browse")], MIT_URL)

    def build_fast(self, root):
        exercise = root / "exercise"
        for part in (1, 2):
            units = []
            videos = {path.name.split(" ", 1)[0]: path
                      for path in visible_files(root / "lectures" / f"Part {part}", VIDEO_SUFFIX)}
            prefixes = [f"{number:02d}" for number in (range(1, 9) if part == 1 else range(9, 26))]
            if part == 1:
                prefixes.append("08a")
            for prefix in prefixes:
                path = videos.get(prefix)
                bonus = prefix == "08a"
                number = int(prefix.rstrip("a"))
                name = "Data ethics" if bonus else FAST_TITLES[number - 1]
                slide = exercise / "slides" / f"lesson{number}.pdf"
                links = () if bonus else (self.link(root, slide, "Slides"),)
                if path:
                    items = [self.video(root, path, name, optional=bonus, links=links)]
                else:
                    lesson = "ethics.html" if bonus else f"lesson{number}.html"
                    items = [study_item(name, "Video", (
                        dict(label="Watch online ↗", action="external", url=FAST_URL + "Lessons/" + lesson),
                        *links,
                    ), optional=bonus)]
                if part == 1 and not bonus:
                    for n in FAST_PART1_NOTEBOOKS.get(number, ()):
                        items.extend(self.notebook(root, p, group="Practice notebooks")
                                     for p in sorted(exercise.glob(f"{n:02d}-*.ipynb"), key=natural))
                    if number == 4:
                        nlp = exercise / "slides" / "nlp-intro.ipynb"
                        if nlp.is_file():
                            items.append(self.notebook(root, nlp, group="Practice notebooks"))
                units.append(unit(f"Bonus · {name}" if bonus else f"Lesson {number} · {name}", items))
            if part == 1:
                readings = [self.notebook(root, p, optional=True)
                            for p in sorted((exercise / "Book").glob("*.ipynb"), key=natural)]
                units.append(unit("Book and reference notebooks", readings))
                title = "fast.ai · Practical Deep Learning for Coders"
                description = "Build and deploy models with PyTorch after the foundations, or practice alongside Andrew Ng’s applied courses."
            else:
                notebooks = [self.notebook(root, p, group="Diffusion notebooks", optional=p.name.startswith("_"))
                             for p in visible_files(exercise / "Part 2" / "nbs", {".ipynb"})]
                units.append(unit("Diffusion exercise notebooks", notebooks))
                title = "fast.ai · Deep Learning Foundations to Stable Diffusion"
                description = "Take this after the fundamentals if you want to train and understand diffusion models."
            local = exercise if part == 1 else exercise / "Part 2"
            self.add(f"fast-{part}", title, "practice" if part == 1 else "optional",
                     description, units, root, [self.link(root, local, "Notebook library", "browse")],
                     FAST_URL if part == 1 else FAST_URL + "Lessons/part2.html")

    def completed(self):
        if not self.keys:
            return []
        with legacy.progress_store() as db:
            roots = tuple(sorted({root for root, _ in self.keys.values()}))
            placeholders = ",".join("?" for _ in roots)
            stored = set(db.execute(f"SELECT course_root, item_id FROM completed WHERE course_root IN ({placeholders})", roots))
        return [key for key, record in self.keys.items() if record in stored]

    def offline_coverage(self):
        coverage = []
        for key, directory in PROGRAM_DIRECTORIES.items():
            sections = [section for section in self.sections if section["id"].split("-", 1)[0] == key]
            counts = [sum(any(link["action"] == "play" for link in item["links"])
                          for week in section["units"] for item in week["items"]) for section in sections]
            targets, notebook_target = OFFLINE_TARGETS[key]
            notebooks = len(visible_files(self.root / directory / "exercise", {".ipynb"}))
            ready = (len(counts) == len(targets) and all(count >= target for count, target in zip(counts, targets))
                     and notebooks >= notebook_target)
            coverage.append(dict(key=key, ready=ready, videos=sum(counts), videoTarget=sum(targets),
                                 notebooks=notebooks, notebookTarget=notebook_target))
        return coverage

    def resume_state(self):
        with resume_store() as db:
            entries = dict(db.execute("SELECT key, value FROM guide_resume WHERE guide_root = ?", (str(self.root),)))
            legacy_visits = db.execute("SELECT item_id FROM recent_visits WHERE course_root = ? ORDER BY rowid DESC",
                                      (str(self.root / ML_DIR),)).fetchall()
        last_week, item, scroll = self.study_position(entries.get("week", ""))
        if last_week not in self.weeks:
            last_week = next((self.legacy_visit_weeks[key] for (key,) in legacy_visits
                              if key in self.legacy_visit_weeks), None)
        visited = {key.removeprefix("visited/") for key in entries if key.startswith("visited/")}
        visited.update(self.legacy_visit_keys[key] for (key,) in legacy_visits if key in self.legacy_visit_keys)
        return {
            "week": last_week if last_week in self.weeks else None,
            "item": item,
            "scroll": scroll,
            "theme": entries.get("theme", "system"),
            "videos": {key: int(value) for key, value in entries.items()
                       if key in self.video_keys and value.isdecimal()},
            "visited": sorted(visited & self.visit_keys),
            "saved": [key for key in self.keys if "saved/" + key in entries],
        }

    def study_position(self, value):
        match = re.fullmatch(r"([a-z0-9-]+/w\d{1,3})(?:/([a-z0-9-]{1,100})/(\d{1,6}|-))?", value)
        if not match or match[1] not in self.weeks:
            return None, None, None
        week, item, scroll = match.groups()
        if item not in (None, "-") and self.step_weeks.get(item) != week:
            return None, None, None
        return week, None if item == "-" else item, int(scroll) if scroll not in (None, "-") else None

    def remember(self, key, value):
        if key == "week":
            if not self.study_position(value)[0]:
                raise KeyError(value)
        elif key == "theme":
            if value not in {"light", "dark", "system"}:
                raise KeyError(value)
        elif key.startswith("visited/"):
            if key.removeprefix("visited/") not in self.visit_keys:
                raise KeyError(key)
        elif key not in self.video_keys or not value.isdecimal() or int(value) > 86400:
            raise KeyError(key)
        with resume_store() as db:
            db.execute("""INSERT INTO guide_resume VALUES (?, ?, ?)
                ON CONFLICT (guide_root, key) DO UPDATE SET value = excluded.value""",
                       (str(self.root), key, value))

    def save_item(self, item, saved):
        if item not in self.keys:
            raise KeyError(item)
        identity = str(self.root), "saved/" + item
        with resume_store() as db:
            if saved:
                db.execute("INSERT OR IGNORE INTO guide_resume VALUES (?, ?, '1')", identity)
            else:
                db.execute("DELETE FROM guide_resume WHERE guide_root = ? AND key = ?", identity)

    def set_completed(self, key, completed):
        root, item = self.keys[key]
        with legacy.progress_store() as db:
            if completed:
                db.execute("INSERT OR IGNORE INTO completed VALUES (?, ?)", (root, item))
            else:
                db.execute("DELETE FROM completed WHERE course_root = ? AND item_id = ?", (root, item))


def byte_range(header, length):
    if not header:
        return 0, length - 1
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", header)
    if not match or not any(match.groups()) or not length:
        raise ValueError("Unsupported byte range")
    first, last = match.groups()
    if first:
        start, end = int(first), min(int(last), length - 1) if last else length - 1
    else:
        start, end = max(0, length - int(last)), length - 1
    if start > end:
        raise ValueError("Unsatisfiable byte range")
    return start, end


def launch_file(path):
    suffix = path.suffix.lower()
    if path.is_file() and suffix in MARKDOWN_SUFFIX and shutil.which("gio"):
        for app_id, desktop, name, _ in legacy.desktop_entries():
            if app_id in {"md.obsidian.Obsidian.desktop", "obsidian.desktop"}:
                return legacy.launch(path, ("gio", "launch", str(desktop)), name)
    if path.is_file() and suffix in legacy.TEXT_TYPES - MARKDOWN_SUFFIX - {".html"}:
        editor = shutil.which("code") or shutil.which("codium")
        if editor:
            return legacy.launch(path, (editor,), "your editor")
    for command in legacy.available_commands(legacy.DEFAULT_APPS):
        return legacy.launch(path, command, "your desktop")
    raise OSError("No desktop file opener is available.")


def launch_vlc(path):
    if not path.is_file() or path.suffix.lower() not in VIDEO_SUFFIX:
        raise ValueError("The selected file is not a course video.")
    for command in legacy.available_commands(legacy.VLC_APPS):
        return legacy.launch(path, command, "VLC")
    raise OSError("VLC is unavailable.")


def state_home():
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")


def runtime_files(root):
    directory = Path(os.environ.get("XDG_RUNTIME_DIR") or state_home()) / APP_ID
    root_id = hashlib.sha256(str(root.resolve()).encode()).hexdigest()[:16]
    return directory / f"{root_id}.lock", directory / f"{root_id}.url"


def desktop_file():
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "applications" / f"{APP_ID}.desktop"


def storage_locations(root):
    lock_file, _ = runtime_files(root)
    return {
        "progress": str(state_home() / "ml-course-map" / "progress.sqlite3"),
        "courses": str(root),
        "launcher": str(desktop_file()),
        "runtime": str(lock_file.parent),
    }


def handler_for(library, page, token, host):
    base = f"/{token}/"

    class Handler(BaseHTTPRequestHandler):
        def route(self):
            if self.headers.get("Host") == host and self.path.startswith(base):
                return self.path[len(base):]
            return None

        def secure_headers(self, csp):
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", csp)

        def send_bytes(self, status, mime, data):
            self.send_response(status)
            self.secure_headers(CSP)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def send_json(self, status, data):
            self.send_bytes(status, "application/json; charset=utf-8", json.dumps(data).encode())

        def send_file(self, path, captions=False):
            suffix = path.suffix.lower()
            if captions:
                if suffix != ".srt":
                    return self.send_error(404)
                srt = path.read_text(encoding="utf-8-sig", errors="replace")
                vtt = re.sub(r"(\d\d:\d\d:\d\d),(\d{3})", r"\1.\2", srt)
                return self.send_bytes(200, "text/vtt; charset=utf-8", ("WEBVTT\n\n" + vtt).encode())
            length = path.stat().st_size
            mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            header = self.headers.get("Range")
            try:
                start, end = byte_range(header, length)
            except ValueError:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{length}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            with path.open("rb") as stream:
                self.send_response(206 if header else 200)
                asset_policy = "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'"
                if suffix in {".html", ".htm", ".svg", ".xml", ".xhtml"}:
                    asset_policy = "sandbox; " + asset_policy
                self.secure_headers(asset_policy)
                self.send_header("Content-Type", mime + ("; charset=utf-8" if mime.startswith("text/") else ""))
                self.send_header("Content-Disposition", "inline; filename*=UTF-8''" + quote(path.name, safe=""))
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", str(end - start + 1))
                if header:
                    self.send_header("Content-Range", f"bytes {start}-{end}/{length}")
                self.end_headers()
                if self.command == "GET":
                    stream.seek(start)
                    remaining = end - start + 1
                    while remaining:
                        chunk = stream.read(min(remaining, CHUNK))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        remaining -= len(chunk)

        def do_GET(self):
            route = self.route()
            if route == "":
                return self.send_bytes(200, "text/html; charset=utf-8", page)
            if route in ASSETS:
                path = HERE / route
                try:
                    data = path.read_bytes()
                except OSError:
                    return self.send_error(404)
                return self.send_bytes(200, mimetypes.guess_type(path.name)[0] or "application/octet-stream", data)
            if route == "library":
                try:
                    completed = library.completed()
                    resume = library.resume_state()
                except (OSError, sqlite3.Error):
                    completed, resume = None, {"week": None, "item": None, "scroll": None, "theme": "system",
                                               "videos": {}, "visited": [], "saved": []}
                return self.send_json(200, {"sections": library.sections, "completed": completed,
                                            "exercises": library.exercise_roots, "resume": resume,
                                            "storage": storage_locations(library.root)})
            if route == "coverage":
                return self.send_json(200, library.offline_coverage())
            if route == "activity":
                try:
                    return self.send_json(200, dashboard(library))
                except (OSError, sqlite3.Error):
                    return self.send_json(500, {"message": "Could not read local study activity."})
            if route in {"exercises", "exercises/index"} and self.command != "HEAD":
                library.ensure_exercises()
            if route == "exercises":
                return self.send_json(200, library.exercise_roots)
            if route == "exercises/index":
                return self.send_json(200, library.exercise_files)
            match = re.fullmatch(r"exercises/(\d{1,6})", route or "")
            if match:
                try:
                    library.ensure_exercises()
                    folder = library.exercise_folders[int(match[1])]
                    if not library.path(int(match[1])).is_dir():
                        return self.send_error(404)
                    return self.send_json(200, folder)
                except (KeyError, OSError, ValueError):
                    return self.send_error(404)
            match = re.fullmatch(r"(apps|path)/(\d{1,6})", route or "")
            if match:
                try:
                    path = library.path(int(match[2]))
                    if match[1] == "path":
                        return self.send_json(200, {"path": str(path), "shell": shlex.quote(str(path))})
                    apps = [{"key": key, "name": name, "detail": detail}
                            for key, name, _, detail in legacy.app_choices(path)]
                    return self.send_json(200, {"name": path.name, "apps": apps})
                except (OSError, ValueError):
                    return self.send_error(404)
            if route and route.startswith(("markdown/", "markdown-file/")):
                return self.serve_markdown(route)
            match = re.fullmatch(r"(file|captions)/(\d{1,6})", route or "")
            if not match:
                return self.send_error(404)
            try:
                path = library.path(int(match[2]))
                if not path.is_file():
                    return self.send_error(404)
                self.send_file(path, match[1] == "captions")
            except (BrokenPipeError, ConnectionResetError):
                pass
            except (OSError, ValueError):
                self.send_error(404)

        def serve_markdown(self, route):
            request = urlsplit(route)
            match = re.fullmatch(r"(markdown|markdown-file)/(\d{1,6})", request.path)
            if not match:
                return self.send_error(404)
            relative = parse_qs(request.query, keep_blank_values=True).get("path", [None])[0]
            try:
                path, root = library.markdown_path(int(match[2]), relative)
                if match[1] == "markdown-file":
                    return self.send_file(path)
                if path.suffix.lower() not in MARKDOWN_SUFFIX:
                    return self.send_error(404)
                with path.open("rb") as stream:
                    source = stream.read(2 * 1024 * 1024 + 1)
                if len(source) > 2 * 1024 * 1024:
                    return self.send_json(413, {"message": "This Markdown file exceeds the 2 MB preview limit."})
                return self.send_json(200, {"name": path.name, "relative": path.relative_to(root).as_posix(),
                                            "source": source.decode("utf-8-sig", errors="replace")})
            except (BrokenPipeError, ConnectionResetError):
                pass
            except (OSError, ValueError):
                return self.send_error(404)

        do_HEAD = do_GET

        def do_POST(self):
            if self.headers.get("Origin") != f"http://{host}":
                return self.send_error(403)
            route = self.route() or ""
            if route == "activity":
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    if not 0 < length <= 1024:
                        raise ValueError("Invalid study activity length")
                    record_activity(library, json.loads(self.rfile.read(length)))
                except ValueError:
                    return self.send_error(400)
                except (OSError, sqlite3.Error):
                    return self.send_json(500, {"message": "Could not save local study activity."})
                return self.send_json(200, {})
            if route == "shutdown":
                try:
                    self.send_json(200, {"stopped": True})
                    self.wfile.flush()
                finally:
                    self.server.shutdown()
                return
            week = re.fullmatch(r"position/([a-z0-9-]+/w\d{1,3}(?:/[a-z0-9-]{1,100}/(?:\d{1,6}|-))?)", route)
            theme = re.fullmatch(r"theme/(light|dark|system)", route)
            playback = re.fullmatch(r"playback/([a-f0-9]{24})/(\d{1,5})", route)
            visited = re.fullmatch(r"(visited/[a-f0-9]{24})", route)
            if week or theme or playback or visited:
                if week:
                    key, value = "week", week[1]
                elif theme:
                    key, value = "theme", theme[1]
                elif playback:
                    key, value = playback[1], playback[2]
                else:
                    key, value = visited[1], "1"
                try:
                    library.remember(key, value)
                except KeyError:
                    return self.send_error(404)
                except (OSError, sqlite3.Error):
                    return self.send_json(500, {"message": "Could not save your position."})
                return self.send_json(200, {})
            match = re.fullmatch(r"saved/([a-z0-9-]{1,100})/(add|remove)", route)
            if match:
                try:
                    library.save_item(match[1], match[2] == "add")
                except KeyError:
                    return self.send_error(404)
                except (OSError, sqlite3.Error):
                    return self.send_json(500, {"message": "Could not update saved lessons."})
                return self.send_json(200, {})
            match = re.fullmatch(r"progress/([\w-]+)/(complete|incomplete)", route)
            if match:
                try:
                    library.set_completed(match[1], match[2] == "complete")
                except KeyError:
                    return self.send_error(404)
                except (OSError, sqlite3.Error):
                    return self.send_json(500, {"message": "Could not save progress."})
                return self.send_json(200, {})
            location = re.fullmatch(r"storage/(progress|courses|launcher|runtime)/open", route)
            if location:
                path = Path(storage_locations(library.root)[location[1]])
                if location[1] in {"progress", "launcher"}:
                    path = path.parent
                try:
                    if not path.is_dir():
                        raise FileNotFoundError(path)
                    return self.send_json(200, {"message": launch_file(path)})
                except (OSError, ValueError):
                    return self.send_json(422, {"message": "Could not open this folder."})
            match = re.fullmatch(r"open/(\d{1,6})(?:/(folder|vlc)|/with/([a-z0-9-]{1,40}))?", route)
            if not match:
                return self.send_error(404)
            try:
                path = library.path(int(match[1]))
                if match[2] == "vlc":
                    return self.send_json(200, {"message": launch_vlc(path)})
                if match[2] == "folder" and not path.is_dir():
                    path = path.parent
                if match[3]:
                    for key, name, command, _ in legacy.app_choices(path):
                        if key == match[3]:
                            return self.send_json(200, {"message": legacy.launch(path, command, name)})
                    return self.send_json(422, {"message": "This app is unavailable. Reopen the app chooser."})
                return self.send_json(200, {"message": launch_file(path)})
            except (OSError, ValueError):
                return self.send_json(422, {"message": "Could not open this file. Check that it exists and has a desktop app."})

        def log_message(self, *_args):
            pass

    return Handler


def desktop_quote(path):
    escaped = str(path).replace("\\", "\\\\\\\\").replace("%", "%%")
    for character in ('"', '`', '$'):
        escaped = escaped.replace(character, "\\\\" + character)
    return f'"{escaped}"'


def desktop_entry(root=DEFAULT_ROOT):
    command = f"{desktop_quote(Path(sys.executable))} -B {desktop_quote(Path(__file__).resolve())}"
    if root != DEFAULT_ROOT:
        command += f" --root {desktop_quote(root)}"
    return ("[Desktop Entry]\nType=Application\nName=Machine Learning Study Guide\n"
            "Comment=Open your ML and deep learning courses and exercises\n"
            f"Exec={command}\n"
            f"Icon={HERE / 'assets/guide-icon.svg'}\nTerminal=false\nCategories=Education;\n"
            "Keywords=Python;Coursera;Deep Learning;fast.ai;Study;\n"
            "Actions=StopServer;\n\n[Desktop Action StopServer]\nName=Stop server\n"
            f"Exec={command} --stop\n")


def serve(library, page, no_browser, state_file):
    token = secrets.token_urlsafe(24)
    with ThreadingHTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler) as server:
        host = f"127.0.0.1:{server.server_port}"
        url = f"http://{host}/{token}/"
        server.RequestHandlerClass = handler_for(library, page, token, host)
        print(url, flush=True)
        state_file.write_text(url, encoding="utf-8")
        if not no_browser:
            Thread(target=webbrowser.open, args=(url,), kwargs={"new": 2, "autoraise": True}, daemon=True).start()
        with suppress(KeyboardInterrupt):
            server.serve_forever()


def local_address(url_file):
    url = url_file.read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"http://127\.0\.0\.1:\d{1,5}/[A-Za-z0-9_-]+/", url):
        raise OSError("Invalid local guide address.")
    return url


def launch(root, page, no_browser=False):
    lock_file, url_file = runtime_files(root)
    lock_file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with lock_file.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            for _ in range(10):
                try:
                    url = local_address(url_file)
                    with urlopen(url, timeout=1):
                        if no_browser:
                            print(url, flush=True)
                        else:
                            webbrowser.open(url, new=2, autoraise=True)
                    return
                except OSError:
                    sleep(0.15)
            print("The guide is starting. Open it again in a moment.", file=sys.stderr)
        else:
            url_file.unlink(missing_ok=True)
            try:
                library = Library(root, defer_exercises=True)
                if not library.sections:
                    raise ValueError(f"No course folders found at {root}. Use --root to point to your course library.")
                serve(library, page, no_browser, url_file)
            finally:
                url_file.unlink(missing_ok=True)


def stop(root):
    lock_file, url_file = runtime_files(root)
    if not lock_file.is_file():
        print("The guide server is already stopped.")
        return
    with lock_file.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            try:
                address = urlsplit(local_address(url_file))
                connection = HTTPConnection("127.0.0.1", address.port, timeout=3)
                try:
                    connection.request("POST", address.path + "shutdown",
                                       headers={"Origin": "http://" + address.netloc})
                    response = connection.getresponse()
                    response.read()
                    if response.status != 200:
                        raise OSError(f"Stop request returned HTTP {response.status}.")
                finally:
                    connection.close()
            except (OSError, HTTPException, ValueError) as error:
                raise OSError(f"Could not stop the guide server. {error}") from error
            for _ in range(20):
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    sleep(0.1)
            else:
                raise OSError("The guide accepted the stop request and is still shutting down.")
            print("Guide server stopped.")
        else:
            url_file.unlink(missing_ok=True)
            print("The guide server is already stopped.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="Folder containing the course downloads")
    parser.add_argument("--no-browser", action="store_true", help="Print the local address and serve without opening a browser")
    commands = parser.add_mutually_exclusive_group()
    commands.add_argument("--install-launcher", action="store_true", help="Add the app to the desktop menu")
    commands.add_argument("--stop", action="store_true", help="Shut down the running local guide server")
    args = parser.parse_args()
    root = args.root.expanduser().resolve()
    if args.install_launcher:
        target = desktop_file()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(desktop_entry(root), encoding="utf-8")
        if shutil.which("update-desktop-database"):
            subprocess.run(["update-desktop-database", str(target.parent)], check=False)
        print(target)
        return
    if args.stop:
        try:
            stop(root)
        except OSError as error:
            parser.exit(1, str(error) + "\n")
        return
    page = HERE.joinpath("ml_learning_path.html").read_bytes()
    try:
        launch(root, page, args.no_browser)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()

from collections import Counter
from contextlib import contextmanager
from datetime import date, timedelta
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep
import unittest
from unittest.mock import patch
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

import ml_learning_path as guide


CATALOG_ROOT = Path(os.environ.get("ML_STUDY_TEST_LIBRARY", guide.DEFAULT_ROOT))
HAS_DOWNLOADS = all((CATALOG_ROOT / name).is_dir() for name in
                    (guide.ML_DIR, guide.DL_DIR, guide.MIT_DIR, guide.FAST_DIR))


def items(section):
    return [item for unit in section["units"] for item in unit["items"]]


@contextmanager
def local_server(library):
    with ThreadingHTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler) as server:
        host = f"127.0.0.1:{server.server_port}"
        origin = "http://" + host
        server.RequestHandlerClass = guide.handler_for(library, b"<h1>Test page</h1>", "test", host)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield host, origin
        finally:
            server.shutdown()
            thread.join(timeout=2)


@unittest.skipUnless(HAS_DOWNLOADS, "The local course downloads are needed for the inventory tests")
class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = guide.Library(CATALOG_ROOT)
        cls.sections = {section["id"]: section for section in cls.library.sections}

    def test_study_order_and_optional_tracks(self):
        self.assertEqual(list(self.sections), [
            "ml-1", "ml-2", "ml-3", "project", "dl-1", "dl-2", "dl-3", "dl-4", "dl-5", "fast-1", "fast-2", "mit",
        ])
        self.assertEqual(self.sections["ml-2"]["title"], "Advanced Learning Algorithms")
        self.assertEqual(self.sections["fast-1"]["tier"], "practice")
        self.assertEqual({key for key, value in self.sections.items() if value["tier"] == "optional"}, {"fast-2", "mit"})

    def test_all_downloaded_videos_including_accessibility_variants(self):
        self.assertEqual([sum(i["kind"] == "Video" for i in items(self.sections[key])) for key in self.sections],
                         [42, 63, 46, 0, 47, 37, 24, 52, 37, 9, 17, 9])
        dl_items = [i for key, s in self.sections.items() if key.startswith("dl-") for i in items(s)]
        self.assertEqual(sum(l["label"] == "Audio-described video" for i in dl_items for l in i["links"]), 178)
        self.assertEqual(sum(l["label"] == "Play" and "captions" in l for i in dl_items for l in i["links"]), 194)
        self.assertTrue(any("Transformer network intuition" == i["title"] for i in items(self.sections["dl-5"])))

    def test_labs_and_quizzes_are_distinct(self):
        dl_items = [i for key, s in self.sections.items() if key.startswith("dl-") for i in items(s)]
        self.assertEqual(Counter(i["kind"] for i in dl_items)["Notebook"], 29)
        self.assertEqual(Counter(i["kind"] for i in dl_items)["Quiz"], 17)
        self.assertTrue(any(i["kind"] == "Quiz" for i in items(self.sections["dl-3"])))
        self.assertFalse(any(i["kind"] == "Notebook" for i in items(self.sections["dl-3"])))
        self.assertTrue(all(any(l["label"] == "Lab folder" for l in i["links"]) for i in dl_items if i["kind"] == "Notebook"))

    def test_position_and_video_resume_survive_library_reload(self):
        week = "ml-2/w2"
        item = next(i for i in items(self.sections["ml-2"]) if i["kind"] == "Video")
        video_key = next(link["resumeKey"] for link in item["links"] if link["action"] == "play")
        with TemporaryDirectory() as state, patch.dict(os.environ, XDG_STATE_HOME=state):
            self.assertEqual(self.library.resume_state(),
                             {"week": None, "item": None, "scroll": None, "theme": "system", "sidebarWidth": None, "videos": {},
                              "visited": []})
            previous_id = next(iter(self.library.legacy_visit_keys))
            with guide.legacy.progress_store() as db:
                db.execute("INSERT INTO recent_visits VALUES (?, ?)", (str(CATALOG_ROOT / guide.ML_DIR), previous_id))
            imported = self.library.resume_state()
            self.assertEqual(imported["week"], self.library.legacy_visit_weeks[previous_id])
            self.assertIn(self.library.legacy_visit_keys[previous_id], imported["visited"])
            with guide.legacy.progress_store() as db:
                db.execute("DELETE FROM recent_visits")
            self.library.remember("week", week)
            self.assertEqual(self.library.resume_state()["week"], week)
            step = next(i["id"] for i in self.sections["ml-2"]["units"][1]["items"] if i["id"])
            self.library.remember("week", f"{week}/{step}/419")
            self.library.remember(video_key, "37")
            self.library.remember("visited/" + video_key, "1")
            restarted = guide.Library(CATALOG_ROOT)
            self.assertEqual(restarted.resume_state(),
                             {"week": week, "item": step, "scroll": 419, "theme": "system", "sidebarWidth": None, "videos": {video_key: 37},
                              "visited": [video_key]})
            restarted.remember(video_key, "0")
            self.assertEqual(restarted.resume_state()["videos"][video_key], 0)
            with self.assertRaises(KeyError):
                restarted.remember("week", "ml-2/w900")
            with self.assertRaises(KeyError):
                restarted.remember("week", f"ml-2/w1/{step}/419")

    def test_legacy_progress_ids_and_shared_database(self):
        original = guide.legacy.COURSE["courses"][0]["weeks"][0]["groups"][0]["rows"][0]
        item_id = "ml-1-" + original["progressId"]
        root = str((CATALOG_ROOT / guide.ML_DIR).resolve())
        with TemporaryDirectory() as state, patch.dict(os.environ, XDG_STATE_HOME=state):
            with guide.legacy.progress_store() as db:
                db.execute("INSERT INTO completed VALUES (?, ?)", (root, original["progressId"]))
            self.assertIn(item_id, self.library.completed())
            self.library.set_completed(item_id, False)
            self.library.set_completed(item_id, True)
            with guide.legacy.progress_store() as db:
                self.assertIsNotNone(db.execute("SELECT * FROM completed WHERE course_root = ? AND item_id = ?",
                                                (root, original["progressId"])).fetchone())

    def test_links_resolve_and_progress_ids_are_unique(self):
        for index in range(len(self.library.files)):
            self.assertTrue(self.library.path(index).exists(), index)
        ids = [i["id"] for s in self.sections.values() for i in items(s) if i["id"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(ids), set(self.library.keys))

    def test_every_local_exercise_file_and_notebook_is_indexed(self):
        indexed = {self.library.path(entry["file"]) for entry in self.library.exercise_files}
        for archive in self.library.exercise_roots:
            folder = self.library.path(archive["file"])
            expected = {
                path.resolve() for path in folder.rglob("*")
                if path.is_file() and not path.is_symlink() and not path.name.endswith(".pyc")
                and all(not part.startswith(".") and part != "__pycache__" for part in path.relative_to(folder).parts)
            }
            with self.subTest(course=archive["name"]):
                self.assertEqual(expected, {path for path in indexed if path.is_relative_to(folder)})
                self.assertEqual(len(expected), archive["count"])
        self.assertGreaterEqual(sum(path.suffix.lower() == ".ipynb" for path in indexed), 234)

    def test_nested_folders_link_to_quiz_images_and_archived_notebooks(self):
        by_name = {entry["relative"]: entry for entry in self.library.exercise_files}
        notebook = next(entry for name, entry in by_name.items() if "pre_414" in name and name.endswith(".ipynb"))
        folder = self.library.exercise_folders[notebook["parent"]]
        self.assertEqual(folder["title"], "pre_414")
        self.assertEqual(folder["crumbs"][0]["name"], guide.ML_DIR)
        self.assertEqual(folder["crumbs"][-1]["name"], "labs")
        self.assertIn(notebook["file"], {entry["file"] for entry in folder["entries"]})
        quiz_pages = [entry for name, entry in by_name.items()
                      if name.endswith(("part1.png", "part2.png")) and entry["program"] == guide.DL_DIR]
        self.assertTrue(quiz_pages)
        self.assertTrue({page["parent"] for page in quiz_pages} <= set(self.library.exercise_folders))

    def test_optional_ml_labs_have_local_copies_and_support_files(self):
        labs = {i["title"]: i for key in ("ml-2", "ml-3") for i in items(self.sections[key])
                if i["title"] in guide.ML_OPTIONAL_LABS}
        self.assertEqual(set(labs), set(guide.ML_OPTIONAL_LABS))
        helpers = {"Derivatives lab": "lab_utils_backprop.py", "Backpropagation lab": "lab_utils_backprop.py",
                   "PCA and data visualization lab": "toy_dataset.csv", "State-action value function lab": "utils.py"}
        for title, item in labs.items():
            with self.subTest(lab=title):
                self.assertTrue(item["optional"])
                self.assertEqual(item["kind"], "Notebook")
                notebook = self.library.path(item["links"][0]["file"])
                self.assertEqual(notebook.name, guide.ML_OPTIONAL_LABS[title][1])
                self.assertTrue((notebook.parent / helpers[title]).is_file())

    def test_bonus_does_not_become_required(self):
        ethics = next(i for i in items(self.sections["fast-1"]) if i["title"] == "Data ethics")
        self.assertTrue(ethics["optional"])
        bonuses = [i for i in items(self.sections["dl-5"]) if i["group"] == "Bonus notebooks"]
        self.assertTrue(bonuses)
        self.assertTrue(all(i["optional"] for i in bonuses))


class RangeTests(unittest.TestCase):
    def test_supported_ranges(self):
        for header, result in [(None, (0, 9)), ("bytes=0-2", (0, 2)), ("bytes=9-", (9, 9)),
                               ("bytes=4-200", (4, 9)), ("bytes=-4", (6, 9)), ("bytes=-99", (0, 9))]:
            with self.subTest(header=header):
                self.assertEqual(guide.byte_range(header, 10), result)

    def test_rejects_unsatisfiable_or_multiple_ranges(self):
        for header in ["bytes=-", "bytes=10-", "bytes=-0", "bytes=9-2", "bytes=1-2,3-4", "items=0-2"]:
            with self.subTest(header=header), self.assertRaises(ValueError):
                guide.byte_range(header, 10)


class HTTPTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(TemporaryDirectory())
        self.root = Path(temp).resolve()
        self.enterContext(patch.dict(os.environ, XDG_STATE_HOME=str(self.root)))
        self.library = guide.Library(self.root)
        for name, data in {
            "video with spaces.mp4": b"0123456789",
            "video.srt": b"1\n00:00:01,100 --> 00:00:02,200\nCaption\n",
            "reference.html": b"<script>throw new Error('unsafe')</script>",
            "blank.txt": b"",
            "class notes.md": b"# Lesson notes\n",
        }.items():
            (self.root / name).write_bytes(data)
        self.video = self.library.link(self.root, self.root / "video with spaces.mp4", "Play")["file"]
        self.caption = self.library.link(self.root, self.root / "video.srt", "Caption")["file"]
        self.reading = self.library.link(self.root, self.root / "reference.html", "Reference")["file"]
        self.empty = self.library.link(self.root, self.root / "blank.txt", "Empty")["file"]
        self.library.keys["known"] = (str(self.root), "stored-id")
        self.host, self.origin = self.enterContext(local_server(self.library))

    def request(self, route="", method="GET", headers=None, body=None):
        conn = HTTPConnection(self.host, timeout=4)
        try:
            conn.request(method, "/test/" + route, body=body, headers=headers or {})
            response = conn.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            conn.close()

    def test_landing_page_and_head(self):
        self.assertEqual(self.request()[2], b"<h1>Test page</h1>")
        status, headers, body = self.request(f"file/{self.video}", "HEAD")
        self.assertEqual((status, headers["Content-Length"], body), (200, "10", b""))
        self.assertIn("video%20with%20spaces.mp4", headers["Content-Disposition"])
        self.assertEqual(self.request(f"file/{self.empty}")[2], b"")

    def test_streams_partial_media_for_browser_seeking(self):
        status, headers, data = self.request(f"file/{self.video}", headers={"Range": "bytes=3-5"})
        self.assertEqual((status, headers["Content-Range"], data), (206, "bytes 3-5/10", b"345"))
        self.assertEqual(self.request(f"file/{self.video}", headers={"Range": "bytes=20-"})[0], 416)

    def test_caption_and_untrusted_html_headers(self):
        status, headers, data = self.request(f"captions/{self.caption}")
        self.assertEqual(status, 200)
        self.assertTrue(headers["Content-Type"].startswith("text/vtt"))
        self.assertIn(b"00:00:01.100 --> 00:00:02.200", data)
        self.assertEqual(self.request(f"captions/{self.video}")[0], 404)
        self.assertIn("sandbox", self.request(f"file/{self.reading}")[1]["Content-Security-Policy"])

    def test_bundled_assets_are_served_locally(self):
        for asset, mime in (("assets/plyr/plyr.min.js", "javascript"),
                            ("assets/plyr/plyr.css", "text/css"),
                            ("assets/plyr/plyr.svg", "image/svg+xml"),
                            ("assets/completion-chart.js", "javascript"),
                            ("assets/fonts/adwaita-sans.woff2", "font/woff2"),
                            ("assets/eclipse.js", "javascript"),
                            ("assets/drifters.js", "javascript"),
                            ("assets/fleet.js", "javascript"),
                            ("assets/three/three.core.min.js", "javascript"),
                            ("assets/three/three.module.min.js", "javascript"),
                            ("assets/sky.js", "javascript"),
                            ("assets/ridge.webp", "image/webp"),
                            ("assets/guide-icon.svg", "image/svg+xml")):
            with self.subTest(asset=asset):
                status, headers, content = self.request(asset)
                self.assertEqual(status, 200)
                self.assertIn(mime, headers["Content-Type"])
                self.assertGreater(len(content), 500)
        self.assertEqual(self.request("assets/../ml_learning_path.py")[0], 404)
        policy = self.request()[1]["Content-Security-Policy"]
        self.assertIn("script-src 'self'", policy)
        self.assertIn("font-src 'self'", policy)
        self.assertIn("media-src 'self'", policy)

    def test_resume_endpoints_validate_targets_and_origin(self):
        key = "f" * 24
        self.library.video_keys.add(key)
        self.library.visit_keys.add(key)
        self.library.weeks.add("dl-1/w2")
        root = {"Origin": self.origin}
        self.assertEqual(self.request("position/dl-1/w2", "POST")[0], 403)
        self.assertEqual(self.request("position/dl-1/w3", "POST", root)[0], 404)
        self.assertEqual(self.request("position/dl-1/w2", "POST", root)[0], 200)
        self.assertEqual(self.request(f"playback/{key}/99999", "POST", root)[0], 404)
        self.assertEqual(self.request(f"playback/{key}/32", "POST", root)[0], 200)
        self.assertEqual(self.request(f"visited/{key}", "POST")[0], 403)
        self.assertEqual(self.request("visited/" + "0" * 24, "POST", root)[0], 404)
        self.assertEqual(self.request(f"visited/{key}", "POST", root)[0], 200)
        self.library.step_weeks["known"] = "dl-1/w2"
        self.assertEqual(self.request("position/dl-1/w2/other/412", "POST", root)[0], 404)
        self.assertEqual(self.request("position/dl-1/w2/known/412", "POST", root)[0], 200)
        self.assertEqual(json.loads(self.request("library")[2])["resume"],
                         {"week": "dl-1/w2", "item": "known", "scroll": 412, "theme": "system", "sidebarWidth": None, "videos": {key: 32},
                          "visited": [key]})

    def test_offline_coverage_reports_missing_materials(self):
        status, _, body = self.request("coverage")
        self.assertEqual(status, 200)
        coverage = json.loads(body)
        self.assertEqual([course["key"] for course in coverage], ["ml", "dl", "mit", "fast"])
        self.assertTrue(all(not course["ready"] for course in coverage))
        self.assertEqual(coverage[0], {"key": "ml", "ready": False, "videos": 0, "videoTarget": 151,
                                       "notebooks": 0, "notebookTarget": 68})

    def test_vlc_is_an_explicit_native_video_action(self):
        with patch.object(guide, "launch_vlc", return_value="VLC requested") as vlc:
            status, _, body = self.request(f"open/{self.video}/vlc", "POST", {"Origin": self.origin})
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(body)["message"], "VLC requested")
            vlc.assert_called_once_with(self.root / "video with spaces.mp4")

    def test_notebook_opens_in_jupyter_from_default_and_app_chooser(self):
        path = self.root / "lab #1.ipynb"
        path.write_text("{}")
        link = self.library.link(self.root, path, "Open notebook")
        self.assertEqual((link["label"], link["action"]), ("Open", "open"))
        file = link["file"]
        origin = {"Origin": self.origin}
        url = "http://127.0.0.1:8888/notebooks/lab%20%231.ipynb?token=test"
        with patch.object(guide.legacy, "app_choices", return_value=[]):
            choices = json.loads(self.request(f"apps/{file}")[2])["apps"]
        self.assertEqual(choices[0]["key"], "jupyter")
        with patch.object(guide.NotebookServer, "url_for", return_value=url) as notebook, \
                patch.object(guide.webbrowser, "open", return_value=True) as browser, \
                patch.object(guide, "launch_file") as desktop:
            self.assertEqual(self.request(f"open/{file}", "POST")[0], 403)
            notebook.assert_not_called()
            for endpoint in (f"open/{file}", f"open/{file}/with/jupyter"):
                status, _, body = self.request(endpoint, "POST", origin)
                self.assertEqual(status, 200)
                self.assertEqual(json.loads(body)["message"], "Opened in Jupyter Notebook.")
                notebook.assert_called_with(path)
                browser.assert_called_with(url, new=2, autoraise=True)
            notebook.side_effect = OSError("Jupyter Notebook is unavailable.")
            status, _, body = self.request(f"open/{file}", "POST", origin)
            self.assertEqual(status, 422)
            self.assertEqual(json.loads(body)["message"], "Jupyter Notebook is unavailable.")
            desktop.assert_not_called()

    def test_invalid_hosts_routes_and_file_indexes(self):
        self.assertEqual(self.request(headers={"Host": "unrelated.example"})[0], 404)
        self.assertEqual(self.request("file/999")[0], 404)
        self.assertEqual(self.request("file/../../etc/passwd")[0], 404)
        conn = HTTPConnection(self.host, timeout=4)
        try:
            conn.request("GET", "/wrong-token/")
            self.assertEqual(conn.getresponse().status, 404)
        finally:
            conn.close()

    def test_symlink_escape_after_indexing(self):
        path = self.root / "video with spaces.mp4"
        with TemporaryDirectory() as outside:
            target = Path(outside) / "outside.mp4"
            target.write_bytes(b"outside")
            path.unlink()
            self.make_symlink(path, target)
            self.assertEqual(self.request(f"file/{self.video}")[0], 404)

    def make_symlink(self, link, target):
        try:
            link.symlink_to(target)
        except OSError as error:
            if getattr(error, "winerror", None) == 1314:
                self.skipTest("Windows cannot create symlinks for this user")
            raise

    def test_progress_round_trip_and_rejects_cross_origin(self):
        route = "progress/known/complete"
        self.assertEqual(self.request(route, "POST")[0], 403)
        self.assertEqual(self.request(route, "POST", {"Origin": "https://example.com"})[0], 403)
        self.assertEqual(self.request(route, "POST", {"Origin": self.origin})[0], 200)
        self.assertIn("known", json.loads(self.request("library")[2])["completed"])
        self.assertEqual(self.request("progress/other/complete", "POST", {"Origin": self.origin})[0], 404)
        self.assertEqual(self.request("progress/known/incomplete", "POST", {"Origin": self.origin})[0], 200)
        self.assertNotIn("known", json.loads(self.request("library")[2])["completed"])

    def test_reports_storage_paths(self):
        stored = json.loads(self.request("library")[2])["storage"]
        self.assertEqual(Path(stored["progress"]), self.root / "ml-course-map" / "progress.sqlite3")
        self.assertEqual(Path(stored["courses"]), self.root)
        self.assertNotIn("launcher", stored)

    def test_open_storage_folders(self):
        expected = {"progress": self.root / "ml-course-map", "courses": self.root,
                    "runtime": self.root}
        locations = {key: str(path) for key, path in expected.items()}
        locations["progress"] += "/progress.sqlite3"
        expected["progress"].mkdir(exist_ok=True)
        origin = {"Origin": self.origin}
        with patch.object(guide, "storage_locations", return_value=locations), \
                patch.object(guide, "launch_file", return_value="Opened") as launch:
            self.assertEqual(self.request("storage/courses/open", "POST")[0], 403)
            self.assertEqual(self.request("storage/other/open", "POST", origin)[0], 404)
            for key, folder in expected.items():
                self.assertEqual(self.request(f"storage/{key}/open", "POST", origin)[0], 200)
                launch.assert_called_with(folder)
            self.assertEqual(launch.call_count, 3)

    def test_completion_history_is_scoped_to_tracked_items_and_updates_after_undo(self):
        origin = {"Origin": self.origin}
        today = date.today()
        yesterday = (today - timedelta(days=1)).isoformat()
        older = (today - timedelta(days=45)).isoformat()
        course = str(self.root)
        self.library.keys.update({"yesterday": (course, "yesterday"), "older": (course, "older")})
        for item in ("known", "known", "yesterday", "older"):
            self.assertEqual(self.request(f"progress/{item}/complete", "POST", origin)[0], 200)
        with guide.legacy.progress_store() as db:
            db.execute("INSERT INTO completed VALUES (?, 'unindexed')", (course,))
            db.executemany("UPDATE completion_days SET study_day = ? WHERE course_root = ? AND item_id = ?",
                           [(yesterday, course, "yesterday"), (older, course, "older")])
        stats = json.loads(self.request("activity")[2])
        self.assertEqual(set(stats), {"days", "history", "currentStreak", "completedToday"})
        self.assertEqual(stats["history"], [{"day": older, "completed": 1}])
        self.assertEqual(len(stats["days"]), 30)
        self.assertEqual([entry["completed"] for entry in stats["days"][-2:]], [1, 1])
        self.assertEqual(stats["currentStreak"], 2)
        self.assertEqual(self.request("progress/known/incomplete", "POST", origin)[0], 200)
        stats = json.loads(self.request("activity")[2])
        self.assertEqual(stats["days"][-1]["completed"], 0)
        self.assertEqual(stats["currentStreak"], 1)
        self.assertEqual(self.request("activity", "POST", origin, b"{}")[0], 404)

    def test_markdown_preview_and_relative_assets_stay_inside_course(self):
        course = self.root / "course"
        notes = course / "notes"
        notes.mkdir(parents=True)
        source = notes / "lesson.md"
        source.write_text("# Lesson\n\n![Plot](../plot%20one.png)", encoding="utf-8")
        (course / "plot one.png").write_bytes(b"PNG")
        (course / "linked.markdown").write_text("# Linked", encoding="utf-8")
        outside = self.root / "outside.png"
        outside.write_bytes(b"outside")
        self.make_symlink(course / "escape.png", outside)
        hidden = course / ".private"
        hidden.mkdir()
        (hidden / "plot.png").write_bytes(b"private")
        self.make_symlink(course / "hidden.png", hidden / "plot.png")
        link = self.library.link(course, source, "Lesson")
        self.assertTrue(link["markdown"])
        index = link["file"]
        status, _, payload = self.request(f"markdown/{index}")
        self.assertEqual(status, 200)
        preview = json.loads(payload)
        self.assertEqual(preview["relative"], "notes/lesson.md")
        self.assertIn("../plot%20one.png", preview["source"])

        def related(kind, path):
            return self.request(f"{kind}/{index}?" + urlencode({"path": path}))

        self.assertEqual(related("markdown-file", "plot one.png")[2], b"PNG")
        self.assertEqual(json.loads(related("markdown", "linked.markdown")[2])["source"], "# Linked")
        self.assertEqual(related("markdown", "plot one.png")[0], 404)
        self.assertEqual(self.request(f"markdown/{self.video}")[0], 404)
        for path in ("../outside.png", str(outside), "escape.png", "hidden.png", ".private/plot.png"):
            with self.subTest(path=path):
                self.assertEqual(related("markdown-file", path)[0], 404)

    @unittest.skipIf(guide.WINDOWS, "Tests the Linux desktop association")
    def test_markdown_opens_in_obsidian_by_default(self):
        path = self.root / "class notes.md"
        link = self.library.link(self.root, path, "Reading")
        self.assertEqual(link["action"], "open")
        app = ("md.obsidian.Obsidian.desktop", Path("/desktop/obsidian.desktop"), "Obsidian", {})
        with patch.object(guide.shutil, "which", return_value="/usr/bin/gio"), \
                patch.object(guide.legacy, "desktop_entries", return_value=iter([app])), \
                patch.object(guide.legacy, "launch", return_value="Opened") as launch:
            status = self.request(f"open/{link['file']}", "POST", {"Origin": self.origin})[0]
            self.assertEqual(status, 200)
            launch.assert_called_once_with(path, ("gio", "launch", str(app[1])), "Obsidian")

    @unittest.skipUnless(guide.WINDOWS, "Tests the Windows desktop association")
    def test_windows_opens_registered_path_with_the_default_app(self):
        origin = {"Origin": self.origin}
        with patch.object(guide.os, "startfile") as start:
            self.assertEqual(self.request(f"open/{self.video}/with/default", "POST", origin)[0], 200)
            start.assert_called_once_with(str(self.root / "video with spaces.mp4"))

    def test_stop_requires_local_origin_and_guide_token(self):
        self.assertEqual(self.request("shutdown", "POST")[0], 403)
        self.assertEqual(self.request("shutdown", "POST", {"Origin": "https://example.com"})[0], 403)
        self.assertEqual(self.request("shutdown", "POST", {"Origin": self.origin, "Host": "example.com"})[0], 404)
        self.assertEqual(self.request("shutdown", "POST", {"Origin": self.origin})[0], 200)

    def test_open_only_accepts_registered_paths(self):
        with patch.object(guide, "launch_file", return_value="Opened") as launch:
            self.assertEqual(self.request(f"open/{self.video}", "POST", {"Origin": self.origin})[0], 200)
            launch.assert_called_once_with(self.root / "video with spaces.mp4")
            self.assertEqual(self.request("open/999", "POST", {"Origin": self.origin})[0], 422)
            launch.assert_called_once()

    def test_file_actions_for_registered_exercise_assets(self):
        self.library.exercise_folders[8] = {"title": "Test", "crumbs": [], "entries": []}
        self.assertEqual(self.request("exercises/8")[0], 404)
        self.assertEqual(self.request("exercises/index")[0], 200)
        path = json.loads(self.request(f"path/{self.video}")[2])
        self.assertEqual(Path(path["path"]), self.root / "video with spaces.mp4")
        with patch.object(guide.legacy, "app_choices",
                          return_value=[("editor", "Editor", ("editor",), "Suggested")]), \
                patch.object(guide.legacy, "launch", return_value="Opened") as launch:
            self.assertEqual(json.loads(self.request(f"apps/{self.video}")[2])["apps"][0]["key"], "editor")
            self.assertEqual(self.request(f"open/{self.video}/with/editor", "POST", {"Origin": self.origin})[0], 200)
            self.assertEqual(self.request(f"open/{self.video}/with/other", "POST", {"Origin": self.origin})[0], 422)
            launch.assert_called_once()

    def test_quick_recheck_keeps_the_original_completion_day(self):
        root, item = self.library.keys["known"]
        older_day = (date.today() - timedelta(days=3)).isoformat()
        self.library.set_completed("known", True)
        with guide.legacy.progress_store() as db:
            db.execute("UPDATE completion_days SET study_day = ? WHERE course_root = ? AND item_id = ?",
                       (older_day, root, item))
        self.library.set_completed("known", False)
        self.assertEqual(json.loads(self.request("activity")[2])["completedToday"], 0)
        self.library.set_completed("known", True)
        self.assertEqual(json.loads(self.request("activity")[2])["completedToday"], 0)
        with guide.legacy.progress_store() as db:
            self.assertEqual(db.execute("SELECT study_day FROM completion_days").fetchone(), (older_day,))

        self.library.set_completed("known", False)
        with guide.legacy.progress_store() as db:
            db.execute("UPDATE completion_undos SET undone_at = undone_at - 601")
        self.library.set_completed("known", True)
        self.assertEqual(json.loads(self.request("activity")[2])["completedToday"], 1)

    def test_sidebar_width_can_be_saved_within_limits(self):
        headers = {"Origin": self.origin}
        self.assertEqual(self.request("sidebar/352", "POST")[0], 403)
        self.assertEqual(self.request("sidebar/900", "POST", headers)[0], 404)
        self.assertEqual(self.request("sidebar/352", "POST", headers)[0], 200)
        self.assertEqual(json.loads(self.request("library")[2])["resume"]["sidebarWidth"], 352)

    def test_theme_saves_and_is_visible_on_later_requests(self):
        self.assertEqual(self.request("theme/dark", "POST")[0], 403)
        origin = {"Origin": self.origin}
        for theme in ("system", "light", "dark", "sepia", "eclipse", "aubergine"):
            with self.subTest(theme=theme):
                self.assertEqual(self.request(f"theme/{theme}", "POST", origin)[0], 200)
                self.assertEqual(json.loads(self.request("library")[2])["resume"]["theme"], theme)
        self.assertEqual(self.request("theme/unknown", "POST", origin)[0], 404)
        self.assertEqual(json.loads(self.request("library")[2])["resume"]["theme"], "aubergine")

    def test_legacy_theme_preferences_map_to_their_replacements(self):
        origin = {"Origin": self.origin}
        for previous, replacement in (("glacier", "light"), ("blush", "sepia"),
                                      ("dawn", "eclipse"), ("orbit", "eclipse"),
                                      ("midnight", "dark"), ("glossy", "aubergine")):
            with self.subTest(previous=previous):
                with guide.resume_store() as db:
                    db.execute("INSERT OR REPLACE INTO guide_resume VALUES (?, 'theme', ?)",
                               (str(self.root), previous))
                self.assertEqual(json.loads(self.request("library")[2])["resume"]["theme"], replacement)
                self.assertEqual(self.request(f"theme/{previous}", "POST", origin)[0], 200)
                with guide.resume_store() as db:
                    stored = db.execute("SELECT value FROM guide_resume WHERE guide_root = ? AND key = 'theme'",
                                        (str(self.root),)).fetchone()
                self.assertEqual(stored, (replacement,))

    def test_exercise_index_can_be_deferred_without_changing_registered_ids(self):
        exercise = self.root / guide.MIT_DIR / "exercise"
        exercise.mkdir(parents=True)
        notebook = exercise / "notes.ipynb"
        notebook.write_text("{}")
        markdown = exercise / "guide.markdown"
        markdown.write_text("# Exercise guide\n\n![Plot](plot.png)")
        image = exercise / "plot.png"
        image.write_bytes(b"PNG")
        library = guide.Library(self.root, defer_exercises=True)
        original = list(library.files)
        self.assertEqual(library.exercise_files, [])
        library.ensure_exercises()
        library.ensure_exercises()
        self.assertEqual(library.files[:len(original)], original)
        files = {library.path(entry["file"]): entry for entry in library.exercise_files}
        self.assertEqual(set(files), {notebook, markdown, image})
        with local_server(library) as (_, origin):
            base = origin + "/test/"
            with urlopen(base + "exercises/index") as response:
                indexed = {entry["name"]: entry for entry in json.load(response)}
            with urlopen(base + f"exercises/{files[markdown]['parent']}") as response:
                listed = {entry["name"]: entry for entry in json.load(response)["entries"]}
            self.assertTrue(indexed[markdown.name]["markdown"])
            self.assertTrue(listed[markdown.name]["markdown"])
            self.assertNotIn("markdown", listed[notebook.name])
            with urlopen(base + f"markdown-file/{files[markdown]['file']}?path=exercise/plot.png") as response:
                self.assertEqual(response.read(), b"PNG")


class LaunchTests(unittest.TestCase):
    def test_repeated_launch_reuses_running_page(self):
        library = guide.Library(CATALOG_ROOT)
        with TemporaryDirectory() as directory, patch.dict(os.environ, XDG_RUNTIME_DIR=directory):
            with local_server(library) as (_, origin):
                appdir = Path(directory) / guide.APP_ID
                appdir.mkdir()
                key = guide.hashlib.sha256(str(library.root).encode()).hexdigest()[:16]
                (appdir / f"{key}.url").write_text(origin + "/test/")
                with (appdir / f"{key}.lock").open("a+b") as lock:
                    guide.lock_file(lock)
                    with patch.object(guide.webbrowser, "open") as open_browser, patch.object(guide, "serve") as serve, \
                            patch.object(guide, "Library") as build:
                        guide.launch(library.root, b"Unused")
                serve.assert_not_called()
                build.assert_not_called()
                open_browser.assert_called_once_with(origin + "/test/", new=2, autoraise=True)

    def test_terminal_stop_shuts_down_and_preserves_progress(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            base = [sys.executable, "-B", str(guide.HERE / "ml_learning_path.py"), "--root", tmp]
            env = {**os.environ, "XDG_RUNTIME_DIR": tmp, "XDG_STATE_HOME": tmp}
            with subprocess.Popen(base + ["--no-browser"], stdout=subprocess.PIPE, text=True, env=env) as process:
                try:
                    with patch.dict(os.environ, XDG_RUNTIME_DIR=tmp):
                        _, address_file = guide.runtime_files(directory)
                    deadline = monotonic() + 10
                    while not address_file.is_file() and process.poll() is None and monotonic() < deadline:
                        sleep(0.05)
                    self.assertTrue(address_file.is_file(), "Guide did not start")
                    url = process.stdout.readline().strip()
                    self.assertTrue(url.startswith("http://127.0.0.1:"))
                    with urlopen(url + "library", timeout=5) as response:
                        payload = json.load(response)
                    self.assertFalse(any((directory / name).exists() for name in guide.PROGRAM_DIRECTORIES.values()))
                    sections = {section["id"]: section for section in payload["sections"]}
                    self.assertTrue({"ml-1", "mit", "fast-1"} <= sections.keys())
                    first_video = items(sections["ml-1"])[0]
                    self.assertEqual([link["action"] for link in first_video["links"]], ["external"])
                    key = first_video["id"]
                    progress_db = Path(payload["storage"]["progress"])
                    address = urlsplit(url)
                    write = Request(url + f"progress/{key}/complete", method="POST",
                                    headers={"Origin": f"{address.scheme}://{address.netloc}"})
                    with urlopen(write, timeout=5) as response:
                        self.assertEqual(response.status, 200)
                    result = subprocess.run(base + ["--stop"], capture_output=True, text=True, timeout=10, env=env, check=True)
                    self.assertIn("Guide server stopped.", result.stdout)
                    self.assertEqual(process.wait(timeout=5), 0)
                    self.assertTrue(progress_db.is_file())
                    with patch.dict(os.environ, XDG_STATE_HOME=tmp):
                        self.assertIn(key, guide.Library(directory).completed())
                    result = subprocess.run(base + ["--stop"], capture_output=True, text=True, timeout=5, env=env, check=True)
                    self.assertIn("already stopped", result.stdout)
                finally:
                    if process.poll() is None:
                        process.terminate()
                        process.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()

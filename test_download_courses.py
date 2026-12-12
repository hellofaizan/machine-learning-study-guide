from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
import unittest
import zipfile

from download_courses import (
    archives_in, course_parser, download, guide, import_archive, merge, sha256,
    unpack, video_jobs,
)
from guide_support import course_sources


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.cache = self.root / "cache"
        self.cache.mkdir()
        self.archive = self.root / "course.zip"

    def write_zip(self, entries):
        with zipfile.ZipFile(self.archive, "w") as file:
            for name, data in entries:
                file.writestr(name, data)

    def test_import_and_retry_preserve_existing_study_files(self):
        self.write_zip([("bundle/1. machine-learning/lesson.mp4", b"video"),
                        ("bundle/exercise/lab.ipynb", b"notebook")])
        import_archive("ml", str(self.archive), sha256(self.archive), self.root, self.cache)
        target = self.root / "Machine Learning Specialization" / "exercise" / "lab.ipynb"
        self.assertEqual(target.read_bytes(), b"notebook")
        target.write_bytes(b"user work")
        import_archive("ml", str(self.archive), sha256(self.archive), self.root, self.cache)
        self.assertEqual(target.read_bytes(), b"user work")

    def test_remote_archives_require_a_checksum(self):
        with self.assertRaisesRegex(ValueError, "Supply --sha256"):
            import_archive("dl", "https://example.com/export.zip", "", self.root, self.cache)

    def test_archive_checksum_mismatch_leaves_library_untouched(self):
        self.write_zip([("bundle/1. machine-learning/lesson.mp4", b"video")])
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            import_archive("ml", str(self.archive), "0" * 64, self.root, self.cache)
        self.assertFalse((self.root / "Machine Learning Specialization").exists())

    def test_reject_traversal_and_special_files(self):
        self.write_zip([("../escaped", b"file")])
        with self.assertRaisesRegex(ValueError, "unsafe"):
            unpack(self.archive, self.cache)
        link = zipfile.ZipInfo("link")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        self.write_zip([(link, b"../escape")])
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            unpack(self.archive, self.cache)
        self.assertFalse((self.root / "escaped").exists())

    def test_merge_preserves_existing_folders_and_rejects_symlink_targets(self):
        stage = self.root / "stage"
        stage.mkdir()
        (stage / "notes.txt").write_text("course")
        target = self.root / "target"
        target.symlink_to(self.cache, target_is_directory=True)
        with self.assertRaisesRegex(OSError, "symbolic link"):
            merge(stage, target)
        self.assertFalse((self.cache / "notes.txt").exists())

    def test_public_aliases_become_regular_in_tree_files(self):
        alias = zipfile.ZipInfo("book/clean/images")
        alias.external_attr = (stat.S_IFLNK | 0o777) << 16
        self.write_zip([("book/images/chart.png", b"picture"), (alias, b"../images")])
        unpack(self.archive, self.cache, public_links=True)
        image = self.cache / "book/clean/images/chart.png"
        self.assertEqual(image.read_bytes(), b"picture")
        self.assertFalse(image.parent.is_symlink())

    def test_find_named_archives_and_choose_explicit_override(self):
        (self.root / "ml.zip").touch()
        (self.root / "dl.tar.gz").touch()
        self.assertEqual(set(archives_in(self.root)), {"ml", "dl"})
        (self.root / "ml.tgz").touch()
        with self.assertRaisesRegex(ValueError, "Multiple archives"):
            archives_in(self.root)
        self.assertEqual(archives_in(self.root, {"ml"}), {"dl": str(self.root / "dl.tar.gz")})


class DownloadSourcesTests(unittest.TestCase):
    def test_sources_cover_every_catalog_video(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        jobs = dict(video_jobs(root, course_sources(), ("ml", "mit", "fast")))
        catalog = guide.legacy.COURSE
        expected_ml = {
            root / guide.ML_DIR / catalog["paths"][row["path"]]
            for course in catalog["courses"] for week in course["weeks"]
            for group in week["groups"] for row in group["rows"] if row["kind"] == "video"
        }
        self.assertEqual({path for path in jobs if path.is_relative_to(root / guide.ML_DIR)}, expected_ml)
        self.assertEqual(len(jobs), len(expected_ml) + 9 + 26)
        self.assertTrue(all(jobs.values()))

        existing = next(iter(expected_ml))
        existing.parent.mkdir(parents=True)
        existing.write_bytes(b"studying")
        self.assertNotIn(existing, dict(video_jobs(root, course_sources(), ("ml",))))

    def test_verify_selected_program_reports_incomplete_without_creating_cache(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        parser = course_parser()
        args = parser.parse_args(["--root", str(root), "--verify", "--only", "dl"])
        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(download(args, parser), 2)
        self.assertEqual(len(output.getvalue().splitlines()), 1)
        self.assertTrue(output.getvalue().startswith("dl"))
        self.assertFalse((root / ".course-downloads").exists())


if __name__ == "__main__":
    unittest.main()

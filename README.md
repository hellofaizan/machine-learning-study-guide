# Machine Learning Study Guide

A local study desk for Andrew Ng’s Machine Learning and Deep Learning specializations, fast.ai, and MIT 6.S191. It reads course files from disk and runs on a loopback address. Python 3.11 or newer and a modern browser are enough to run the guide. The downloader uses curl on Linux. VLC and Obsidian are optional desktop integrations.

## Run the guide

From the checkout, with your course folders beside the script:

```sh
python3 -B ml_learning_path.py
```

To use a separate library or add the app to the Linux menu:

```sh
python3 -B ml_learning_path.py --root "$HOME/Learn/Plan" --install-launcher
```

Open **Machine Learning Study Guide** from the app menu. **Data & server** shows the storage locations and can stop the server. From a terminal, run `python3 -B ml_learning_path.py --root "$HOME/Learn/Plan" --stop`.

## Download and restore materials

Fetch MIT’s nine 2026 slide decks and lab repository, the fast.ai Part 1 and Part 2 notebooks, and the fast.ai book notebooks for personal study:

```sh
python3 -B download_courses.py --root "$HOME/Learn/Plan"
```

The repository snapshots are pinned to Git revisions. The script caches transfers in `.course-downloads`, retries transient failures, resumes when a server supports byte ranges, and leaves existing course files in place. Run it again after an interruption. The guide links to the official online MIT and fast.ai lectures until matching offline videos are present.

For a fully offline library, bring course folders from your existing library or import ZIP or tar archives you have authorized access to. Use Coursera’s own download and lab export controls for files available with your enrollment. The two Coursera specializations require supplied archives for automatic import. Each archive may have an enclosing folder.

| Key | Target folder | Archive layout inside the enclosing folder |
| --- | --- | --- |
| `ml` | `Machine Learning Specialization` | `1. machine-learning` and the other numbered course folders, plus `exercise` |
| `dl` | `Deep Learning Specialization` | All five numbered course folders with their `lectures` and `slides`, plus `exercise` |
| `mit` | `MIT 6.S191 - Introduction to Deep Learning` | `lectures`, `slides`, and `exercise` |
| `fast` | `fast.ai - Practical Deep Learning for Coders` | `lectures/Part 1`, `lectures/Part 2`, and `exercise` |

Preserve original filenames and include the data and helper files used by each notebook. Use two-digit lecture prefixes for MIT and fast.ai, such as `01 - Lecture title.mp4`. For the Machine Learning Specialization, the guide uses the exact relative names in [the local catalog](catalog/ml-specialization.json). Deep Learning Specialization week folders use the original `01_`, `02_`, and subsequent prefixes inside each course’s `lectures` folder.

```sh
python3 -B download_courses.py --root "$HOME/Learn/Plan" --skip-public \
  --archive "ml=$HOME/Downloads/ml-course.zip" \
  --archive "dl=$HOME/Downloads/deep-learning.tar.gz"

python3 -B download_courses.py --root "$HOME/Learn/Plan" --verify
```

For a direct HTTPS archive, provide its SHA-256 as `--sha256 dl=<64 hexadecimal characters>` alongside `--archive dl=<URL>`. Run `sha256sum /path/to/archive` on the trusted original if you host it yourself. Leave enough space for the transfer and extracted files. Failed archive validation leaves the destination untouched. A run of `--verify` checks offline lecture coverage and notebook presence for all four programs and exits with status 2 when a library is partial.

Official sources

- [MIT 6.S191 lectures and slides](https://introtodeeplearning.com/) and [MIT lab materials](https://github.com/MITDeepLearning/introtodeeplearning)
- [fast.ai Part 1](https://github.com/fastai/course22), [Part 2](https://github.com/fastai/course22p2), and [book notebooks](https://github.com/fastai/fastbook)
- [Machine Learning Specialization](https://www.deeplearning.ai/courses/machine-learning-specialization/) and [Deep Learning Specialization](https://www.deeplearning.ai/specializations/deep-learning/)

## Using the guide

Search from the header and use **Filters** to combine course, subsection, completion status, material type, and study path. Open a program in the sidebar to reveal course titles and their progress meters. Opening an item marks it visited. The checkbox records completion.

The progress dashboard shows active time, viewing time, streaks, and completed work. It records real elapsed time while the guide is focused. Lesson time stops after two minutes without input and playback counts while video is playing in the guide. Time spent in other apps and study time from older versions are outside these totals.

## Development

```sh
python3 -B -m unittest discover -v
```

For catalog integration tests against a separate existing library, set `ML_STUDY_TEST_LIBRARY` to its path. See [Maintenance](docs/maintenance.md) for the code map, route contracts, and what to check after UI or catalog changes.

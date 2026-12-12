<img src="assets/guide-icon.svg" alt="" width="72">

# Machine Learning Study Guide

Keep lectures, notebooks, quizzes, and notes together on your own machine. The guide remembers the lesson you were on, resumes local video playback, and shows how much you’ve studied over time.

![Course map with lesson checkmarks and a course progress meter](docs/screenshots/course-map.png)

[Dark mode and the progress dashboard](docs/screenshots/progress-dark.png) · [Search with course and activity filters](docs/screenshots/search.png)

Screenshots use demo progress.

## Quick start

Download this repository from **Code → Download ZIP**, or clone it with Git. From the project folder on Linux, run:

```sh
python3 -B setup_study_guide.py
```

Setup creates an isolated Python 3.12 environment in `.venv`, installs Jupyter Notebook and common course packages, downloads MIT and fast.ai materials, and adds **Machine Learning Study Guide** to your app menu. It can install Python 3.12 automatically. Rerunning setup keeps existing course files and refreshes the launcher.

Open **Machine Learning Study Guide** from your app menu. Clicking **Open** on a notebook launches it in Jupyter Notebook in your browser. The guide starts a local Notebook server on the first click and stops it along with the guide. Save any open notebooks before selecting **Stop server**.

Setup needs Python 3.11 or newer with `venv` and `ensurepip`, curl, and several GB of free space for the packages. It installs CPU builds for the shared environment. Some labs also use their own datasets, cloud credentials, GPU runtimes, or older package versions. Follow the instructions in those notebooks. VLC and Obsidian are optional desktop integrations.

The Machine Learning Specialization and Deep Learning Specialization are imported from Coursera archives you supply using `--archives-dir` or `--archive`. See [Download and restore materials](#download-and-restore-materials).

Already have the course folders? Set up Jupyter and the launcher while skipping public downloads:

```sh
python3 -B setup_study_guide.py --skip-public
```

To open an existing library from a terminal:

```sh
python3 -B ml_learning_path.py
```

Use `--root` to install and launch a library stored elsewhere:

```sh
python3 -B setup_study_guide.py --root "$HOME/Learn/Plan"
```

Open **Data & server** to view storage locations or stop the server. From a terminal, run `python3 -B ml_learning_path.py --root "$HOME/Learn/Plan" --stop`.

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

Name the archives by their keys, such as `ml.zip` and `dl.tar.gz`, and put them in one folder:

```sh
python3 -B setup_study_guide.py --archives-dir "$HOME/Downloads/course-archives"
```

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

The guide opens where you left off. Use **Hide completed** or **Next unfinished** to move through the remaining work.

Click the search icon in the header or press `/`. Use **Filters** to combine course, subsection, completion status, and material type. Expand a program in the sidebar to see its courses and their progress, then expand a course to see its weeks. Opening an item marks it visited. The checkbox records completion.

The header’s **Theme** menu remembers your choice of Light, Dark, Sepia, Midnight, or Aubergine. **System** follows your device’s light or dark setting.

In a video, press **←** or **→** to seek 10 seconds and **Shift+,** or **Shift+.** to change playback speed. These shortcuts work as soon as the player opens. A seek entered while the video loads runs as soon as its duration is ready. The player shows the jump and the current speed, and you can mark the lesson complete from the player.

Markdown opens in the guide from lessons, exercise folders, and search results. Previews support images relative to the file, linked notes, tables, checklists, footnotes, and math. Select **Open with** from a file’s **⋯** menu to edit it in another app.

The header shows your streak and completed item count. A day counts toward the streak when you complete an activity. **Progress** shows the overall percentage and completed count across all trackable items, plus a breakdown by course. The completion chart shows how many items you completed each day over the last 7 or 30 days. Choose **All time by month** to see the longer trend. Older checkmarks saved before dates were recorded still count toward overall progress.

**Data & server** shows each program’s offline lecture and notebook coverage using the same check as `download_courses.py --verify`.

## Development

```sh
python3 -B -m unittest discover -v
```

For catalog integration tests against a separate existing library, set `ML_STUDY_TEST_LIBRARY` to its path. See [Maintenance](docs/maintenance.md) for the code map, route contracts, and what to check after UI or catalog changes.

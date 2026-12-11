<img src="assets/guide-icon.svg" alt="" width="72">

# Machine Learning Study Guide

Keep lectures, notebooks, quizzes, and notes together on your own machine. The guide remembers the lesson you were on, resumes local video playback, and shows how much you’ve studied over time.

![Course map with lesson checkmarks and a course progress meter](docs/screenshots/course-map.png)

[Dark mode and the progress dashboard](docs/screenshots/progress-dark.png) · [Search with course and activity filters](docs/screenshots/search.png)

Screenshots use demo progress.

## Quick start

Download this repository from **Code → Download ZIP**, or clone it with Git. Open a terminal in the project folder. On Linux, this downloads the publicly available MIT and fast.ai materials and adds the guide to your app menu:

```sh
python3 -B download_courses.py --install-launcher
```

Open **Machine Learning Study Guide** from the app menu. Coursera materials need a separate archive import. See [Download and restore materials](#download-and-restore-materials).

The guide uses Python 3.11 or newer and your browser. Downloads use curl. VLC and Obsidian are optional desktop integrations.

Already have the course folders next to the script? Run it directly:

```sh
python3 -B ml_learning_path.py
```

To use a separate library or add the app to the Linux menu:

```sh
python3 -B ml_learning_path.py --root "$HOME/Learn/Plan" --install-launcher
```

**Data & server** shows the storage locations and can stop the server. From a terminal, run `python3 -B ml_learning_path.py --root "$HOME/Learn/Plan" --stop`.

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
python3 -B download_courses.py --archives-dir "$HOME/Downloads/course-archives" --install-launcher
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

The **Course map** opens with your next lesson, a resume button for an in-progress video, and progress for each course. Bookmark lessons from any week or search result to keep them in **Saved lessons**. In a week, use **Hide completed** or **Next unfinished** to move through the remaining work.

Click the search icon in the header or press `/`. Use **Filters** to combine course, subsection, completion status, and material type. Open a program in the sidebar to reveal course titles and their progress meters. Opening an item marks it visited. The checkbox records completion. The theme button remembers your light or dark mode choice.

In a video, press **←** or **→** to seek 10 seconds and **Shift+,** or **Shift+.** to change playback speed. These shortcuts work as soon as the player opens. A seek entered while the video loads runs as soon as its duration is ready. The player shows the jump and the current speed, and you can mark the lesson complete from the player.

Markdown opens in the guide from lessons, exercise folders, and search results. Previews support images relative to the file, linked notes, tables, checklists, footnotes, and math. Use **Open with** to edit the original file in another app.

The header shows your current study streak and completed item count. A day counts toward the streak when you record study time or complete an item. The progress dashboard shows active time, viewing time, streaks, and completed work. **Daily activity** supports 7-day, 30-day, and all-time views, including cumulative completions. Lesson time stops after two minutes without input. Playback time counts while a video plays in the focused guide.

**Data & server** shows each program’s offline lecture and notebook coverage using the same check as `download_courses.py --verify`.

## Development

```sh
python3 -B -m unittest discover -v
```

For catalog integration tests against a separate existing library, set `ML_STUDY_TEST_LIBRARY` to its path. See [Maintenance](docs/maintenance.md) for the code map, route contracts, and what to check after UI or catalog changes.

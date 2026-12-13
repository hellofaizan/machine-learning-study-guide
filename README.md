<p align="center">
  <img src="assets/guide-icon.svg" alt="" width="78" height="78">
</p>

<h1 align="center">MLP · Machine Learning Path</h1>

<p align="center">
  Pick up where you left off. Study ML with a course map, a lecture player, Jupyter labs, and progress that lives on your computer.
</p>

## Download MLP

MLP runs natively on **Windows 10/11 (64-bit x86)** and Linux. Install Python 3.12 first. On Windows, use the 64-bit installer and leave the Python launcher enabled. [Get Python 3.12](https://www.python.org/downloads/release/python-31210/)

- **ZIP** · [Download MLP](https://github.com/sickboydroid/mlp-study/archive/refs/heads/main.zip) and extract it. Open a terminal in the extracted folder next to `setup_study_guide.py`.
- **Git** · Clone the repository, then open its folder.

```sh
git clone https://github.com/sickboydroid/mlp-study.git
cd mlp-study
```

## Quick start

The setup command creates the course folders, installs Jupyter and the course Python packages in `.venv`, and downloads all four course libraries. Leave about **35 GB** free for the full setup. You can rerun it after an interruption.

**Windows PowerShell**

```powershell
py -3.12 setup_study_guide.py
py -3.12 ml_learning_path.py
```

Setup downloads its own FFmpeg, yt-dlp, Deno, aria2, and Graphviz on Windows. It also installs the Microsoft C++ runtime if TensorFlow needs it. Windows may ask for administrator approval for that runtime.

**Linux**

Install the [Linux download tools](docs/downloads.md#linux-download-tools), then run:

```sh
python3 setup_study_guide.py
python3 ml_learning_path.py
```

MLP opens in your browser. Keep the terminal open while studying and press **Ctrl+C** to stop it. To browse first, run just the second command. If you already have course files, use `--skip-public` on setup to install Jupyter without downloading them again. See the [download guide](docs/downloads.md) to choose courses, skip videos, or use an existing archive.

![MLP in Alpine, showing the course sidebar, weekly lessons, labs, and completion checkboxes](docs/screenshots/course-map.png)

## What’s inside

- **Four course libraries.** Machine Learning Specialization, Deep Learning Specialization, MIT 6.S191, and both fast.ai courses.
- **One place to come back to.** MLP remembers your lesson and local video position. Search across courses and filter by activity type or completion.
- **Practice as you go.** Play downloaded lectures, open local notebooks in Jupyter, and check off lectures, labs, and quizzes.
- **See your study history.** The progress view shows daily activity, totals, and course completion. Progress is saved locally.
- **Five looks.** Try Eclipse for a live black hole, or choose Alpine, Paperback, Terminal or Ultraviolet. System follows your device. The appearance menu also controls motion, ambient sound and completion chimes.
- **Find your next activity.** The orange segment marks the activity Continue opens. Required activities come first, followed by unfinished optional ones.

### Eclipse

Choose **Eclipse** under **Live 3D** for a black hole behind the whole study desk. The expand button next to Search hides the interface. Press Escape or **Back to study** to return. Ambient sound is optional and pauses during lectures.

Major encounters are separated by 2½–5 minutes of animation. Between them, 13 smaller flybys play in shuffled order. Each pass varies in direction, depth, speed and spin. With ambient sound enabled, each object has a subtle tone that follows its movement and fades with distance.

In scene view, choose **Start event** to summon a flyby, a giant void jellyfish, a stellar disruption or a black hole merger. Starting an event resumes animation. The trajectories and sounds are cinematic interpretations.

![Eclipse showing a glowing accretion disk behind the lesson list](docs/screenshots/eclipse.png)

| Void jellyfish | Shuttle wreckage |
| --- | --- |
| ![A colossal luminous jellyfish crossing the disk](docs/screenshots/leviathan.jpg) | ![A tumbling engine with a broken solar wing](docs/screenshots/wreck.jpg) |
| **Tidal disruption** | **Black hole merger** |
| ![A star stretching into a stream of plasma](docs/screenshots/disruption.jpg) | ![Two black holes spiraling together](docs/screenshots/merger.jpg) |
| **Offline lecture player** | **Progress in Ultraviolet** |
| ![MIT 6.S191 lecture in MLP’s built-in video player](docs/screenshots/video-player.png) | ![Study dashboard with daily completion counts and course totals](docs/screenshots/progress-dark.png) |
| **Jupyter Notebook** | **Light and dark themes** |
| ![An MIT lab opened from MLP in Jupyter Notebook](docs/screenshots/jupyter-notebook.png) | ![Appearance menu with live and static themes, motion and sound controls](docs/screenshots/appearance.png) |

Screenshots use sample progress. [See course search](docs/screenshots/search.png).

[Report an issue](https://github.com/sickboydroid/mlp-study/issues) · [Developer notes](docs/maintenance.md)

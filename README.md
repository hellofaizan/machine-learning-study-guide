<p align="center">
  <img src="assets/guide-icon.svg" alt="" width="78" height="78">
</p>

<h1 align="center">MLP · Machine Learning Path</h1>

<p align="center">
  Pick up where you left off. Study ML with a course map, a lecture player, Jupyter labs, and progress that lives on your computer.
</p>

## Setup

Full setup installs Jupyter and downloads the course library. Allow about **35 GB** of free space. Run setup again to resume an interrupted download.

### Windows

On Windows 10 or 11, install Git and [Python 3.12 (64-bit x86)](https://www.python.org/downloads/release/python-31210/) with the Python launcher enabled. Open PowerShell and run the following.

```powershell
git clone https://github.com/sickboydroid/mlp-study.git
cd mlp-study
py -3.12 setup_study_guide.py
py -3.12 ml_learning_path.py
```

### Linux

Install Git, Python 3.12 with `venv` support, and the [Linux download tools](docs/downloads.md#linux-download-tools). Open a terminal and run the following.

```sh
git clone https://github.com/sickboydroid/mlp-study.git
cd mlp-study
python3 setup_study_guide.py
python3 ml_learning_path.py
```

After setup, run the last command from the `mlp-study` folder whenever you want to open MLP in your browser. Keep the terminal open while studying. Press **Ctrl+C** to stop MLP.

To browse before downloading the courses, skip the setup command. For an existing library or a smaller download, see the [download guide](docs/downloads.md).

## Screenshots

| Advanced Learning Algorithms | Study desk in Eclipse |
| --- | --- |
| ![Week 1 of Advanced Learning Algorithms open in the course map](docs/screenshots/course-map.png) | ![Eclipse theme with a black hole behind the study desk](docs/screenshots/eclipse.png) |
| **MIT 6.S191 lecture** | **Andrew Ng lecture** |
| ![MIT 6.S191 lecture in MLP’s built-in video player](docs/screenshots/video-player.png) | ![Andrew Ng’s Decision Boundary lecture in MLP’s built-in player](docs/screenshots/andrew-ng-video.png) |
| **Jupyter Notebook** | **Andrew Ng quiz** |
| ![Machine Learning Specialization Decision Boundary lab in Jupyter Notebook](docs/screenshots/jupyter-notebook.png) | ![Classification with Logistic Regression quiz open in the study guide](docs/screenshots/andrew-ng-quiz.png) |

Screenshots use sample progress. [See course search](docs/screenshots/search.png).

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

| Void jellyfish | Shuttle wreckage |
| --- | --- |
| ![A colossal luminous jellyfish crossing the disk](docs/screenshots/leviathan.jpg) | ![A tumbling engine with a broken solar wing](docs/screenshots/wreck.jpg) |
| **Tidal disruption** | **Black hole merger** |
| ![A star stretching into a stream of plasma](docs/screenshots/disruption.jpg) | ![Two black holes spiraling together](docs/screenshots/merger.jpg) |

[Report an issue](https://github.com/sickboydroid/mlp-study/issues) · [Developer notes](docs/maintenance.md)

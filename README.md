<p align="center">
  <img src="assets/guide-icon.svg" alt="" width="78" height="78">
</p>

<h1 align="center">MLP · Machine Learning Path</h1>

<p align="center">
  Pick up where you left off. Study ML with a course map, a lecture player, Jupyter labs, and progress that lives on your computer.
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#whats-inside">What’s inside</a> ·
  <a href="docs/downloads.md">Offline setup</a>
</p>

![MLP in Blueprint, showing the course sidebar, weekly lessons, labs, and completion checkboxes](docs/screenshots/course-map.png)

## Quick start

On Linux with Git and Python 3.11 or newer:

```sh
git clone https://github.com/sickboydroid/mlp-study.git
cd mlp-study
python3 ml_learning_path.py
```

MLP opens in your browser. You can explore the course maps and follow available online lectures right away. Press **Ctrl+C** in the terminal to stop it.

## What’s inside

- **Four course libraries.** Machine Learning Specialization, Deep Learning Specialization, MIT 6.S191, and both fast.ai courses.
- **One place to come back to.** MLP remembers your lesson and local video position. Search across courses and filter by activity type or completion.
- **Practice as you go.** Play downloaded lectures, open local notebooks in Jupyter, and check off lectures, labs, and quizzes.
- **See your study history.** The progress view shows daily activity, totals, and course completion. Progress is saved locally.
- **Four looks.** Blueprint and Paperback for light mode. Terminal and Ultraviolet for dark mode. System follows your device.

| Offline lecture player | Progress in Ultraviolet |
| --- | --- |
| ![MIT 6.S191 lecture in MLP’s built-in video player](docs/screenshots/video-player.png) | ![Study dashboard with daily completion counts and course totals](docs/screenshots/progress-dark.png) |
| **Jupyter Notebook** | **Light and dark themes** |
| ![An MIT lab opened from MLP in Jupyter Notebook](docs/screenshots/jupyter-notebook.png) | ![Appearance menu with System, two light themes, and two dark themes](docs/screenshots/appearance.png) |

Screenshots use sample progress. [See course search](docs/screenshots/search.png).

## Offline courses and Jupyter

Stop MLP with **Ctrl+C**, then run:

```sh
python3 setup_study_guide.py && python3 ml_learning_path.py
```

Full setup downloads course files and prepares the local Jupyter environment. Allow about 30 GB of disk space for the complete library. Run setup again to resume an interrupted download. The [download guide](docs/downloads.md) covers dependencies, selecting courses, skipping videos, and importing material you already have.

[Report an issue](https://github.com/sickboydroid/mlp-study/issues) · [Developer notes](docs/maintenance.md)

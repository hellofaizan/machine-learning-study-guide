# Machine Learning Study Guide

Follow a structured learning path, keep your place in lectures, and track what you’ve finished. **You can start without course files or a Coursera account.**

## Start in your terminal

On Linux with Git and Python 3.11 or newer, run:

```sh
git clone https://github.com/sickboydroid/machine-learning-study-guide.git
cd machine-learning-study-guide
python3 ml_learning_path.py
```

The guide opens in your browser. You can also open the address printed in the terminal. Browse the lesson plan and watch Machine Learning, MIT, and fast.ai lectures online right away. Press **Ctrl+C** in the terminal to stop the guide. Run `python3 ml_learning_path.py` again to reopen it.

## Optional offline courses and Jupyter

If the guide is open, stop it with **Ctrl+C**. Then run this from the same folder:

```sh
python3 setup_study_guide.py && python3 ml_learning_path.py
```

Setup downloads the Machine Learning and Deep Learning specializations, MIT 6.S191, and both fast.ai courses. It sets up Jupyter so **Open** on a local notebook works in your browser. Allow about 30 GB of disk space. The download uses `curl`, `aria2c`, `yt-dlp`, FFmpeg, and Node.js 22+ or Deno.

Run setup again to resume an interrupted download. See [download options](docs/downloads.md) to pick courses, skip videos, check coverage, or import files you already have.

## Screenshots

| Course map | Video player |
| --- | --- |
| ![Weekly lessons and course progress](docs/screenshots/course-map.png) | ![A lecture in the built-in player with playback speed and seek controls](docs/screenshots/video-player.png) |

[Progress dashboard](docs/screenshots/progress-dark.png) · [Search and filters](docs/screenshots/search.png) · [Developer notes](docs/maintenance.md)

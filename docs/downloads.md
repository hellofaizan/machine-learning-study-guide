# Download and restore course materials

Run setup from the project folder. It creates the library folders and installs Jupyter alongside MLP. Allow about 35 GB of free disk space for the full library and temporary downloads.

| Platform | Everything | Course files only |
| --- | --- | --- |
| Windows PowerShell | `py -3.12 setup_study_guide.py` | `py -3.12 download_courses.py` |
| Linux | `python3 setup_study_guide.py` | `python3 download_courses.py` |

Windows setup uses the built-in `curl.exe` and puts its own copies of aria2, FFmpeg, yt-dlp, Deno, and Graphviz in the library’s `.course-downloads/tools` folder. Keep the project in a short, writable path such as `C:\MLP` or a folder in your user directory. The Windows notebook environment uses CPU TensorFlow and PyTorch. A course lab that explicitly requires CUDA or a Linux display server needs the course’s hosted notebook or a suitable environment such as WSL2.

### Linux download tools

Use Python with its `venv` support. On mainstream 64-bit x86 and ARM distributions, MLP caches the video download tools under `.course-downloads/tools`. It reuses aria2 and a matching FFmpeg and FFprobe pair when available, and downloads pinned copies when needed. It fetches yt-dlp and Deno for streaming lectures. HTTPS downloads use Python when curl is unavailable.

On other Linux architectures, install `aria2c` for the Deep Learning videos, or install FFmpeg, yt-dlp, and Deno for streaming lectures. Graphviz is optional for fast.ai lab diagrams.

| Key | Program | Offline material |
| --- | --- | --- |
| `ml` | Andrew Ng’s Machine Learning Specialization | All three courses and 151 videos, including the optional calculus, PCA, and interview videos. Annotated slides, starter notebooks, optional labs, and their bundled data. |
| `dl` | Andrew Ng’s Deep Learning Specialization | All five courses and 197 lectures, plus the archive’s captions and transcripts. Exercises, datasets, and annotated slides. |
| `mit` | MIT 6.S191, 2026 | Nine lectures, nine slide decks, and labs. |
| `fast` | fast.ai Practical Deep Learning for Coders | Parts 1 and 2 with 26 videos, including the ethics lecture. Course notebooks and the fast.ai book notebooks. |

Machine Learning lectures come from DeepLearning.AI and Stanford Online. MIT and fast.ai lectures come from their official channels. Deep Learning lectures come from a pinned BitTorrent archive. The Deep Learning torrent needs reachable peers. Run the same command after an interruption. It reuses partial transfers in `.course-downloads`, skips completed videos and lab files, and preserves existing study files.

| Option | What it does |
| --- | --- |
| `--verify` | Report the local lecture and notebook counts without using the network. |
| `--skip-videos` | Download exercises, data, and slides only. |
| `--only dl fast` | Download or verify the named programs only. Use any of `ml`, `dl`, `mit`, and `fast`. |
| `--root /path/to/library` | Save the library and download cache somewhere else. |
| `--skip-public` | Use only local files or explicitly supplied archives. |

A normal download exits successfully when the selected programs meet the guide’s offline coverage check. Transfer errors return status 1 and incomplete coverage returns status 2. The check counts local videos and notebooks. Some Coursera readings, quizzes, captions, and grading features are available through the enrolled course or your own export.

## Set up Jupyter with your existing library

Run `py -3.12 setup_study_guide.py --skip-public` on Windows or `python3 setup_study_guide.py --skip-public` on Linux. MLP sets up Jupyter and uses the course files you already have.

## Import your own archives

If you already have course folders or ZIP and tar archives, you can restore them in the same run. Each archive may have an enclosing folder.

| Key | Target folder | Archive layout inside the enclosing folder |
| --- | --- | --- |
| `ml` | `Machine Learning Specialization` | `1. machine-learning` and the other numbered course folders, plus `exercise` |
| `dl` | `Deep Learning Specialization` | All five numbered course folders with their `lectures` and `slides`, plus `exercise` |
| `mit` | `MIT 6.S191 - Introduction to Deep Learning` | `lectures`, `slides`, and `exercise` |
| `fast` | `fast.ai - Practical Deep Learning for Coders` | `lectures/Part 1`, `lectures/Part 2`, and `exercise` |

Name the archives by their keys, such as `ml.zip` and `dl.tar.gz`, and put them in one folder. On Windows, pass the archive folder as a quoted PowerShell path.

```sh
python3 -B setup_study_guide.py --archives-dir "$HOME/Downloads/course-archives"
```

In PowerShell, run `py -3.12 setup_study_guide.py --archives-dir "$HOME/Downloads/course-archives"`.

Preserve original filenames and include the data and helper files used by each notebook. Use two-digit lecture prefixes for MIT and fast.ai, such as `01 - Lecture title.mp4`. For the Machine Learning Specialization, the guide uses the exact relative names in [the local catalog](../catalog/ml-specialization.json). Deep Learning Specialization week folders use the original `01_`, `02_`, and subsequent prefixes inside each course’s `lectures` folder.

```sh
python3 -B download_courses.py --root "$HOME/Learn/Plan" --skip-public \
  --archive "ml=$HOME/Downloads/ml-course.zip" \
  --archive "dl=$HOME/Downloads/deep-learning.tar.gz"

python3 -B download_courses.py --root "$HOME/Learn/Plan" --verify
```

For a direct HTTPS archive, provide its SHA-256 as `--sha256 dl=<64 hexadecimal characters>` alongside `--archive dl=<URL>`. Run `sha256sum /path/to/archive` on the trusted original if you host it yourself. Leave enough space for the transfer and extracted files. Failed archive validation leaves the destination untouched. A run of `--verify` checks offline lecture coverage and notebook presence for all four programs and exits with status 2 when a library is partial.

Course sites and sources

- [MIT 6.S191 lectures and slides](https://introtodeeplearning.com/) and [MIT lab materials](https://github.com/MITDeepLearning/introtodeeplearning)
- [fast.ai Part 1](https://github.com/fastai/course22), [Part 2](https://github.com/fastai/course22p2), and [book notebooks](https://github.com/fastai/fastbook)
- [Machine Learning Specialization and annotated slides](https://www.deeplearning.ai/specializations/machine-learning#course-slides), [official Course 1 playlist](https://www.youtube.com/playlist?list=PLkDaE6sCZn6FNC6YRfRQc_FbeQrF8BwGI), and [starter exercises](https://github.com/karkir0003/ML-Specialization-Coursera)
- [Deep Learning Specialization](https://www.deeplearning.ai/specializations/deep-learning/) and [starter exercises with dataset links](https://github.com/karkir0003/Deep-Learning-Specialization-Coursera)
- [Pinned video and data sources](../catalog/course-sources.json)

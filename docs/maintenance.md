# Maintaining the study guide

## Code map

| File | Responsibility |
| --- | --- |
| `ml_learning_path.py` | Course catalog, registered file index, loopback HTTP routes, and server lifecycle |
| `guide_platform.py` | Cross-platform file locks, paths, and virtual environment executables |
| `guide_support.py` | Original course identifiers, shared database schema, and Linux desktop dispatch |
| `guide_progress.py` | Dated completion history and the current streak |
| `guide_notebooks.py` | Loopback Jupyter Notebook startup, file URLs, and shutdown |
| `catalog/ml-specialization.json` | Local path and lesson index for the original ML specialization |
| `ml_learning_path.html` | Page shell, accessible controls, and icon symbols |
| `assets/guide.js` | Navigation, filters, progress view, player, and study position |
| `assets/completion-chart.js` | Date ranges, monthly aggregation, and the completion chart |
| `assets/sky.js` | Eclipse event timeline, Canvas fallback, and synthesized sound |
| `assets/fleet.js` | On-demand Three.js flyby models and moving parts |
| `assets/drifters.js` | Perspective pass for orbital rubble, wreckage and the void jellyfish |
| `assets/eclipse.js` | Three.js scene, lensing shader and particle system |
| `assets/guide.css` | Layout, typography, course meters, and responsive styles |
| `download_courses.py` | Pinned public downloads, resumable cache, validated archive import, and offline coverage |
| `setup_study_guide.py` | Isolated notebook environment and course setup |

Plyr and the Adwaita Sans variable font are bundled with their licenses under `assets/plyr` and `assets/fonts`. The Markdown viewer uses the packages in `assets/markdown/package-lock.json`. From its folder, run `npm ci` and `npm run build` to regenerate the checked-in renderer. Browser dependencies are local.

Eclipse loads Three.js only when selected. The files in `assets/three` come from the `three@0.180.0` npm package. To update, copy `build/three.core.min.js`, `build/three.module.min.js` and the package license together. Check both WebGL 2 rendering and the 2D fallback.

The app serves allowlisted UI assets and registered course files. A registered Markdown file can also resolve related files within its course directory. The viewer sanitizes HTML before rendering it.

## State and routes

The combined guide and the original ML guide share `${XDG_STATE_HOME:-~/.local/state}/ml-course-map/progress.sqlite3`. Completion IDs in the original guide are derived from the week ID, item kind, and title. Changing those fields in the JSON changes what an existing checkmark maps to. The guide stores visited files and video positions separately, using identifiers derived from paths relative to each program. On Windows, the default progress database is `%LOCALAPPDATA%/ml-course-map/progress.sqlite3`. Moving the library to another absolute root changes the database namespace.

The browser gets the catalog and stored flags from `GET library`. On launch, an existing server is checked before building a new catalog. A cold launch builds the lesson tree first. The exercise tree indexes once, on the first exercise browse or file search. `GET exercises` lists roots, `GET exercises/index` lists searchable files, and `GET exercises/<id>` lists a folder. The source catalog registers IDs before the deferred index adds exercise files.

`GET coverage` reports the lecture and notebook counts shown by the installer’s verification command.

`GET activity` returns dated completion counts and a streak derived from those dates. `POST theme/<mode>` stores the theme in the guide’s SQLite database. Save and open actions require the server’s local origin and startup token.

`POST open/<id>` routes registered notebooks to the guide's Jupyter Notebook process. The process starts on the first open, reuses its token-protected loopback address, and exits with the guide. The setup command installs the environment alongside the checkout.

## Verification

- Run `node --test test_eclipse.cjs` to check flyby sequencing, timing and audio envelopes.
- Run the Python suite and `node --check` on changed browser scripts.
- Test with an isolated `XDG_STATE_HOME` and `XDG_RUNTIME_DIR` so test checkmarks and activity cannot affect your own data.
- From a browser, check filtering across more than one course and subsection. Open a lesson, seek, close it, stop the server, and confirm that playback, visited color, and the lesson scroll position survive the restart.
- Mark an item complete with **Hide completed** enabled and confirm the next unfinished item remains reachable. Verify the item appears in the overall total, completion chart, and course total, then undo it.
- Open a notebook from a lesson and another from the exercise library. Confirm both tabs use the same Jupyter server and that the Python kernel can import the course packages.
- Open and close **Data & server** from a lesson and confirm the dialog leaves the current route and scroll position in place.
- Check the sidebar at narrow and wide widths, including the collapsed program state and visible course progress. Use reduced-motion mode to check the static player fallback.
- After changing download sources, use a fresh destination for a real download and run it twice. Check that the second run preserves existing files and that a wrong checksum or malformed archive fails before publishing files.

Keep the library folders outside Git tracking. They hold downloaded resources and personal work. Place implementation notes here whenever a change alters the catalog format or storage model.

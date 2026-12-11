# Maintaining the study guide

## Code map

| File | Responsibility |
| --- | --- |
| `ml_learning_path.py` | Course catalog, registered file index, loopback HTTP routes, desktop entry, and server lifecycle |
| `guide_support.py` | Original course identifiers, shared database schema, and Linux desktop dispatch |
| `guide_activity.py` | Idempotent activity writes and daily or per-course aggregates |
| `catalog/ml-specialization.json` | Local path and lesson index for the original ML specialization |
| `ml_learning_path.html` | Page shell, accessible controls, and icon symbols |
| `assets/guide.js` | Navigation, filters, progress view, player, and study position |
| `assets/activity.js` | Focus, idle detection, and elapsed-time reporting |
| `assets/guide.css` | Layout, typography, course meters, and responsive styles |
| `download_courses.py` | Pinned public downloads, resumable cache, validated archive import, and offline coverage |

Plyr is bundled under `assets/plyr` with its license. The Markdown viewer uses the packages in `assets/markdown/package-lock.json`. From its folder, run `npm ci` and `npm run build` to regenerate the checked-in renderer. Browser dependencies are local.

The app serves allowlisted UI assets and registered course files. A registered Markdown file can also resolve related files within its course directory. The viewer sanitizes HTML before rendering it.

## State and routes

The combined guide and the original ML guide share `${XDG_STATE_HOME:-~/.local/state}/ml-course-map/progress.sqlite3`. Completion IDs in the original guide are derived from the week ID, item kind, and title. Changing those fields in the JSON changes what an existing checkmark maps to. The guide stores visited files and video positions separately, using identifiers derived from paths relative to each program. Moving the library to another absolute root changes the database namespace.

The browser gets the catalog and stored flags from `GET library`. On launch, an existing server is checked before building a new catalog. A cold launch builds the lesson tree first. The exercise tree indexes once, on the first exercise browse or file search. `GET exercises` lists roots, `GET exercises/index` lists searchable files, and `GET exercises/<id>` lists a folder. The source catalog registers IDs before the deferred index adds exercise files.

`POST saved/<item>/add` and `POST saved/<item>/remove` update a bookmark for the current library. Each operation can be retried safely. `GET coverage` reports the lecture and notebook counts shown by the installer’s verification command.

`GET activity` returns recent daily activity, older active dates, and per-course totals. `POST activity` uses cumulative counters per tab, date, and course, so retrying a request does not double-count time. `POST theme/<mode>` stores the theme in the guide’s SQLite database. Save and open actions require the server’s local origin and startup token.

## Verification

- Run the Python suite and `node --check assets/guide.js` plus `node --check assets/activity.js`.
- Test with an isolated `XDG_STATE_HOME` and `XDG_RUNTIME_DIR` so test checkmarks and activity cannot affect your own data.
- From a browser, check filtering across more than one course and subsection. Open a lesson, seek, close it, stop the server, and confirm that playback, visited color, and the lesson scroll position survive the restart.
- Bookmark a lesson, reload, and follow the bookmark from the section above the lessons. Mark an item complete with **Hide completed** enabled and confirm the next unfinished item remains reachable.
- Open and close **Data & server** from a lesson and confirm the dialog leaves the current route and scroll position in place.
- Check the sidebar at narrow and wide widths, including the collapsed program state and visible course progress. Use reduced-motion mode to check the static player fallback.
- After changing download sources, use a fresh destination for a real download and run it twice. Check that the second run preserves existing files and that a wrong checksum or malformed archive fails before publishing files.

Keep the library folders outside Git tracking. They hold downloaded resources and personal work. Place implementation notes here whenever a change alters the catalog format or storage model.

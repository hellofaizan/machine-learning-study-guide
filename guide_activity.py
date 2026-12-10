"""Persist local study activity and summarize it for the progress dashboard."""
from collections import Counter
from datetime import date, timedelta
import re

from guide_support import progress_store


def activity_schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS guide_activity (
        guide_root TEXT NOT NULL, session TEXT NOT NULL, course TEXT NOT NULL,
        study_day TEXT NOT NULL, reading INTEGER NOT NULL, video INTEGER NOT NULL,
        PRIMARY KEY (guide_root, session, course, study_day)
    )""")


def record_activity(library, data, today=None):
    today = today or date.today()
    if not isinstance(data, dict):
        raise ValueError("Invalid study activity")
    session, course, day = (data.get(key) for key in ("session", "course", "day"))
    reading, video = data.get("reading"), data.get("video")
    if (not isinstance(session, str) or not re.fullmatch(r"[a-f0-9]{32}", session)
            or not isinstance(course, str) or course not in library.course_ids
            or day not in (today.isoformat(), (today - timedelta(days=1)).isoformat())
            or type(reading) is not int or type(video) is not int
            or min(reading, video) < 0 or not 0 < reading + video <= 86400):
        raise ValueError("Invalid study activity")
    with progress_store() as db:
        activity_schema(db)
        # Cumulative tab totals make retries and out-of-order responses idempotent.
        db.execute("""INSERT INTO guide_activity VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT (guide_root, session, course, study_day) DO UPDATE SET
            reading = max(reading, excluded.reading), video = max(video, excluded.video)""",
                   (str(library.root), session, course, day, reading, video))


def dashboard(library, today=None):
    today = today or date.today()
    with progress_store() as db:
        activity_schema(db)
        rows = db.execute("""SELECT study_day, course, sum(reading), sum(video)
            FROM guide_activity WHERE guide_root = ? GROUP BY study_day, course""", (str(library.root),)).fetchall()
        roots = sorted({root for root, _ in library.keys.values()})
        completions = db.execute(
            f"SELECT * FROM completion_days WHERE course_root IN ({','.join('?' for _ in roots)})", roots
        ).fetchall() if roots else []

    tracked_steps = set(library.keys.values())
    completed_by_day = Counter(day for root, step, day in completions if (root, step) in tracked_steps)
    time_by_day = Counter()
    time_by_course = Counter()
    reading = video = 0
    for day, course, reading_seconds, video_seconds in rows:
        seconds = reading_seconds + video_seconds
        time_by_day[day] += seconds
        time_by_course[course] += seconds
        reading += reading_seconds
        video += video_seconds
    active_days = sorted(set(time_by_day) | set(completed_by_day))
    current = longest = run = 0
    previous = None
    for day in active_days:
        try:
            day = date.fromisoformat(day)
        except (ValueError, TypeError):
            continue
        run = run + 1 if previous and day - previous == timedelta(days=1) else 1
        longest = max(longest, run)
        if day in (today, today - timedelta(days=1)):
            current = run
        previous = day
    days = []
    for offset in reversed(range(30)):
        day = (today - timedelta(days=offset)).isoformat()
        days.append(dict(day=day, seconds=time_by_day[day], completed=completed_by_day[day]))
    history = [dict(day=day, seconds=time_by_day[day], completed=completed_by_day[day])
               for day in active_days if day < days[0]["day"]]
    return dict(reading=reading, video=video, days=days, byCourse=dict(time_by_course),
                history=history, currentStreak=current, longestStreak=longest, activeDays=len(active_days))

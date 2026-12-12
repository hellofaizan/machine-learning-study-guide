"""Read dated completions for the courses in the current library."""
from collections import Counter
from datetime import date, timedelta

from guide_support import progress_store


def completion_history(library, today=None):
    today = today or date.today()
    tracked_steps = set(library.keys.values())
    roots = sorted({root for root, _ in tracked_steps})
    completions = Counter()
    if roots:
        placeholders = ",".join("?" for _ in roots)
        with progress_store() as db:
            rows = db.execute(f"SELECT course_root, item_id, study_day FROM completion_days "
                              f"WHERE course_root IN ({placeholders})", roots)
            for root, item, stored_day in rows:
                if (root, item) not in tracked_steps:
                    continue
                try:
                    day = date.fromisoformat(stored_day)
                except (ValueError, TypeError):
                    continue
                if day <= today:
                    completions[day] += 1

    one_day = timedelta(days=1)
    end = today if today in completions else today - one_day
    streak = 0
    while end in completions:
        streak += 1
        end -= one_day

    start = today - timedelta(days=29)
    return {
        "currentStreak": streak,
        "completedToday": completions[today],
        "history": [{"day": day.isoformat(), "completed": count}
                    for day, count in sorted(completions.items()) if day < start],
        "days": [{"day": day.isoformat(), "completed": completions[day]}
                 for day in (start + offset * one_day for offset in range(30))],
    }

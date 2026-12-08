from collections.abc import Iterable
from datetime import datetime, timedelta


def snapDateTime(minimum: datetime, snap_minutes: Iterable[int]) -> datetime:
    """Return the next configured minute mark at or after ``minimum``."""
    marks = sorted(set(snap_minutes))
    if not marks:
        raise ValueError('snap_minutes must contain at least one minute mark')
    if any(isinstance(mark, bool) or not isinstance(mark, int) or not 0 <= mark < 60 for mark in marks):
        raise ValueError('snap minute marks must be integers from 0 to 59')

    hour = minimum.replace(minute=0, second=0, microsecond=0)
    for mark in marks:
        candidate = hour.replace(minute=mark)
        if candidate >= minimum:
            return candidate

    return (hour + timedelta(hours=1)).replace(minute=marks[0])


def snapSchedule(minimumMinutes: int = 30, snapMinutes: Iterable[int] = (0, 30)) -> dict:
    """Calculate a schedule after a minimum delay, rounded to configured minute marks."""
    now = datetime.now()
    minimum = now + timedelta(minutes=minimumMinutes)
    scheduled = snapDateTime(minimum, snapMinutes)
    return {
        'now': now,
        'minimum': minimum,
        'scheduled': scheduled,
        'formatted': scheduled.strftime('%I:%M %p'),
    }

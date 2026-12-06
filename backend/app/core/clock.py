"""Injectable clocks.

`DemoClock` anchors date reasoning (reminder dates, relative phrases) to a fixed demo
moment so behaviour is reproducible. Wall-clock time is used for approval expiry and
event timestamps.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Protocol


class Clock(Protocol):
    def now(self) -> datetime: ...


class DemoClock:
    def __init__(self, fixed_now: datetime):
        if fixed_now.tzinfo is None:
            raise ValueError("DemoClock requires a timezone-aware datetime")
        self._now = fixed_now

    def now(self) -> datetime:
        return self._now


class SystemClock:
    def __init__(self, tz=timezone.utc):
        self._tz = tz

    def now(self) -> datetime:
        return datetime.now(self._tz)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)

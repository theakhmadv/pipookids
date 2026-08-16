"""What day it is, for a kindergarten in Uzbekistan.

The servers run on UTC and the kindergartens do not. `date.today()` therefore
answers a question nobody asked: between midnight and 05:00 local time it
still reports yesterday, because UTC has not caught up yet. Anything built on
it — a default date window, a "today only" rule, a daily total — silently
shifts by a day inside that window.

The rule has to be the same everywhere or the parts disagree with each other:
the teacher marks attendance under one definition of today and the screen
listing it uses another. So the timezone lives here, once, and every caller
asks this module rather than the clock.
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

TASHKENT_TZ = ZoneInfo("Asia/Tashkent")


def today() -> date:
    """Today in Tashkent — never the server's own date."""
    return datetime.now(TASHKENT_TZ).date()


def now() -> datetime:
    """The current moment in Tashkent, timezone attached."""
    return datetime.now(TASHKENT_TZ)

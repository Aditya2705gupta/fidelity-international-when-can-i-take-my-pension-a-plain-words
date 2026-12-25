"""When a UK SIPP customer can first take money: the rule the plain words screen states.

The general UK rule (not from RESEARCH.md, and a compliance team must confirm the wording): the normal minimum
pension age is 55 and rises to 57 on 6 April 2028. A protected pension age keeps 55. People born 7 April 1971 to
5 April 1973 reach 55 before the change but 57 after it, so their window at 55 closes on 5 April 2028.
"""
from datetime import date, timedelta

CHANGE = date(2028, 4, 6)
SEGMENTS = ["now", "window", "rises_57", "protected"]


def birthday(dob: date, years: int) -> date:
    try:
        return dob.replace(year=dob.year + years)
    except ValueError:  # born 29 February: the birthday counts as 1 March in a non-leap year
        return date(dob.year + years, 3, 1)


def rule(dob: date, protected: bool, today: date) -> tuple[str, date, date | None]:
    """-> (segment, first date money can be taken, date the age-55 window closes or None)."""
    at55, at57 = birthday(dob, 55), birthday(dob, 57)
    if protected or at57 <= CHANGE:  # a protected age, or 57 by the change anyway: 55 applies
        start, waiting = at55, "protected" if protected else "waiting_55"  # waiting_55 can't happen after 2026
    elif at55 < CHANGE and today < CHANGE:
        return "window", at55, CHANGE - timedelta(days=1)
    else:
        start, waiting = at57, "rises_57"
    return ("now" if start <= today else waiting), start, None


def time_left(start: date, today: date) -> tuple[int, int]:
    """Whole years and months from today to start (0, 0 if start has passed)."""
    if start <= today:
        return 0, 0
    months = (start.year - today.year) * 12 + start.month - today.month - (start.day < today.day)
    return divmod(months, 12)

"""Exchange-local session dates and UTC cutoffs for the project's US share universe."""
from functools import lru_cache

import pandas as pd
import pandas_market_calendars as mcal

NYSE = {"CRM", "IBM", "ORCL"}


@lru_cache(maxsize=2)
def calendar(name):
    return mcal.get_calendar(name)


def exchange(symbol):
    return "NYSE" if symbol.upper() in NYSE else "NASDAQ"


def next_sessions(symbol, origin, count):
    day = pd.Timestamp(origin).normalize().tz_localize(None)
    days = calendar(exchange(symbol)).valid_days(
        day + pd.Timedelta(days=1), day + pd.Timedelta(days=count * 3 + 16)
    )
    if len(days) < count:
        raise ValueError("Insufficient calendar coverage")
    return days[:count].tz_localize(None)


def issue_window(symbol, origin):
    day = pd.Timestamp(origin)
    schedule = calendar(exchange(symbol)).schedule(day, day + pd.Timedelta(days=15))
    if schedule.empty or schedule.index[0] != day:
        raise ValueError("Origin is not an exchange session")
    return schedule.iloc[0].market_close, schedule.index[1].date().isoformat(), schedule.iloc[1].market_open

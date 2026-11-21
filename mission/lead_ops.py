"""Internal lead service targets. Weekdays only; excludes no local public holidays.

This is a planning target, not a promise to contact the visitor by a certain date.
"""
from datetime import date, timedelta


TARGET_DAYS = {"partnership": 1, "volunteer": 2, "contact": 2}


def follow_up_target(received_on: date, kind: str) -> date:
    if kind not in TARGET_DAYS:
        raise ValueError("Unknown enquiry kind")
    day = received_on
    remaining = TARGET_DAYS[kind]
    while remaining:
        day += timedelta(days=1)
        if day.weekday() < 5:
            remaining -= 1
    return day

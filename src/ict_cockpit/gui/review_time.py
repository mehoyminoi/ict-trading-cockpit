"""Display-only New York formatting; never guess the zone of legacy timestamps."""
from datetime import datetime
from zoneinfo import ZoneInfo


def review_time(value: str) -> str:
    if not value or value == "Not recorded":
        return "Not recorded"
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if moment.tzinfo is None or moment.utcoffset() is None:
            return f"{value} (timezone unspecified; not converted)"
        local = moment.astimezone(ZoneInfo("America/New_York"))
        return local.strftime("%Y-%m-%d %H:%M:%S %Z") + " (America/New_York)"
    except (ValueError, TypeError, OverflowError):
        return f"{value} (unrecognized timestamp; not converted)"

import pytest
from ict_cockpit.gui.review_time import review_time


@pytest.mark.parametrize("raw, expected", [
    ("2026-12-10T11:30:46-07:00", "2026-12-10 13:30:46 EST (America/New_York)"),
    ("2026-10-09T09:15:00-04:00", "2026-10-09 09:15:00 EDT (America/New_York)"),
    ("2024-03-10T06:59:00Z", "2024-03-10 01:59:00 EST (America/New_York)"),
    ("2024-03-10T07:00:00Z", "2024-03-10 03:00:00 EDT (America/New_York)"),
    ("2024-11-03T05:30:00Z", "2024-11-03 01:30:00 EDT (America/New_York)"),
    ("2024-11-03T06:30:00Z", "2024-11-03 01:30:00 EST (America/New_York)"),
    ("2026-12-11T00:30:00Z", "2026-12-10 19:30:00 EST (America/New_York)"),
    ("", "Not recorded"),
    ("Not recorded", "Not recorded"),
    ("2026-12-10T11:30:46", "2026-12-10T11:30:46 (timezone unspecified; not converted)"),
    ("invalid", "invalid (unrecognized timestamp; not converted)"),
])
def test_review_time_display(raw, expected):
    assert review_time(raw) == expected

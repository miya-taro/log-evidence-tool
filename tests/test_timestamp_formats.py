"""
対応想定の時刻表記を網羅的に検証する（SSH 不要）。
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from time_extractor import TimeExtractor

START = datetime(2026, 5, 21, 19, 0, 0)
END = datetime(2026, 5, 21, 19, 30, 0)


@pytest.mark.parametrize(
    "fmt,line,expect_matched",
    [
        ("%Y-%m-%d %H:%M:%S", "2026-05-21 19:10:00 INFO\n", True),
        ("%Y-%m-%d %H:%M:%S", "2026-05-21 18:59:59 INFO\n", False),
        ("%Y/%m/%d %H:%M:%S", "2026/05/21 19:10:00 WARN\n", True),
        ("%Y-%m-%d %H:%M:%S.%f", "2026-05-21 19:10:00.123456 INFO\n", True),
        ("%Y-%m-%d %H:%M:%S,%f", "2026-05-21 19:10:00,123 INFO\n", True),
        ("%Y-%m-%dT%H:%M:%S", "2026-05-21T19:10:00 INFO\n", True),
        ("%d/%b/%Y:%H:%M:%S", "21/May/2026:19:10:00 access\n", True),
        ("%d-%b-%Y %H:%M:%S", "21-May-2026 19:10:00 INFO\n", True),
        ("%d-%b-%Y %H:%M:%S", "21-AUG-2026 19:10:00 INFO\n", False),  # 8月は範囲外
        ("%b %d %H:%M:%S", "May 21 19:10:00 syslog\n", True),
        ("%I:%M:%S %p %b %d", "07:10:00 PM May 21\n", True),
    ],
)
def test_format_parse_and_range(fmt: str, line: str, expect_matched: bool):
    ext = TimeExtractor(fmt, START, END)
    matched, parseable = ext.filter(line)
    assert parseable is True
    assert matched is expect_matched


@pytest.mark.parametrize(
    "fmt,line",
    [
        ("%Y-%m-%d %H:%M:%S", "no timestamp here\n"),
        ("%b %d %H:%M:%S", "2026-05-21 19:10:00 wrong format\n"),
    ],
)
def test_unparseable(fmt: str, line: str):
    ext = TimeExtractor(fmt, START, END)
    matched, parseable = ext.filter(line)
    assert matched is False
    assert parseable is False


def test_multiple_formats_first_match_wins():
    ext = TimeExtractor(
        ["%Y-%m-%d %H:%M:%S", "%b %d %H:%M:%S"],
        START,
        END,
    )
    matched, _ = ext.filter("May 21 19:10:00 syslog\n")
    assert matched is True
    matched, _ = ext.filter("2026-05-21 19:10:00 app\n")
    assert matched is True


def test_year_completion_at_year_boundary():
    """年跨ぎ試験: 12/31 23:00 〜 1/1 01:00、ログは Dec 31 / Jan 1"""
    start = datetime(2025, 12, 31, 23, 0, 0)
    end = datetime(2026, 1, 1, 1, 0, 0)
    ext = TimeExtractor("%b %d %H:%M:%S", start, end)
    matched, parseable = ext.filter("Dec 31 23:30:00 event\n")
    assert parseable and matched
    matched, parseable = ext.filter("Jan 1 00:30:00 event\n")
    assert parseable and matched

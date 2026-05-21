"""
time_extractor.py / time_range.py / config.py の単体テスト。
ローカルのサンプルログを使用し、SSH接続なしで実行できる。
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from time_extractor import TimeExtractor
from time_range import apply_buffer
from config import load_config


SAMPLE_LOG = Path(__file__).parent / "sample_logs" / "app.log"
SAMPLE_LOG_SLASH = Path(__file__).parent / "sample_logs" / "system.log"
SAMPLE_SYSLOG = Path(__file__).parent / "sample_logs" / "syslog.log"
SETTINGS_SAMPLE = Path(__file__).parent.parent / "config" / "settings.sample.yaml"

FMT_HYPHEN = "%Y-%m-%d %H:%M:%S"
FMT_SLASH = "%Y/%m/%d %H:%M:%S"
FMT_SYSLOG = "%b %d %H:%M:%S"

START = datetime(2026, 5, 21, 19, 0, 0)
END = datetime(2026, 5, 21, 19, 30, 0)


class TestTimeExtractor:
    def test_within_range_returns_matched(self):
        ext = TimeExtractor(FMT_HYPHEN, START, END)
        matched, parseable = ext.filter("2026-05-21 19:15:00 DEBUG inside range\n")
        assert matched is True
        assert parseable is True

    def test_before_range_returns_not_matched(self):
        ext = TimeExtractor(FMT_HYPHEN, START, END)
        matched, parseable = ext.filter("2026-05-21 18:59:59 INFO  before range\n")
        assert matched is False
        assert parseable is True

    def test_after_range_returns_not_matched(self):
        ext = TimeExtractor(FMT_HYPHEN, START, END)
        matched, parseable = ext.filter("2026-05-21 19:30:01 ERROR after range\n")
        assert matched is False
        assert parseable is True

    def test_start_boundary_included(self):
        ext = TimeExtractor(FMT_HYPHEN, START, END)
        matched, _ = ext.filter("2026-05-21 19:00:00 INFO  range start boundary\n")
        assert matched is True

    def test_end_boundary_included(self):
        ext = TimeExtractor(FMT_HYPHEN, START, END)
        matched, _ = ext.filter("2026-05-21 19:30:00 INFO  range end boundary\n")
        assert matched is True

    def test_unparseable_line_returns_false_false(self):
        ext = TimeExtractor(FMT_HYPHEN, START, END)
        matched, parseable = ext.filter("this line has no timestamp and should be unparsed\n")
        assert matched is False
        assert parseable is False

    def test_slash_format(self):
        ext = TimeExtractor(FMT_SLASH, START, END)
        matched, parseable = ext.filter("2026/05/21 19:10:00 service running\n")
        assert matched is True
        assert parseable is True

    def test_empty_line_is_unparseable(self):
        ext = TimeExtractor(FMT_HYPHEN, START, END)
        matched, parseable = ext.filter("")
        assert matched is False
        assert parseable is False

    def test_multiple_formats(self):
        ext = TimeExtractor([FMT_HYPHEN, FMT_SYSLOG], START, END)
        matched, _ = ext.filter("2026-05-21 19:10:00 INFO numeric\n")
        assert matched is True
        matched, _ = ext.filter("May 21 19:10:00 INFO syslog\n")
        assert matched is True

    def test_syslog_year_completion(self):
        ext = TimeExtractor(FMT_SYSLOG, START, END)
        matched, parseable = ext.filter("May 21 19:15:00 DEBUG inside syslog\n")
        assert matched is True
        assert parseable is True

    def test_aug_month_abbreviation(self):
        ext = TimeExtractor("%d-%b-%Y %H:%M:%S", START, END)
        # August is outside May range → parseable but not matched
        matched, parseable = ext.filter("21-AUG-2026 19:00:00 INFO\n")
        assert matched is False
        assert parseable is True


class TestTimeRange:
    def test_apply_buffer_zero(self):
        start, end = apply_buffer(START, END, 0)
        assert start == START
        assert end == END

    def test_apply_buffer_expands_range(self):
        start, end = apply_buffer(START, END, 60)
        assert start == datetime(2026, 5, 21, 18, 59, 0)
        assert end == datetime(2026, 5, 21, 19, 31, 0)


class TestConfig:
    def test_load_settings_sample(self):
        config = load_config(str(SETTINGS_SAMPLE))
        assert len(config.hosts) == 1
        assert config.hosts[0].name == "host01"
        assert len(config.logs) == 2
        assert config.logs[0].timestamp_formats == ["%Y-%m-%d %H:%M:%S"]
        assert config.logs[1].timestamp_formats == ["%Y/%m/%d %H:%M:%S"]
        assert config.time.buffer_seconds == 60

    def test_rejects_deprecated_host_key(self, tmp_path):
        bad = tmp_path / "bad.yaml"
        bad.write_text(
            "host:\n  address: 1.2.3.4\n  user: u\n  key: k\n"
            "logs:\n  - remote_path: /a\n    timestamp_format: '%Y'\n"
            "output:\n  root: /tmp\n",
            encoding="utf-8",
        )
        with pytest.raises(ValueError, match="host は廃止"):
            load_config(str(bad))


class TestFileProcessing:
    def _count_results(self, log_path: Path, formats: str | list[str]):
        ext = TimeExtractor(formats, START, END)
        matched = 0
        unparsed = 0
        total = 0
        for line in log_path.read_text(encoding="utf-8").splitlines(keepends=True):
            total += 1
            m, p = ext.filter(line)
            if m:
                matched += 1
            elif not p:
                unparsed += 1
        return total, matched, unparsed

    def test_app_log_extraction(self):
        total, matched, unparsed = self._count_results(SAMPLE_LOG, FMT_HYPHEN)
        assert matched == 5
        assert unparsed == 1
        assert total == 9

    def test_system_log_extraction(self):
        total, matched, unparsed = self._count_results(SAMPLE_LOG_SLASH, FMT_SLASH)
        assert matched == 3
        assert unparsed == 1
        assert total == 6

    def test_syslog_extraction_with_year_completion(self):
        total, matched, unparsed = self._count_results(SAMPLE_SYSLOG, FMT_SYSLOG)
        assert matched == 3
        assert unparsed == 0
        assert total == 5

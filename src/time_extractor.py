from __future__ import annotations

import re
from datetime import datetime
from typing import List, Optional, Tuple, Union


class TimeExtractor:
    """
    ログ行の先頭付近から時刻を解析し、指定時間範囲に含まれるかを判定する。

    複数の timestamp_format を指定可能。各行は先頭から順に試行し、
    最初にパースできた形式を採用する。
    年なし形式（%Y を含まない）は試験範囲から年を補完する。
    """

    _SCAN_LIMIT = 40

    def __init__(
        self,
        timestamp_formats: Union[str, List[str]],
        start_time: datetime,
        end_time: datetime,
    ) -> None:
        if isinstance(timestamp_formats, str):
            formats = [timestamp_formats]
        else:
            formats = list(timestamp_formats)

        if not formats:
            raise ValueError("timestamp_formats は 1 件以上必要です")

        self._start = start_time
        self._end = end_time
        self._parsers: List[tuple[str, re.Pattern[str]]] = [
            (fmt, _build_search_pattern(fmt)) for fmt in formats
        ]

    def filter(self, line: str) -> Tuple[bool, bool]:
        ts = self._parse_timestamp(line)
        if ts is None:
            return False, False
        return self._start <= ts <= self._end, True

    def _parse_timestamp(self, line: str) -> Optional[datetime]:
        max_scan = self._SCAN_LIMIT + max(len(fmt) for fmt, _ in self._parsers)
        scan_target = line[:max_scan]

        for fmt, pattern in self._parsers:
            match = pattern.search(scan_target)
            if match is None:
                continue
            try:
                dt = datetime.strptime(match.group(0), fmt)
            except ValueError:
                continue
            return _apply_year_if_needed(dt, fmt, self._start, self._end)

        return None


def _apply_year_if_needed(
    dt: datetime,
    fmt: str,
    start: datetime,
    end: datetime,
) -> datetime:
    """年なし形式の場合、試験範囲に収まる年を補完する。"""
    if "%Y" in fmt or "%y" in fmt:
        return dt

    candidates = []
    for year in {start.year, end.year}:
        try:
            candidates.append(dt.replace(year=year))
        except ValueError:
            continue

    if not candidates:
        return dt.replace(year=start.year)

    for candidate in candidates:
        if start <= candidate <= end:
            return candidate

    return min(candidates, key=lambda c: abs((c - start).total_seconds()))


def _build_search_pattern(fmt: str) -> re.Pattern[str]:
    _DIRECTIVE_MAP = {
        "%Y": r"\d{4}",
        "%y": r"\d{2}",
        "%m": r"\d{1,2}",
        "%d": r"\d{1,2}",
        "%H": r"\d{1,2}",
        "%M": r"\d{2}",
        "%S": r"\d{2}",
        "%b": r"[A-Za-z]{3}",
        "%B": r"[A-Za-z]+",
        "%I": r"\d{1,2}",
        "%p": r"[APap][Mm]",
        "%f": r"\d{1,6}",
        "%j": r"\d{1,3}",
        "%Z": r"\S+",
        "%z": r"[+-]\d{4}",
    }

    pattern_str = re.escape(fmt)
    for directive, replacement in _DIRECTIVE_MAP.items():
        escaped_directive = re.escape(directive)
        pattern_str = pattern_str.replace(escaped_directive, replacement)

    return re.compile(pattern_str)

from __future__ import annotations

from datetime import datetime, timedelta


def apply_buffer(
    start_time: datetime,
    end_time: datetime,
    buffer_seconds: int,
) -> tuple[datetime, datetime]:
    """時刻ズレ吸収のため、開始を前倒し・終了を後ろ倒しする。"""
    if buffer_seconds <= 0:
        return start_time, end_time
    delta = timedelta(seconds=buffer_seconds)
    return start_time - delta, end_time + delta

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from constants import STATE_FILE_NAME, STATE_DATETIME_FORMAT


def get_state_file(config_path: str) -> Path:
    """設定ファイルと同じディレクトリに状態ファイルを配置する。"""
    return Path(config_path).parent / STATE_FILE_NAME


def save_start_time(config_path: str, start_time: datetime) -> None:
    """開始時刻をローカルファイルに保存する。"""
    state_file = get_state_file(config_path)
    state_file.write_text(
        start_time.strftime(STATE_DATETIME_FORMAT),
        encoding="utf-8",
    )


def load_start_time(config_path: str) -> datetime:
    """保存された開始時刻を読み込む。start 未実行の場合は RuntimeError を送出する。"""
    state_file = get_state_file(config_path)
    if not state_file.exists():
        raise RuntimeError(
            "start が実行されていません。先に 'start' を実行してください。"
        )
    raw = state_file.read_text(encoding="utf-8").strip()
    try:
        return datetime.strptime(raw, STATE_DATETIME_FORMAT)
    except ValueError as e:
        raise RuntimeError(f"状態ファイルの時刻形式が不正です: {raw}") from e


def clear_state(config_path: str) -> None:
    """状態ファイルを削除する（stop 完了後に呼び出す）。"""
    state_file = get_state_file(config_path)
    if state_file.exists():
        state_file.unlink()

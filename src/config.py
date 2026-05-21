from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List

import yaml

from models import (
    AppConfig,
    ConnectionConfig,
    HostConfig,
    LogConfig,
    OutputConfig,
    TimeConfig,
)
from constants import DEFAULT_PORT, DEFAULT_RETRY, DEFAULT_TIMEOUT


def load_config(config_path: str) -> AppConfig:
    """設定ファイル（YAML）を読み込み AppConfig として返す。"""
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"設定ファイルが見つかりません: {config_path}")

    with path.open(encoding="utf-8") as f:
        raw: Dict[str, Any] = yaml.safe_load(f)

    if not isinstance(raw, dict):
        raise ValueError(f"設定ファイルの形式が不正です: {config_path}")

    return AppConfig(
        hosts=_parse_hosts(raw),
        logs=_parse_logs(raw.get("logs", [])),
        output=_parse_output(raw.get("output", {})),
        connection=_parse_connection(raw.get("connection", {})),
        time=_parse_time(raw.get("time", {})),
    )


def _parse_hosts(raw: Dict[str, Any]) -> List[HostConfig]:
    if "host" in raw:
        raise ValueError(
            "host は廃止しました。hosts に 1 件以上のホストを指定してください。"
        )

    if "hosts" not in raw:
        raise ValueError("設定ファイルに hosts（1 件以上）が必要です")

    hosts_data = raw["hosts"]
    if not isinstance(hosts_data, list) or len(hosts_data) == 0:
        raise ValueError("hosts は 1 件以上指定してください")

    hosts = [_parse_host_entry(entry, f"hosts[{i}]") for i, entry in enumerate(hosts_data)]
    _validate_unique_host_names(hosts)
    return hosts


def _validate_unique_host_names(hosts: List[HostConfig]) -> None:
    seen: set[str] = set()
    for h in hosts:
        name = h.display_name
        if name in seen:
            raise ValueError(f"hosts の name/address が重複しています: {name}")
        seen.add(name)


def _parse_host_entry(data: Any, field_prefix: str) -> HostConfig:
    if not isinstance(data, dict):
        raise ValueError(f"{field_prefix} の形式が不正です")
    _require(data, f"{field_prefix}.address", "address")
    _require(data, f"{field_prefix}.user", "user")
    _require(data, f"{field_prefix}.key", "key")

    return HostConfig(
        address=str(data["address"]),
        port=int(data.get("port", DEFAULT_PORT)),
        user=str(data["user"]),
        key=_expand_path(str(data["key"])),
        name=str(data.get("name", "")),
    )


def _parse_logs(data: Any) -> List[LogConfig]:
    if not isinstance(data, list) or len(data) == 0:
        raise ValueError("logs は 1 件以上指定してください")

    result = []
    for i, entry in enumerate(data):
        if not isinstance(entry, dict):
            raise ValueError(f"logs[{i}] の形式が不正です")
        _require(entry, f"logs[{i}].remote_path", "remote_path")
        formats = _parse_timestamp_formats(entry, i)
        result.append(
            LogConfig(
                remote_path=str(entry["remote_path"]),
                timestamp_formats=formats,
            )
        )
    return result


def _parse_timestamp_formats(entry: Dict[str, Any], index: int) -> List[str]:
    if "timestamp_formats" in entry:
        formats = entry["timestamp_formats"]
        if not isinstance(formats, list) or len(formats) == 0:
            raise ValueError(f"logs[{index}].timestamp_formats は 1 件以上指定してください")
        return [str(f) for f in formats]

    if "timestamp_format" in entry:
        return [str(entry["timestamp_format"])]

    raise ValueError(
        f"logs[{index}] に timestamp_format または timestamp_formats が必要です"
    )


def _parse_output(data: Dict[str, Any]) -> OutputConfig:
    _require(data, "output.root", "root")

    return OutputConfig(
        root=_expand_path(str(data["root"])),
        save_raw=bool(data.get("save_raw", True)),
        save_unparsed=bool(data.get("save_unparsed", True)),
    )


def _parse_connection(data: Dict[str, Any]) -> ConnectionConfig:
    return ConnectionConfig(
        timeout=int(data.get("timeout", DEFAULT_TIMEOUT)),
        retry=int(data.get("retry", DEFAULT_RETRY)),
    )


def _parse_time(data: Dict[str, Any]) -> TimeConfig:
    buffer = int(data.get("buffer_seconds", 0))
    if buffer < 0:
        raise ValueError("time.buffer_seconds は 0 以上を指定してください")
    return TimeConfig(buffer_seconds=buffer)


def _require(data: Dict[str, Any], field_path: str, key: str) -> None:
    if key not in data or data[key] is None or data[key] == "":
        raise ValueError(f"設定ファイルに必須項目がありません: {field_path}")


def _expand_path(path: str) -> str:
    return str(Path(os.path.expandvars(os.path.expanduser(path))))

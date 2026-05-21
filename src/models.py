from __future__ import annotations

from dataclasses import dataclass, field
from typing import List


@dataclass
class HostConfig:
    address: str
    port: int
    user: str
    key: str
    name: str = ""

    @property
    def display_name(self) -> str:
        return self.name or self.address


@dataclass
class LogConfig:
    remote_path: str
    timestamp_formats: List[str]


@dataclass
class OutputConfig:
    root: str
    save_raw: bool = True
    save_unparsed: bool = True


@dataclass
class ConnectionConfig:
    timeout: int = 10
    retry: int = 3


@dataclass
class TimeConfig:
    buffer_seconds: int = 0


@dataclass
class AppConfig:
    hosts: List[HostConfig]
    logs: List[LogConfig]
    output: OutputConfig
    connection: ConnectionConfig = field(default_factory=ConnectionConfig)
    time: TimeConfig = field(default_factory=TimeConfig)


@dataclass
class FileResult:
    remote_path: str
    extracted_lines: int = 0
    total_lines: int = 0
    unparsed_lines: int = 0
    failed: bool = False
    error: str = ""
    exists: bool = True


@dataclass
class HostRunResult:
    host: str
    files: List[FileResult] = field(default_factory=list)

    @property
    def failed_files(self) -> int:
        return sum(1 for f in self.files if f.failed)

    @property
    def total_extracted_lines(self) -> int:
        return sum(f.extracted_lines for f in self.files)


@dataclass
class CollectResult:
    requested_start_time: str
    requested_end_time: str
    start_time: str
    end_time: str
    run_at: str
    buffer_seconds: int
    hosts: List[HostRunResult] = field(default_factory=list)

    @property
    def total_files(self) -> int:
        return sum(len(h.files) for h in self.hosts)

    @property
    def failed_files(self) -> int:
        return sum(h.failed_files for h in self.hosts)

    @property
    def total_extracted_lines(self) -> int:
        return sum(h.total_extracted_lines for h in self.hosts)

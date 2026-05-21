from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Generator, List

import paramiko

from models import FileResult, LogConfig
from time_extractor import TimeExtractor
from path_utils import remote_path_to_local_name
from constants import RAW_SUFFIX, UNPARSED_SUFFIX

logger = logging.getLogger(__name__)


def check_remote_files(
    sftp: paramiko.SFTPClient,
    log_configs: List[LogConfig],
) -> List[FileResult]:
    """SFTP でリモートファイルの存在を事前確認する。"""
    results: List[FileResult] = []
    for log_cfg in log_configs:
        result = FileResult(remote_path=log_cfg.remote_path)
        try:
            sftp.stat(log_cfg.remote_path)
            result.exists = True
            logger.info("存在確認 OK: %s", log_cfg.remote_path)
        except FileNotFoundError:
            result.exists = False
            result.failed = True
            result.error = f"リモートファイルが存在しません: {log_cfg.remote_path}"
            logger.error(result.error)
        except OSError as e:
            result.exists = False
            result.failed = True
            result.error = f"リモートファイル確認失敗: {log_cfg.remote_path} ({e})"
            logger.error(result.error)
        results.append(result)
    return results


def fetch_and_extract(
    sftp: paramiko.SFTPClient,
    log_cfg: LogConfig,
    start_time: datetime,
    end_time: datetime,
    output_dir: Path,
    save_raw: bool,
    save_unparsed: bool,
) -> FileResult:
    """
    リモートログファイルを SFTP ストリームで 1 行ずつ取得し、時間範囲内の行を保存する。
    """
    remote_path = log_cfg.remote_path
    filename = remote_path_to_local_name(remote_path)
    result = FileResult(remote_path=remote_path)

    extracted_path = output_dir / filename
    raw_path = output_dir / (filename + RAW_SUFFIX)
    unparsed_path = output_dir / (filename + UNPARSED_SUFFIX)

    extractor = TimeExtractor(log_cfg.timestamp_formats, start_time, end_time)

    logger.info("取得開始: %s", remote_path)

    try:
        _warn_if_large_file(sftp, remote_path)

        with sftp.open(remote_path, "r") as remote_file:
            raw_fh = open(raw_path, "w", encoding="utf-8") if save_raw else None
            unparsed_fh = (
                open(unparsed_path, "w", encoding="utf-8") if save_unparsed else None
            )
            extracted_fh = open(extracted_path, "w", encoding="utf-8")

            try:
                for line in _iter_lines(remote_file):
                    result.total_lines += 1

                    if save_raw and raw_fh:
                        raw_fh.write(line)

                    matched, parseable = extractor.filter(line)
                    if matched:
                        extracted_fh.write(line)
                        result.extracted_lines += 1
                    elif not parseable:
                        result.unparsed_lines += 1
                        if save_unparsed and unparsed_fh:
                            unparsed_fh.write(line)
            finally:
                extracted_fh.close()
                if raw_fh:
                    raw_fh.close()
                if unparsed_fh:
                    unparsed_fh.close()

        logger.info(
            "取得完了: %s  総行数=%d  抽出=%d  unparsed=%d",
            remote_path,
            result.total_lines,
            result.extracted_lines,
            result.unparsed_lines,
        )

        _remove_if_empty(extracted_path)
        _remove_if_empty(raw_path)
        _remove_if_empty(unparsed_path)

    except FileNotFoundError:
        result.failed = True
        result.exists = False
        result.error = f"リモートファイルが存在しません: {remote_path}"
        logger.error(result.error)
    except Exception as e:
        result.failed = True
        result.error = str(e)
        logger.error("取得失敗: %s  エラー: %s", remote_path, e)

    return result


def _iter_lines(remote_file) -> Generator[str, None, None]:
    for raw_line in remote_file:
        if isinstance(raw_line, bytes):
            yield raw_line.decode("utf-8", errors="replace")
        else:
            yield raw_line


_LARGE_FILE_WARN_MB = 100


def _warn_if_large_file(sftp: paramiko.SFTPClient, remote_path: str) -> None:
    """大容量ファイルは全行 SFTP 転送するため、事前に警告する。"""
    try:
        size_bytes = sftp.stat(remote_path).st_size
    except OSError:
        return
    size_mb = size_bytes / (1024 * 1024)
    if size_mb >= _LARGE_FILE_WARN_MB:
        logger.warning(
            "大容量ファイル (%.1f MB): %s — 全行を転送してから時間抽出します",
            size_mb,
            remote_path,
        )


def _remove_if_empty(path: Path) -> None:
    if path.exists() and path.stat().st_size == 0:
        path.unlink()

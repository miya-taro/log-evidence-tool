from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import List

from models import AppConfig, CollectResult, FileResult, HostConfig, HostRunResult, LogConfig
from ssh_client import SSHClientWrapper
from log_fetcher import check_remote_files, fetch_and_extract
from output_manager import prepare_output_dir

logger = logging.getLogger(__name__)


def collect_from_hosts(
    config: AppConfig,
    requested_start: datetime,
    requested_end: datetime,
    effective_start: datetime,
    effective_end: datetime,
    run_at: datetime,
) -> CollectResult:
    """全ホストからログを取得する。複数ホストは並列実行する。"""
    sorted_logs = sorted(config.logs, key=lambda lc: lc.remote_path)
    run_at_str = run_at.strftime("%Y%m%d_%H%M%S")

    result = CollectResult(
        requested_start_time=requested_start.strftime("%Y-%m-%d %H:%M:%S"),
        requested_end_time=requested_end.strftime("%Y-%m-%d %H:%M:%S"),
        start_time=effective_start.strftime("%Y-%m-%d %H:%M:%S"),
        end_time=effective_end.strftime("%Y-%m-%d %H:%M:%S"),
        run_at=run_at_str,
        buffer_seconds=config.time.buffer_seconds,
    )

    if len(config.hosts) == 1:
        host_result = _collect_single_host(
            config.hosts[0],
            sorted_logs,
            config,
            effective_start,
            effective_end,
            run_at,
        )
        result.hosts.append(host_result)
        return result

    with ThreadPoolExecutor(max_workers=len(config.hosts)) as executor:
        futures = {
            executor.submit(
                _collect_single_host,
                host,
                sorted_logs,
                config,
                effective_start,
                effective_end,
                run_at,
            ): host
            for host in config.hosts
        }
        for future in as_completed(futures):
            host = futures[future]
            try:
                result.hosts.append(future.result())
            except Exception as e:
                logger.error("ホスト処理失敗 [%s]: %s", host.display_name, e)
                failed = HostRunResult(host=host.display_name)
                failed.files.append(
                    FileResult(
                        remote_path="(host-level)",
                        failed=True,
                        error=str(e),
                        exists=False,
                    )
                )
                result.hosts.append(failed)

    result.hosts.sort(key=lambda h: h.host)
    return result


def _collect_single_host(
    host: HostConfig,
    sorted_logs: List[LogConfig],
    config: AppConfig,
    start_time: datetime,
    end_time: datetime,
    run_at: datetime,
) -> HostRunResult:
    output_dir = prepare_output_dir(
        config.output.root,
        host.display_name,
        run_at,
    )
    host_result = HostRunResult(host=host.display_name)

    with SSHClientWrapper(host, config.connection) as ssh:
        sftp = ssh.open_sftp()
        try:
            existence = check_remote_files(sftp, sorted_logs)
            existence_map = {r.remote_path: r for r in existence}

            for log_cfg in sorted_logs:
                precheck = existence_map[log_cfg.remote_path]
                if not precheck.exists:
                    host_result.files.append(precheck)
                    continue

                file_result = fetch_and_extract(
                    sftp=sftp,
                    log_cfg=log_cfg,
                    start_time=start_time,
                    end_time=end_time,
                    output_dir=output_dir,
                    save_raw=config.output.save_raw,
                    save_unparsed=config.output.save_unparsed,
                )
                host_result.files.append(file_result)
        finally:
            sftp.close()

    return host_result

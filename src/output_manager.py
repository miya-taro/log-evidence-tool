from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from models import CollectResult
from constants import OUTPUT_DIR_FORMAT, RUN_LOG_FORMAT

logger = logging.getLogger(__name__)


def prepare_output_dir(output_root: str, host_name: str, run_at: datetime) -> Path:
    """
    出力ディレクトリを作成して返す。
    構造: {output_root}/{YYYYMMDD_HHMMSS}/{host_name}/
    """
    dir_name = run_at.strftime(OUTPUT_DIR_FORMAT)
    output_dir = Path(output_root) / dir_name / host_name
    output_dir.mkdir(parents=True, exist_ok=True)
    logger.info("出力ディレクトリ: %s", output_dir)
    return output_dir


def write_run_log(output_root: str, result: CollectResult) -> None:
    """実行結果サマリを実行ログファイルに書き出す。"""
    run_at = datetime.strptime(result.run_at, OUTPUT_DIR_FORMAT)
    log_filename = run_at.strftime(RUN_LOG_FORMAT)
    log_path = Path(output_root) / log_filename

    lines = [
        "=" * 60,
        f"実行時刻    : {result.run_at}",
        f"指定期間    : {result.requested_start_time} ～ {result.requested_end_time}",
        f"抽出期間    : {result.start_time} ～ {result.end_time}",
        f"バッファ    : {result.buffer_seconds} 秒",
        f"ホスト数    : {len(result.hosts)}",
        f"対象ファイル: {result.total_files} 件",
        f"失敗件数    : {result.failed_files} 件",
        f"総抽出行数  : {result.total_extracted_lines} 行",
        "=" * 60,
        "",
    ]

    for host_result in result.hosts:
        lines.append(f"[{host_result.host}]")
        for fr in host_result.files:
            if not fr.exists:
                status = "NOT_FOUND"
            elif fr.failed:
                status = "FAILED"
            else:
                status = "OK"
            lines.append(f"  [{status}] {fr.remote_path}")
            if fr.failed:
                lines.append(f"         エラー: {fr.error}")
            else:
                lines.append(
                    f"         総行数={fr.total_lines}  抽出={fr.extracted_lines}"
                    f"  unparsed={fr.unparsed_lines}"
                )
        lines.append("")

    log_path.write_text("\n".join(lines), encoding="utf-8")
    logger.info("実行ログを出力しました: %s", log_path)

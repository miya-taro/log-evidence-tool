"""
ログ収集・時間抽出ツール エントリポイント

使い方:
    python src/main.py start
    python src/main.py stop
    python src/main.py range --from "2026-05-21 19:00:00" --to "2026-05-21 19:30:00"

設定ファイルは config/settings.yaml（実行カレントディレクトリ基準）を使用する。
"""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

from config import load_config
from state_manager import save_start_time, load_start_time, clear_state
from collector import collect_from_hosts
from output_manager import write_run_log
from time_range import apply_buffer
from constants import CLI_DATETIME_FORMAT, DEFAULT_CONFIG_PATH


def _configure_stdio_utf8() -> None:
    """Windows コンソールでの日本語出力エラーを避ける。"""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except Exception:
                pass


def _setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[logging.StreamHandler(sys.stdout)],
    )


def _parse_datetime(value: str) -> datetime:
    try:
        return datetime.strptime(value, CLI_DATETIME_FORMAT)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"日時の形式が不正です: '{value}'  期待形式: YYYY-MM-DD HH:MM:SS"
        )


def cmd_start(args: argparse.Namespace) -> None:
    now = datetime.now()
    save_start_time(DEFAULT_CONFIG_PATH, now)
    print(f"[start] 開始時刻を記録しました: {now.strftime(CLI_DATETIME_FORMAT)}")
    print("        終了時は 'stop' を実行してください。")


def cmd_stop(args: argparse.Namespace) -> None:
    start_time = load_start_time(DEFAULT_CONFIG_PATH)
    end_time = datetime.now()
    exit_code = 1
    try:
        exit_code = _run_collect(start_time, end_time)
    finally:
        # stop 実行後は成否にかかわらずセッションを終了する
        clear_state(DEFAULT_CONFIG_PATH)
    sys.exit(exit_code)


def cmd_range(args: argparse.Namespace) -> None:
    start_time = args.from_dt
    end_time = args.to_dt
    if start_time >= end_time:
        print("[エラー] --from は --to より前の時刻を指定してください。", file=sys.stderr)
        sys.exit(1)
    sys.exit(_run_collect(start_time, end_time))


def _run_collect(start_time: datetime, end_time: datetime) -> int:
    config = load_config(DEFAULT_CONFIG_PATH)
    run_at = datetime.now()

    effective_start, effective_end = apply_buffer(
        start_time, end_time, config.time.buffer_seconds
    )

    print(
        f"[collect] 指定期間: {start_time.strftime(CLI_DATETIME_FORMAT)}"
        f" ～ {end_time.strftime(CLI_DATETIME_FORMAT)}"
    )
    if config.time.buffer_seconds > 0:
        print(
            f"          抽出期間: {effective_start.strftime(CLI_DATETIME_FORMAT)}"
            f" ～ {effective_end.strftime(CLI_DATETIME_FORMAT)}"
            f"  (バッファ {config.time.buffer_seconds} 秒)"
        )
    host_names = ", ".join(h.display_name for h in config.hosts)
    print(f"          ホスト  : {host_names}")

    result = collect_from_hosts(
        config=config,
        requested_start=start_time,
        requested_end=end_time,
        effective_start=effective_start,
        effective_end=effective_end,
        run_at=run_at,
    )

    write_run_log(config.output.root, result)

    output_base = Path(config.output.root) / result.run_at
    print(
        f"\n[完了] ホスト数={len(result.hosts)}"
        f"  ファイル数={result.total_files}"
        f"  抽出行数={result.total_extracted_lines}"
        f"  失敗={result.failed_files}"
    )
    print(f"       出力先: {output_base}")

    if result.failed_files > 0:
        return 1
    return 0


def main() -> None:
    _configure_stdio_utf8()
    _setup_logging()

    parser = argparse.ArgumentParser(
        description="Linux 実機からログを取得し時間範囲を抽出して保存するツール",
        epilog=f"設定ファイル: {DEFAULT_CONFIG_PATH}（実行カレントディレクトリ基準）",
    )

    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")
    subparsers.required = True

    subparsers.add_parser("start", help="試験開始時刻を記録する")
    subparsers.add_parser(
        "stop", help="記録した開始時刻から現在時刻までのログを取得・抽出・保存する"
    )

    range_parser = subparsers.add_parser(
        "range", help="指定した期間のログを取得・抽出・保存する"
    )
    range_parser.add_argument(
        "--from",
        dest="from_dt",
        type=_parse_datetime,
        required=True,
        metavar="DATETIME",
        help='開始日時 (例: "2026-05-21 19:00:00")',
    )
    range_parser.add_argument(
        "--to",
        dest="to_dt",
        type=_parse_datetime,
        required=True,
        metavar="DATETIME",
        help='終了日時 (例: "2026-05-21 19:30:00")',
    )

    args = parser.parse_args()

    try:
        if args.command == "start":
            cmd_start(args)
        elif args.command == "stop":
            cmd_stop(args)
        elif args.command == "range":
            cmd_range(args)
    except (FileNotFoundError, ValueError) as e:
        print(f"[エラー] {e}", file=sys.stderr)
        sys.exit(1)
    except RuntimeError as e:
        print(f"[エラー] {e}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n中断されました。", file=sys.stderr)
        sys.exit(130)


if __name__ == "__main__":
    main()

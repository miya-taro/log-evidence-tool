from pathlib import Path

# 状態ファイル名（設定ファイルと同じディレクトリに配置）
STATE_FILE_NAME = ".collect_state"

# 状態ファイルの時刻フォーマット
STATE_DATETIME_FORMAT = "%Y-%m-%dT%H:%M:%S"

# 出力ディレクトリ名のフォーマット
OUTPUT_DIR_FORMAT = "%Y%m%d_%H%M%S"

# CLI の時刻入力フォーマット
CLI_DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"

# 実行ログのファイル名プレフィックス
RUN_LOG_PREFIX = "run_"

# 実行ログのファイル名フォーマット（PREFIX + YYYYMMDD_HHMMSS + .log）
RUN_LOG_FORMAT = "run_%Y%m%d_%H%M%S.log"

# rawログのサフィックス
RAW_SUFFIX = ".raw"

# unparsedログのサフィックス
UNPARSED_SUFFIX = ".unparsed"

# 接続のデフォルト値
DEFAULT_TIMEOUT = 10
DEFAULT_RETRY = 3
DEFAULT_PORT = 22

# 設定ファイルの固定パス（実行カレントディレクトリ基準）
DEFAULT_CONFIG_PATH = "config/settings.yaml"

# ログ収集・時間抽出ツール 要求仕様書 v3.1

## 1. 目的

Linux 実機上のログを、Windows ホスト上で 1 コマンド実行するだけで取得・時間抽出・整理保存できるツールを提供する。試験エビデンスの取得を主目的とし、常時監視や統合ログ管理基盤の構築は対象外とする。

## 2. スコープ

### 対象

- Windows ホスト上での実行
- Linux 実機へのログ取得（SSH/SFTP 経由）
- 複数 Linux 実機への並列取得（`hosts` 設定時）
- 取得したログの時間範囲抽出
- 時刻ベースのディレクトリへの整理保存
- リモートログファイルの存在事前確認

### 対象外

- 常時監視・ダッシュボード・アラート通知
- 統合ログ管理基盤の構築・運用
- Windows 機器のログ収集
- マルチラインログの対応
- ローテーション済みログ（`.log.1` 等）・gzip 圧縮ログの自動取得
- タイムゾーン変換（PC と実機はいずれも JST を前提とする）

## 3. 前提条件

- 実行環境は Windows ホストとする
- 対象機器は Linux 実機とする（1 台または複数台）
- Linux 実機には SSH 接続可能であること
- 認証方式は公開鍵認証とし、パスワード入力なしで接続できること
- ホスト側には Python 実行環境を用意する（依存: paramiko, PyYAML）
- 接続先情報・対象ログ定義は設定ファイル（YAML）で管理する
- 設定ファイルの固定パスは `config/settings.yaml`（実行カレントディレクトリ基準）とする
- PC と実機の時刻はいずれも JST（同一タイムゾーン）を前提とする

## 4. 機能要件

### 4.1 実行方式

- 利用者は Windows ホスト上で 1 コマンドのみ実行すればよいこと
- ツールは以下の 3 つのサブコマンドを持つこと

| サブコマンド | 操作 | 内容 |
|---|---|---|
| `start` | 試験開始時 | 現在時刻を開始時刻としてローカルに記録する |
| `stop` | 試験終了時 | 記録した開始時刻から現在時刻までの範囲でログ取得・抽出・保存を実行する |
| `range` | 期間指定 | `--from` / `--to` で明示的に期間を指定してログ取得・抽出・保存を実行する |

- 設定ファイルパスは CLI 引数では指定せず、`config/settings.yaml` を固定で読み込むこと
- `range` コマンドには `--from` / `--to` オプションを必須とすること
- 日時の入力形式は `YYYY-MM-DD HH:MM:SS` とすること

**コマンド例**

```
python src/main.py start
python src/main.py stop
python src/main.py range --from "2026-05-21 19:00:00" --to "2026-05-21 19:30:00"
```

**設定ファイルの準備**

```
copy config\settings.sample.yaml config\settings.yaml
# settings.yaml を環境に合わせて編集
```

### 4.2 設定ファイル（YAML）

- ファイル形式は YAML とし、拡張子は `.yaml` とすること
- 実体ファイルは `config/settings.yaml`、サンプルは `config/settings.sample.yaml` とすること
- 設定ファイルには以下の項目を定義できること

| 項目 | 内容 | 必須 |
|---|---|---|
| hosts[].name | 出力ディレクトリ名に使うホスト識別名（省略時は address） | 任意 |
| hosts[].address | 接続先ホスト名または IP アドレス | 必須 |
| hosts[].port | SSH ポート番号（既定: 22） | 任意 |
| hosts[].user | 接続ユーザ名 | 必須 |
| hosts[].key | 秘密鍵ファイルパス | 必須 |
| logs[].remote_path | 取得対象のログファイルパス | 必須 |
| logs[].timestamp_formats | ログの時刻フォーマット（複数、先頭から順に試行） | 推奨 |
| logs[].timestamp_format | 単一フォーマット（`timestamp_formats` の省略形） | 任意 |
| time.buffer_seconds | 時刻ズレ吸収バッファ（秒）。指定期間の前後に加算 | 任意（既定: 0） |
| output.root | 出力先ルートディレクトリ | 必須 |
| output.save_raw | 生ログを保存するか | 任意（既定: true） |
| output.save_unparsed | パース不能行を保存するか | 任意（既定: true） |
| connection.timeout | 接続タイムアウト（秒） | 任意（既定: 10） |
| connection.retry | 再試行回数 | 任意（既定: 3） |

- ホストは `hosts` 配列のみとする（1 台でも配列で指定）
- `hosts` の name/address は重複不可とすること
- ログ・ホスト・日時形式は設定の追加で拡張可能な構造とすること
- ローカル保存ファイル名は `remote_path` から生成し、basename の衝突を防ぐこと（例: `/var/log/app.log` → `var_log_app.log`）

**設定ファイルサンプル**

```yaml
hosts:
  - name: host01
    address: 192.168.1.10
    port: 22
    user: testuser
    key: C:\keys\id_rsa

logs:
  - remote_path: /var/log/app.log
    timestamp_format: "%Y-%m-%d %H:%M:%S"
  - remote_path: /var/log/system.log
    timestamp_format: "%Y/%m/%d %H:%M:%S"

time:
  buffer_seconds: 60

output:
  root: C:\evidence
  save_raw: true
  save_unparsed: true

connection:
  timeout: 10
  retry: 3
```

### 4.3 ログ取得

- ツールは Linux 実機へ SSH/SFTP で接続し、設定ファイルに定義された対象ログを取得できること
- 対象ログは複数ファイルを指定可能であること
- ファイルの処理順序は `remote_path` の昇順とすること
- 取得前に SFTP `stat` でリモートファイルの存在を確認すること
- 存在しないファイルは取得をスキップし、実行ログに `NOT_FOUND` として記録すること
- 複数ホスト指定時はホスト単位で並列取得すること

### 4.4 接続制御

- known_hosts の検証を行うこと
- 接続タイムアウトを設定ファイルで設定可能とすること
- 接続失敗時は設定値に基づき再試行すること（認証失敗・ホスト鍵不一致は再試行しない）
- 接続・転送結果を実行ログとして記録すること

### 4.5 大容量ログ対応

- 全量を一括でメモリに読み込まず、SFTP ストリームで 1 行ずつ処理すること
- 時間抽出のため対象ファイルは先頭から全行転送すること（大容量時は警告ログを出す）
- 一定サイズまたは一定行数での分割処理は将来対応とする

### 4.6 時間範囲抽出

- 各ログ行の時刻を解釈し、抽出期間に含まれる行のみを出力対象とすること
- 抽出期間は指定期間に `time.buffer_seconds` を加味した範囲とすること  
  （例: 指定期間 19:00〜19:30、バッファ 60 秒 → 抽出期間 18:59〜19:31）
- 1 ログあたり複数の `timestamp_formats` を指定でき、各行は先頭から順に試行し最初にパースできた形式を採用すること
- 年なし形式（`%Y` / `%y` を含まない形式、例: `%b %d %H:%M:%S`）は、指定期間の年を補完して解釈すること
- 月名略称（`Aug`, `AUG` 等）は `%b` 形式で解釈できること
- 時刻解釈不能行は unparsed ログへ退避できること（設定で制御）
- マルチラインログは非対応とする

### 4.7 出力整理

- 出力ディレクトリは `stop` または `range` 実行時刻をもとに `YYYYMMDD_HHMMSS` 形式で自動生成すること
- ホストごとのサブディレクトリ名は `host.name`（未指定時は `host.address`）とすること
- 例: `C:\evidence\20260521_193000\host01\app.log`
- 生ログ（`.raw` サフィックス）と抽出後ログを分離して保存できること
- unparsed ログ（`.unparsed` サフィックス）を別ファイルで保存できること
- 実行結果として、対象ホスト・ファイル数・抽出行数・失敗件数を実行ログ（`run_YYYYMMDD_HHMMSS.log`）に記録すること
- 実行ログには指定期間・抽出期間・バッファ秒数を記録すること

### 4.8 状態管理

- `start` 実行時は開始時刻を `config/.collect_state` に保存すること
- `stop` 実行時は `config/.collect_state` から開始時刻を読み込み処理を実行すること
- `stop` 実行後は成否にかかわらず状態ファイルを削除すること（再取得は `range` を使用）
- `start` 未実行の状態で `stop` を実行した場合はエラーメッセージを出力すること
- 1 セッションのみ管理すること

## 5. 非機能要件

| 観点 | 要件 |
|---|---|
| 保守性 | SSH接続、ログ取得、時間抽出、出力整理、設定読込、収集オーケストレーションをモジュール分離すること |
| テスト容易性 | ローカルのサンプルログで時間抽出部を単体テストできること（SSH 不要） |
| 運用負荷 | 利用者は `settings.yaml` を準備し start/stop を実行するだけでよいこと |
| 拡張性 | ホスト・ログ・日時形式を設定ファイルの追加で拡張可能とすること |
| 性能 | 数 GB 級ログでもメモリ使用量を抑えてストリーム処理できること |
| セキュリティ | 公開鍵認証・known_hosts 検証・接続ログ記録を行うこと |

## 6. 想定リスクと対策

| リスク | 内容 | 対策 |
|---|---|---|
| 接続失敗 | SSH/SFTP 接続失敗、鍵不一致 | 再試行・タイムアウト・known_hosts 検証 |
| start し忘れ | start 未実行で stop が走る | start 状態チェックとエラーメッセージ出力 |
| 大容量ログ | 数 GB 級ログで処理が重い | ストリーム処理（分割処理は将来対応） |
| 時刻形式差異 | ログごとに時刻表記が異なる | `timestamp_formats` で複数形式を列挙 |
| 年なし syslog | `May 21 19:00:00` 等で年が欠落 | 指定期間から年を補完 |
| パース失敗 | 一部行で時刻解釈できない | unparsed ログへ退避 |
| リモートファイル欠落 | パス誤り・ローテーション | 取得前の存在チェックと `NOT_FOUND` 記録 |
| ディスク使用量増大 | raw と抽出後ログの両方保存 | `save_raw` を設定で制御 |
| PC・実機の時刻ズレ | 境界付近でログが漏れる | `time.buffer_seconds` で吸収 |

## 7. 実装方針

- 設定ファイルは YAML（`config/settings.yaml`）
- エントリポイントは `src/main.py`
- 転送実装は Python 単独（paramiko）を基本とし、モジュール分離により将来的に差し替え可能とする
- 単一ホスト・複数ホスト・複数ログに対応する
- 複数ホストは `ThreadPoolExecutor` による並列取得とする
- 出力ディレクトリは `YYYYMMDD_HHMMSS` 形式
- 実行ログはツール実行ごとに `run_YYYYMMDD_HHMMSS.log` として出力する

## 8. 未確定事項

| 項目 | 内容 |
|---|---|
| raw 保持期間 | 生ログの自動削除タイミングと責務 |
| 分割処理 | 一定サイズ・行数ごとの分割取得の仕様 |
| ローテーション・gzip | `.log.N` / `.gz` ログの取得方式 |
| マルチライン対応 | スタックトレース等の複数行ログの紐付け仕様 |
| タイムゾーン変換 | PC と実機で TZ が異なる場合の正規化（現状は JST 同士を前提） |

## 9. ディレクトリ構成（実装）

```
log/
├── src/
│   ├── main.py
│   ├── config.py
│   ├── models.py
│   ├── constants.py
│   ├── state_manager.py
│   ├── ssh_client.py
│   ├── log_fetcher.py
│   ├── time_extractor.py
│   ├── time_range.py
│   ├── collector.py
│   └── output_manager.py
├── config/
│   ├── settings.yaml          # 運用設定（git 管理外推奨）
│   └── settings.sample.yaml
├── tests/
│   ├── test_time_extractor.py
│   └── sample_logs/
└── requirements.txt
```

# ログ収集・時間抽出ツール

Linux 実機のログを、Windows ホスト上から **1 コマンド** で取得し、試験時間帯の行だけを抽出・保存するツールです。試験エビデンス取得を主目的としています。

## 機能

- `start` / `stop` による試験時間帯の記録とログ取得
- `range` による期間指定での取得
- SSH/SFTP（公開鍵認証）でのログ取得
- 設定ファイルで複数ホスト・複数ログに対応
- 時間範囲抽出（`timestamp_format` / `timestamp_formats`）
- 時刻ズレバッファ（`time.buffer_seconds`）
- リモートファイルの存在事前確認
- 生ログ（`.raw`）・unparsed（`.unparsed`）の分離保存
- 実行サマリログ（`run_YYYYMMDD_HHMMSS.log`）

## 必要条件

- Windows 10/11
- Python 3.10+
- 対象 Linux への SSH 接続（公開鍵）
- 依存パッケージ: `paramiko`, `PyYAML`（`requirements.txt` 参照）

## セットアップ

```powershell
git clone <リポジトリURL>
cd log
pip install -r requirements.txt
copy config\settings.sample.yaml config\settings.yaml
```

`config/settings.yaml` を編集します（**Git 管理外**。秘密鍵パスを含むため）。

| 項目 | 説明 |
|---|---|
| `hosts[]` | 接続先（1 台でも配列で指定） |
| `logs[]` | リモートログパスと時刻形式 |
| `output.root` | エビデンスの出力先ルート |
| `time.buffer_seconds` | 指定期間の前後に加える秒数 |
| `hosts[].key` | Windows 上の **秘密鍵** ファイルパス（`.pem` や `id_ed25519` など） |

## SSH 公開鍵の作成と確認

本ツールは **公開鍵認証のみ** 対応します（パスワード入力なし）。Windows 側に鍵ペアを用意し、Linux 実機の `~/.ssh/authorized_keys` に公開鍵を登録してください。

### 1. 鍵ペアの作成（Windows）

PowerShell で実行します。既に鍵がある場合はスキップして、次の「鍵の確認」へ進んでください。

```powershell
# .ssh フォルダが無い場合
New-Item -ItemType Directory -Force -Path "$env:USERPROFILE\.ssh"

# Ed25519 推奨（パスフレーズなしの例。運用ではパスフレーズ付きを検討）
ssh-keygen -t ed25519 -f "$env:USERPROFILE\.ssh\id_ed25519" -N '""'
```

作成されるファイル:

| ファイル | 扱い |
|---|---|
| `C:\Users\<ユーザ>\.ssh\id_ed25519` | **秘密鍵** → `settings.yaml` の `hosts[].key` に指定 |
| `C:\Users\<ユーザ>\.ssh\id_ed25519.pub` | **公開鍵** → Linux 側に登録 |

### 2. 鍵の確認（Windows）

```powershell
# 秘密鍵・公開鍵の存在確認
Test-Path "$env:USERPROFILE\.ssh\id_ed25519"
Test-Path "$env:USERPROFILE\.ssh\id_ed25519.pub"

# 公開鍵の内容表示（1 行。先頭は ssh-ed25519 など）
Get-Content "$env:USERPROFILE\.ssh\id_ed25519.pub"

# フィンガープリント確認（Linux 側表示と照合するときに使う）
ssh-keygen -l -f "$env:USERPROFILE\.ssh\id_ed25519.pub"
```

`settings.yaml` には **秘密鍵（拡張子なし）** のパスを書きます。公開鍵（`.pub`）ではありません。

```yaml
hosts:
  - name: host01
    address: 192.168.1.10
    user: testuser
    key: C:\Users\<ユーザ>\.ssh\id_ed25519   # 例
```

### 3. Linux 実機への公開鍵登録

Linux にログインできる状態で、接続ユーザの `authorized_keys` に追記します。

```bash
# Linux 実機上（例）
mkdir -p ~/.ssh
chmod 700 ~/.ssh
# Windows で表示した .pub の 1 行を貼り付け
echo 'ssh-ed25519 AAAA...コメント' >> ~/.ssh/authorized_keys
chmod 600 ~/.ssh/authorized_keys
```

Windows から公開鍵を送る例:

```powershell
type $env:USERPROFILE\.ssh\id_ed25519.pub | ssh testuser@192.168.1.10 "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
```

（初回はパスワードログインが必要な場合があります。登録後は公開鍵のみで接続します。）

### 4. 接続確認（ツール実行前）

```powershell
ssh -i "$env:USERPROFILE\.ssh\id_ed25519" -o BatchMode=yes testuser@192.168.1.10 "echo SSH_OK"
```

| 結果 | 意味 |
|---|---|
| `SSH_OK` と表示 | 公開鍵認証成功。ツール実行可能 |
| `Permission denied (publickey)` | 公開鍵未登録・ユーザ名違い・秘密鍵パス違い |
| `Host key verification failed` | known_hosts の不一致。下記参照 |
| タイムアウト | ネットワーク・FW・SSH サービス未起動 |

初回接続でホスト鍵確認が出る場合:

```powershell
ssh -i "$env:USERPROFILE\.ssh\id_ed25519" -o StrictHostKeyChecking=accept-new testuser@192.168.1.10 "echo SSH_OK"
```

### 5. よくある間違い

- `key` に `.pub` を指定している → **秘密鍵** を指定する
- Linux の `sshd` が公開鍵認証を許可していない → `/etc/ssh/sshd_config` で `PubkeyAuthentication yes` を確認
- 秘密鍵の権限が緩い（Linux からマウントした鍵など）→ Windows では通常問題になりにくいが、OpenSSH クライアントは厳しめにチェックする場合あり
- 接続先 IP の誤り（WSL は `localhost` ではなく `wsl hostname -I` の IP）

## 使い方

**プロジェクトルート** をカレントディレクトリにして実行します。

```powershell
# 試験開始（開始時刻を記録）
python src/main.py start

# 試験終了（記録時刻〜現在まで取得・抽出）
python src/main.py stop

# 期間を直接指定
python src/main.py range --from "2026-05-21 19:00:00" --to "2026-05-21 19:30:00"
```

- 設定ファイルは常に `config/settings.yaml`（CLI では変更不可）
- `stop` 実行後は成否にかかわらず `start` の記録は消えます。同じ期間の再取得は `range` を使用

## 出力先

`output.root` 以下に自動生成されます（ルートのみ設定で変更可能）。

```
{output.root}/
  {実行時刻 YYYYMMDD_HHMMSS}/
    {ホスト名}/
      {リモートパス由来のファイル名}   # 例: var_log_app.log
      {ファイル名}.raw                 # save_raw: true
      {ファイル名}.unparsed            # save_unparsed: true
  run_{実行時刻}.log
```

## WSL での試験

Linux 実機の代わりに WSL を使った動作確認が可能です。

```bash
# WSL ターミナルで 1 回実行（sudo パスワードが必要）
bash /mnt/c/Users/<Windowsユーザ>/Documents/work/log/scripts/setup_wsl_test.sh
```

Windows 側で `config/settings.yaml` の `address` を `wsl hostname -I` の IP、`user` を `wsl whoami` の結果に合わせ、`key` に Windows の秘密鍵パス（例: `C:\Users\<ユーザ>\.ssh\id_ed25519`）を指定して `range` を実行します。公開鍵登録は `scripts/setup_wsl_test.sh` が行います。

## テスト

```powershell
pip install pytest
python -m pytest tests/ -v
```

時間抽出は SSH 不要の単体テスト、CLI は `tests/test_smoke_cli.py` で検証します。

## プロジェクト構成

```
log/
├── src/                 # アプリケーション本体
├── config/
│   ├── settings.sample.yaml
│   └── settings.yaml    # 要作成（git 管理外）
├── tests/
├── scripts/             # WSL 試験用セットアップ等
├── requirements.txt
└── log_evidence_tool_requirements_v2.md
```

## 仕様書

詳細な要求仕様は [log_evidence_tool_requirements_v2.md](log_evidence_tool_requirements_v2.md)（v3.1）を参照してください。

## 注意事項

- 時間抽出は行単位ですが、SFTP では **対象ファイルを先頭から全行読み込み** ます（100MB 超で警告）
- PC と実機の時刻は **JST 同士** を前提とし、タイムゾーン変換は行いません
- マルチラインログ・gzip・ローテーション済みログは未対応

## GitHub への登録

ローカルでは `main` ブランチに初回コミット済みです。GitHub 上にリポジトリを作成して push します。

### GitHub CLI（推奨）

```powershell
cd C:\Users\RTR-L\Documents\work\log
gh auth login
gh repo create log-evidence-tool --public --source=. --remote=origin --push
```

#### `gh` が見つからない場合

インストール直後は **ターミナルを閉じて開き直す**。それでもダメなら次を実行する。

```powershell
# 現在のセッションだけ
$env:Path += ";C:\Program Files\GitHub CLI"
gh version

# ユーザー PATH に恒久追加（1 回だけ）
[Environment]::SetEnvironmentVariable(
  "Path",
  [Environment]::GetEnvironmentVariable("Path", "User") + ";C:\Program Files\GitHub CLI",
  "User"
)
```

フルパスでも可:

```powershell
& "C:\Program Files\GitHub CLI\gh.exe" auth login
```

### 1. GitHub でリポジトリ作成（Web の場合）

1. [GitHub New repository](https://github.com/new) を開く
2. Repository name 例: `log-evidence-tool`
3. **README / .gitignore は追加しない**（ローカルに既にあるため）
4. Create repository

### 2. push（初回）

```powershell
cd C:\Users\RTR-L\Documents\work\log

# 未設定なら一度だけ（ユーザ名・メールは自分のものに変更）
git config user.name "Your Name"
git config user.email "you@example.com"

git remote add origin https://github.com/<ユーザ名>/log-evidence-tool.git
git push -u origin main
```

SSH で push する場合:

```powershell
git remote add origin git@github.com:<ユーザ名>/log-evidence-tool.git
git push -u origin main
```

### Git 管理外のファイル

| ファイル | 理由 |
|---|---|
| `config/settings.yaml` | 秘密鍵パス・接続先 |
| `config/.collect_state` | start 実行時の状態 |
| `evidence/` | 取得したエビデンス |

クローン後は `copy config\settings.sample.yaml config\settings.yaml` で設定を作成してください。

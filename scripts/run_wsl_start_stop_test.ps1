# WSL 向け start → stop E2E 試験スクリプト
# 使い方: powershell -File scripts\run_wsl_start_stop_test.ps1

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path $PSScriptRoot -Parent
Set-Location $ProjectRoot

$WslIp = (wsl hostname -I).ToString().Split()[0]
Write-Host "WSL IP: $WslIp"

# 試験用ログを準備（範囲外の行 + start/stop 中に追記する行）
wsl bash -c @'
mkdir -p ~/log-test
cat > ~/log-test/app.log << 'EOF'
2020-01-01 00:00:00 INFO old line (out of range)
EOF
'@

if (Test-Path config\.collect_state) { Remove-Item config\.collect_state }

Write-Host "`n=== start ==="
python src/main.py start
if ($LASTEXITCODE -ne 0) { exit 1 }

Start-Sleep -Seconds 2

Write-Host "`n=== append log lines during test window ==="
$ts1 = (wsl date "+%Y-%m-%d %H:%M:%S").Trim()
Start-Sleep -Seconds 1
$ts2 = (wsl date "+%Y-%m-%d %H:%M:%S").Trim()
wsl bash -c "echo '$ts1 INFO during-test line 1' >> ~/log-test/app.log"
wsl bash -c "echo '$ts2 INFO during-test line 2' >> ~/log-test/app.log"
wsl cat ~/log-test/app.log

Write-Host "`n=== stop ==="
python src/main.py stop
$stopExit = $LASTEXITCODE

Write-Host "`n=== verify ==="
if (Test-Path config\.collect_state) {
    Write-Host "FAIL: state file still exists"
    exit 1
}
Write-Host "OK: state file cleared"

$latest = Get-ChildItem C:\evidence -Directory | Sort-Object Name -Descending | Select-Object -First 1
$extracted = Get-ChildItem "$($latest.FullName)\wsl" -Filter "home_r-miyauchi_log-test_app.log" -ErrorAction SilentlyContinue
if (-not $extracted) {
    Write-Host "FAIL: extracted log not found (0行の場合は削除される)"
    Get-ChildItem "$($latest.FullName)\wsl" -ErrorAction SilentlyContinue
    exit 1
}

$lines = (Get-Content $extracted.FullName | Where-Object { $_ -match "during-test" }).Count
Write-Host "Extracted during-test lines: $lines"
Get-Content $extracted.FullName

if ($lines -lt 2) {
    Write-Host "FAIL: expected at least 2 extracted lines during test window"
    exit 1
}
if ($stopExit -ne 0) {
    Write-Host "FAIL: stop exit code $stopExit"
    exit 1
}

Write-Host "`n=== PASS: start/stop E2E ==="

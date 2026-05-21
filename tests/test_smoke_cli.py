"""
CLI のスモークテスト（SSH 接続なしで検証できる範囲）。
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
MAIN = ROOT / "src" / "main.py"
SETTINGS = ROOT / "config" / "settings.yaml"
STATE = ROOT / "config" / ".collect_state"

FAST_SETTINGS = """\
hosts:
  - name: testhost
    address: 127.0.0.1
    port: 22
    user: testuser
    key: C:\\keys\\id_rsa

logs:
  - remote_path: /var/log/app.log
    timestamp_format: "%Y-%m-%d %H:%M:%S"

time:
  buffer_seconds: 0

output:
  root: {output_root}

connection:
  timeout: 1
  retry: 1
"""


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(MAIN), *args],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


@pytest.fixture
def fast_settings(tmp_path):
    backup = SETTINGS.read_text(encoding="utf-8") if SETTINGS.exists() else None
    output_root = str(tmp_path / "evidence").replace("\\", "\\\\")
    SETTINGS.write_text(
        FAST_SETTINGS.format(output_root=output_root),
        encoding="utf-8",
    )
    yield
    if backup is not None:
        SETTINGS.write_text(backup, encoding="utf-8")
    elif SETTINGS.exists():
        SETTINGS.unlink()


@pytest.fixture
def clean_state():
    if STATE.exists():
        STATE.unlink()
    yield
    if STATE.exists():
        STATE.unlink()


def test_start_creates_state(fast_settings, clean_state):
    result = _run("start")
    assert result.returncode == 0
    assert STATE.exists()
    assert "開始時刻を記録" in result.stdout


def test_stop_without_start_fails(fast_settings, clean_state):
    result = _run("stop")
    assert result.returncode == 1
    assert "start が実行されていません" in result.stderr


def test_stop_clears_state_even_on_ssh_failure(fast_settings, clean_state):
    _run("start")
    result = _run("stop")
    assert result.returncode == 1
    assert not STATE.exists()
    assert "SSH" in result.stderr


def test_range_rejects_inverted_period(fast_settings, clean_state):
    result = _run("range", "--from", "2026-05-21 19:00:00", "--to", "2026-05-21 18:00:00")
    assert result.returncode == 1
    assert "--from は --to より前" in result.stderr

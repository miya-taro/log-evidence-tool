from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from path_utils import remote_path_to_local_name


def test_basename_collision_avoided():
    a = remote_path_to_local_name("/var/log/app.log")
    b = remote_path_to_local_name("/opt/foo/app.log")
    assert a == "var_log_app.log"
    assert b == "opt_foo_app.log"
    assert a != b


def test_strips_leading_slash():
    assert remote_path_to_local_name("/var/log/system.log") == "var_log_system.log"

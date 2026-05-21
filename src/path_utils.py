from __future__ import annotations


def remote_path_to_local_name(remote_path: str) -> str:
    """
    リモートパスをローカル保存用ファイル名に変換する。
    例: /var/log/app.log -> var_log_app.log（同名 basename の上書きを防ぐ）
    """
    normalized = remote_path.strip().replace("\\", "/")
    if normalized.startswith("/"):
        normalized = normalized[1:]
    local_name = normalized.replace("/", "_")
    return local_name or "unknown.log"

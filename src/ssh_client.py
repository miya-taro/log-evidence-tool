from __future__ import annotations

import logging
import time
from typing import Optional

import paramiko

from models import ConnectionConfig, HostConfig

logger = logging.getLogger(__name__)


class SSHClientWrapper:
    """paramiko SSHClient のラッパー。known_hosts 検証・タイムアウト・再試行を管理する。"""

    def __init__(self, host: HostConfig, connection: ConnectionConfig) -> None:
        self._host = host
        self._connection = connection
        self._client: Optional[paramiko.SSHClient] = None

    def connect(self) -> None:
        host = self._host
        conn = self._connection

        client = paramiko.SSHClient()
        client.load_system_host_keys()
        client.set_missing_host_key_policy(paramiko.RejectPolicy())

        last_error: Optional[Exception] = None
        for attempt in range(1, conn.retry + 1):
            try:
                logger.info(
                    "SSH接続試行 %d/%d: %s@%s:%d",
                    attempt,
                    conn.retry,
                    host.user,
                    host.address,
                    host.port,
                )
                client.connect(
                    hostname=host.address,
                    port=host.port,
                    username=host.user,
                    key_filename=host.key,
                    timeout=conn.timeout,
                    look_for_keys=False,
                    allow_agent=False,
                )
                logger.info("SSH接続成功: %s (%s)", host.display_name, host.address)
                self._client = client
                return
            except (
                paramiko.AuthenticationException,
                paramiko.BadHostKeyException,
            ) as e:
                raise RuntimeError(
                    f"SSH認証エラー [{host.display_name}]: {e}"
                ) from e
            except Exception as e:
                last_error = e
                logger.warning(
                    "SSH接続失敗 [%s] (試行 %d/%d): %s",
                    host.display_name,
                    attempt,
                    conn.retry,
                    e,
                )
                if attempt < conn.retry:
                    time.sleep(2)

        raise RuntimeError(
            f"SSH接続に失敗しました [{host.display_name}] ({conn.retry}回試行): {last_error}"
        )

    def open_sftp(self) -> paramiko.SFTPClient:
        if self._client is None:
            raise RuntimeError("SSH接続が確立されていません。connect() を呼び出してください。")
        return self._client.open_sftp()

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None
            logger.info("SSH接続をクローズしました [%s]", self._host.display_name)

    def __enter__(self) -> "SSHClientWrapper":
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

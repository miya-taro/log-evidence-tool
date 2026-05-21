#!/bin/bash
# WSL 側の試験環境セットアップ（Ubuntu）
set -euo pipefail

USER_NAME="$(whoami)"
LOG_DIR="${HOME}/log-test"
WIN_USER="${WIN_USER:-RTR-L}"
PUB_KEY="/mnt/c/Users/${WIN_USER}/.ssh/id_ed25519.pub"

echo "==> user: ${USER_NAME}"

if ! command -v sshd >/dev/null 2>&1; then
  echo "==> openssh-server をインストールします（sudo パスワードが必要）"
  sudo apt-get update -qq
  sudo DEBIAN_FRONTEND=noninteractive apt-get install -y openssh-server
fi

echo "==> SSH 起動"
sudo service ssh start 2>/dev/null || sudo systemctl start ssh

mkdir -p "${LOG_DIR}"
cat > "${LOG_DIR}/app.log" << 'EOF'
2026-05-21 19:00:00 INFO wsl test start
2026-05-21 19:15:00 INFO wsl test middle
2026-05-21 19:30:00 INFO wsl test end
EOF

mkdir -p "${HOME}/.ssh"
chmod 700 "${HOME}/.ssh"
touch "${HOME}/.ssh/authorized_keys"
chmod 600 "${HOME}/.ssh/authorized_keys"

if [[ -f "${PUB_KEY}" ]]; then
  if ! grep -qF "$(cat "${PUB_KEY}")" "${HOME}/.ssh/authorized_keys" 2>/dev/null; then
    cat "${PUB_KEY}" >> "${HOME}/.ssh/authorized_keys"
    echo "==> 公開鍵を authorized_keys に追加: ${PUB_KEY}"
  else
    echo "==> 公開鍵は既に登録済み"
  fi
else
  echo "WARN: ${PUB_KEY} がありません。Windows で ssh-keygen を実行してください。"
fi

IP="$(hostname -I | awk '{print $1}')"
echo ""
echo "セットアップ完了"
echo "  WSL IP      : ${IP}"
echo "  SSH user    : ${USER_NAME}"
echo "  ログ        : ${LOG_DIR}/app.log"
echo "  次: Windows で settings.yaml の address を ${IP} に設定して range/stop を実行"

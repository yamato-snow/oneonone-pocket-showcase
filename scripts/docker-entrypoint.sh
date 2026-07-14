#!/bin/sh
set -e

echo "Container started"

# Named volume が空の場合、依存関係をインストール
if [ ! -f /app/.venv/bin/uvicorn ]; then
    echo "Installing dependencies..."
    uv sync --no-install-project
fi

# 引数があればそれを実行、なければデフォルトコマンド
exec "$@"

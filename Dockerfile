# syntax=docker.io/docker/dockerfile:1

# ==============================================================================
# MVP Boost - Dockerfile (uv + pyproject.toml)
# High-performance Python package management with uv
# ==============================================================================

# ==============================================================================
# Base Stage
# ==============================================================================
FROM python:3.12-slim AS base

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH="/app" \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

# ==============================================================================
# Builder Stage - uv で依存関係インストール
# ==============================================================================
FROM base AS builder

# uv をインストール
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 依存関係ファイルをコピー
COPY pyproject.toml uv.lock* ./

# 依存関係をインストール
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --no-dev --no-install-project

# ==============================================================================
# Development Stage
# ==============================================================================
FROM base AS development

# uv をインストール
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Node.js LTS をインストール（Claude Code用）
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    curl \
    ca-certificates \
    gnupg \
    && mkdir -p /etc/apt/keyrings \
    && curl -fsSL https://deb.nodesource.com/gpgkey/nodesource-repo.gpg.key | gpg --dearmor -o /etc/apt/keyrings/nodesource.gpg \
    && echo "deb [signed-by=/etc/apt/keyrings/nodesource.gpg] https://deb.nodesource.com/node_22.x nodistro main" | tee /etc/apt/sources.list.d/nodesource.list \
    && apt-get update \
    && apt-get install -y nodejs \
    && rm -rf /var/lib/apt/lists/*

# 仮想環境をコピー
COPY --from=builder /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH"

# 依存関係ファイルをコピー
COPY pyproject.toml uv.lock* ./

# 開発依存もインストール
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --no-install-project

# Entrypoint スクリプト（先にコピーして実行権限付与）
COPY scripts/docker-entrypoint.sh /usr/local/bin/
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

# ソースコードをコピー（開発時はvolume mountで上書き）
COPY . .

EXPOSE 8000

ENTRYPOINT ["docker-entrypoint.sh"]
# 開発サーバー（ホットリロード有効）
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

# ==============================================================================
# Production Stage - Cloud Run対応
# ==============================================================================
FROM base AS production

# セキュリティ: 非rootユーザー
RUN groupadd --system --gid 1001 appgroup && \
    useradd --system --uid 1001 --gid appgroup appuser

# 仮想環境をコピー
COPY --from=builder /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH"

# アプリケーションコードをコピー
COPY app ./app

# 所有権を変更
RUN chown -R appuser:appgroup /app

USER appuser

# Cloud Runは$PORT環境変数を使用（デフォルト8080）
EXPOSE 8080

# gunicorn + uvicorn workers で本番運用
CMD ["sh", "-c", "gunicorn app.main:app --bind 0.0.0.0:${PORT:-8080} --workers 2 --worker-class uvicorn.workers.UvicornWorker --timeout 120"]

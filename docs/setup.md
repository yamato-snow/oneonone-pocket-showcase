# セットアップガイド

MVP Boostの開発環境セットアップ手順です。

## 必要なツール

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) (Pythonパッケージマネージャー)
- Docker & Docker Compose (ローカルDB用)
- Firebase プロジェクト (認証用)
- Neon アカウント (本番DB用)

## クイックスタート

### 1. リポジトリのクローン

```bash
git clone https://github.com/yourname/mvp-boost.git
cd mvp-boost
```

### 2. uv のインストール

```bash
# macOS/Linux
curl -LsSf https://astral.sh/uv/install.sh | sh

# または Homebrew
brew install uv
```

### 3. 依存関係のインストール

```bash
# 仮想環境の作成と依存関係インストール
uv sync

# 開発依存関係も含める場合
uv sync --dev
```

### 4. 環境変数の設定

```bash
cp .env.example .env
```

`.env` を編集して必要な値を設定:

```env
# Firebase
FIREBASE_PROJECT_ID=your-project-id
FIREBASE_API_KEY=your-api-key
FIREBASE_AUTH_DOMAIN=your-project.firebaseapp.com
GOOGLE_APPLICATION_CREDENTIALS=./firebase-credentials.json

# Database (Neon or local)
NEON_DATABASE_URL=postgresql://user:pass@host/db

# LLM
OPENAI_API_KEY=sk-...
GOOGLE_AI_API_KEY=...
LLM_PROVIDER=openai

# App
SECRET_KEY=your-secret-key
ENVIRONMENT=development
DEBUG=true
```

### 5. Firebase 認証情報

1. [Firebase Console](https://console.firebase.google.com/) でプロジェクトを作成
2. 「プロジェクトの設定」→「サービスアカウント」→「新しい秘密鍵を生成」
3. ダウンロードしたJSONを `firebase-credentials.json` としてプロジェクトルートに配置

### 6. データベースのセットアップ

**ローカル開発 (Docker):**
```bash
docker compose up -d db
```

**Neon (本番/ステージング):**
1. [Neon Console](https://console.neon.tech/) でプロジェクト作成
2. 接続文字列を `NEON_DATABASE_URL` に設定

### 7. マイグレーション

**Dev Container内（推奨）:**
```bash
# uv sync後、直接実行可能
alembic upgrade head
```

**Docker Compose経由:**
```bash
docker compose exec app alembic upgrade head
```

### 8. 開発サーバー起動

**Docker Compose (推奨):**
```bash
docker compose up
```

**直接起動（非推奨 - 緊急デバッグ専用）:**

> **⚠️ 重要**: この方法は緊急のデバッグ専用です。通常開発では**必ず Dev Container を使用**してください。ローカルに `.venv` を作成しないでください。

```bash
# 緊急時のみ使用
uvicorn app.main:app --reload
```

アクセス（41xx ブロック方式）:
- アプリ: http://localhost:4100
- API Docs: http://localhost:4100/docs
- Admin: http://localhost:4100/admin

> ポート割り振りルールの詳細は [project-naming.md](project-naming.md) を参照。

## VS Code Dev Container

### 初回セットアップ

1. VS Code で「Dev Containers」拡張機能をインストール
2. `Ctrl+Shift+P` → 「Dev Containers: Reopen in Container」
3. 自動的に環境がセットアップされます

### リビルド

Dockerfile や devcontainer.json を変更した場合、コンテナのリビルドが必要です。

```
Ctrl+Shift+P → 「Dev Containers: Rebuild Container」
```

キャッシュを使わず完全にリビルドする場合:
```
Ctrl+Shift+P → 「Dev Containers: Rebuild Container Without Cache」
```

**リビルドが必要なケース:**
- `Dockerfile` を変更した
- `.devcontainer/devcontainer.json` を変更した
- `pyproject.toml` の依存関係を大幅に変更した
- コンテナ内の環境が壊れた

## トラブルシューティング

### uv sync が失敗する

```bash
# キャッシュをクリア
uv cache clean
uv sync --refresh
```

### DB接続エラー

```bash
# Dockerが起動しているか確認
docker compose ps

# 接続テスト
python -c "from app.core.database import engine; print('OK')"
```

### Firebase認証エラー

- `GOOGLE_APPLICATION_CREDENTIALS` のパスが正しいか確認
- JSONファイルのパーミッションを確認

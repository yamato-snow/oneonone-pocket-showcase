# 1on1ポケット（ポートフォリオ公開版）

> 小規模事業者向け1on1支援ツール — 社員のコンディション管理とAIによる1on1質問提案

**このリポジトリについて**: これは非公開で開発・運用しているプロダクト「1on1ポケット」から、
ソースコードとドキュメントを抜粋して公開用に再構成したショーケースです。
実運用環境の設定値・認証情報・顧客データは一切含まれていません。
コミット履歴も意図的に持ち込んでいません（新規リポジトリとして構成）。

## 誰が・どの用途で使うか

- **想定ユーザー**: 従業員数十名以下の小規模事業者の社長・管理者
- **課題**: 人材育成や1on1に十分な時間を割けない、「何を聞けばいいか分からない」、既存の1on1ツールは高額
- **解決策**: 社員が週次でコンディション（体調・気分）を報告 → 社長は不調の兆候を早期に把握 → AIが1on1で使える質問を自動提案し、短時間で質の高い1on1を実施できるようにする

## アーキテクチャ

```mermaid
flowchart TB
    subgraph Client["ブラウザ"]
        UI[HTMX + Jinja2 テンプレート]
    end

    subgraph CloudRun["Cloud Run（GCP）"]
        App["FastAPI アプリケーション"]
        Admin["SQLAdmin 管理画面 (/admin)"]
    end

    subgraph External["外部サービス"]
        Firebase["Firebase Authentication"]
        Neon["Neon PostgreSQL"]
        LLM["OpenAI / Google Gemini"]
        Notif["LINE Messaging API / SendGrid"]
    end

    UI -- "HTMXリクエスト (部分HTML)" --> App
    App -- "IDトークン検証" --> Firebase
    App -- "SQLAlchemy 2.0 (async / asyncpg)" --> Neon
    App -- "1on1質問生成" --> LLM
    App -- "コンディション通知" --> Notif
    App --> Admin
```

- **サーバーサイドレンダリング + HTMX**: ページ遷移やフォーム送信のたびに部分HTMLを返し、フロントに重いJSフレームワークを持ち込まない構成
- **認証**: ブラウザで Firebase Auth によりログイン → IDトークンを HTMX の `hx-headers` に載せて送信 → FastAPI 側で Firebase Admin SDK がトークンを検証し、依存性注入でユーザー情報を渡す
- **データ層**: マルチテナント設計（Company を頂点に Boss / Employee / Condition / OneOnOne が紐づく）。Neon PostgreSQL に SQLAlchemy 2.0 の非同期エンジン（asyncpg）で接続
- **デプロイ**: Docker マルチステージビルドで作成したイメージを Cloud Run にデプロイ（`infra/cloudbuild.yaml`, `infra/deploy.sh` 参照）

## 技術的な見どころ

### 1. Docker マルチステージビルド

`Dockerfile` は `base → builder → development / production` の4ステージ構成。

- `builder`: `python:3.12-slim` 上で `uv sync --no-dev --no-install-project` により依存関係だけを先にインストールし、レイヤーキャッシュを効かせる
- `development`: Node.js（Claude Code用）や dev 依存を含むフルセット。ホットリロード付き `uvicorn --reload` で起動
- `production`: 非rootユーザー（`appuser`）で実行し、アプリコードのみをコピーした最小イメージ。`gunicorn` + `uvicorn.workers.UvicornWorker` で Cloud Run の `$PORT` に対応
- このリポジトリで実際に `docker build --target production` を実行し、イメージのビルドとコンテナ起動（`gunicorn` の起動ログ・アプリ起動完了ログ）まで確認済み

### 2. 非同期 SQLAlchemy 2.0 によるDB設計

- `app/models/` にマルチテナント構成のモデルを定義（`Company` → `Subscription` / `Boss` / `Employee` → `Condition` / `OneOnOne`）
- `asyncpg` ドライバ + Alembic による非同期マイグレーション管理（`alembic/`）
- Neon の接続文字列を asyncpg 用に変換するロジックや、プレースホルダーURLをローカルDBにフォールバックさせる仕組みを `app/config.py` に実装

### 3. Firebase Authentication の統合

- `app/core/firebase_auth.py` / `app/services/auth_service.py` で、Firebase IDトークンの検証とロールベースアクセス制御（`system_admin` / `boss` / `employee`）を実装
- 開発環境では `DEV_MASTER_KEY` によりFirebase認証をバイパスするCookieベースの開発用ログインを用意し、ローカル開発を高速化

### 4. HTMX によるSPAを使わない構成判断

- Reactなどのフロントエンドフレームワークを採用せず、Jinja2 + HTMX でサーバーサイドレンダリング
- `jinja2-fragments` を使い、HTMXリクエストには画面全体ではなく必要な部分HTMLのみを返す
- 詳細パターンは `docs/htmx-guide.md` にまとめている

## 技術スタック

| カテゴリ | 技術 |
|---------|------|
| バックエンド | FastAPI + Uvicorn + Gunicorn |
| フロントエンド | HTMX 2.0 + Bootstrap 5 (CDN) + Alpine.js |
| テンプレート | Jinja2 + jinja2-fragments |
| 認証 | Firebase Authentication |
| データベース | Neon PostgreSQL + SQLAlchemy 2.0 (async) + Alembic |
| 管理画面 | SQLAdmin |
| 通知 | LINE Messaging API + SendGrid |
| LLM | OpenAI / Google Gemini（マルチプロバイダー） |
| パッケージ管理 | uv + pyproject.toml |
| リンター | Ruff |
| デプロイ | Docker（マルチステージ）+ Cloud Run（GCP） |

## ローカル起動手順

### 前提条件

- Docker Desktop（または互換のDockerランタイム）
- Firebase プロジェクト（認証を使う場合）
- Neon PostgreSQL アカウント（本番相当のDBを使う場合。ローカル開発は同梱のPostgreSQLコンテナで代替可能）
- OpenAI または Google AI の APIキー（AI機能を使う場合）

### 手順

```bash
git clone <このリポジトリ>
cd oneonone-pocket-showcase

# 環境変数を設定（内容はこのREADMEの「環境変数」セクションを参照して .env を作成）
cp .env.example .env   # .env.example がない場合は下記の環境変数一覧を元に作成してください
# .env を編集してAPIキー等を設定

# Docker Compose で起動
docker compose up
```

- 開発サーバー: http://localhost:4100
- API ドキュメント: http://localhost:4100/docs
- 管理画面: http://localhost:4100/admin

> **注記**: 本ショーケースリポジトリでは `docker build --target production .` によるイメージビルドとコンテナ起動（アプリケーション起動ログの確認）まで動作確認済みです。
> `docker compose up` によるフル起動（DB・Firebase連携含む）は、実際の Neon/Firebase の認証情報を用意した環境でのみ確認できるため未実施です。誇張せず事実として明記します。

### 環境変数

| 変数 | 説明 |
|------|------|
| `SECRET_KEY` | セッション暗号化キー（必須） |
| `ALLOWED_ORIGINS` | CORS許可オリジン（カンマ区切り） |
| `NEON_DATABASE_URL` | Neon PostgreSQL接続文字列 |
| `FIREBASE_PROJECT_ID` | FirebaseプロジェクトID |
| `FIREBASE_API_KEY` | Firebase APIキー（フロントエンド用） |
| `GOOGLE_APPLICATION_CREDENTIALS` | サービスアカウントJSONパス |
| `LLM_PROVIDER` | デフォルトLLM（openai/gemini） |
| `OPENAI_API_KEY` | OpenAI APIキー |
| `GOOGLE_AI_API_KEY` | Google AI APIキー |
| `LINE_CHANNEL_ACCESS_TOKEN` | LINE通知用トークン |
| `LINE_CHANNEL_SECRET` | LINEチャネルシークレット |
| `SENDGRID_API_KEY` | SendGrid APIキー |
| `SENDGRID_FROM_EMAIL` | 送信元メールアドレス |
| `ADMIN_EMAIL` | 初期管理者メールアドレス |
| `ADMIN_PASSWORD` | 初期管理者パスワード |

すべてダミー値で問題ありません（ローカルのDocker Composeで起動するだけであれば `NEON_DATABASE_URL` 等は未設定でもローカルPostgreSQLにフォールバックします）。

## ディレクトリ構造

```
.
├── app/
│   ├── core/           # Database, Admin, Firebase Auth
│   ├── models/         # SQLAlchemy Models（Company/Subscription/SystemAdmin/Boss/Employee/Condition/OneOnOne）
│   ├── schemas/        # Pydantic Schemas
│   ├── routers/        # FastAPI Routers（pages/auth/employees/conditions/one_on_ones/settings/system_admin/employee_portal）
│   ├── services/       # ビジネスロジック（llm.py, auth_service.py, ai_questions.py, notification.py）
│   ├── templates/      # Jinja2 + HTMX
│   └── static/         # CSS
├── alembic/            # DBマイグレーション
├── docs/               # 技術ドキュメント（アーキテクチャ、HTMX、テスト、デプロイ等）
├── infra/              # Cloud Build / デプロイスクリプト
├── tests/              # pytest テスト
├── docker-compose.yml
├── Dockerfile
└── pyproject.toml
```

## テスト

```bash
docker compose exec app pytest tests/ -v
```

## ライセンス

MIT License（[LICENSE](./LICENSE)）

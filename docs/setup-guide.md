# 1on1ポケット セットアップガイド

このドキュメントでは、1on1ポケットを動かすために必要な各種サービスの設定手順をまとめています。

---

## 目次

1. [クイックスタート（開発モード）](#クイックスタート開発モード)
2. [Neon PostgreSQL](#neon-postgresql)
3. [Firebase Authentication](#firebase-authentication)
4. [Google Gemini API（AI質問生成）](#google-gemini-apiai質問生成)
5. [LINE Messaging API（通知）](#line-messaging-api通知)
6. [SendGrid（メール通知）](#sendgridメール通知)
7. [GCP Cloud Run（本番デプロイ）](#gcp-cloud-run本番デプロイ)
8. [環境変数一覧](#環境変数一覧)

---

## クイックスタート（開発モード）

Firebase設定なしで開発を始めたい場合は、開発用マスターキーを使用できます。

### 1. .env ファイルを作成

```bash
# .env.example をコピー
cp .env.example .env
```

最小構成の .env:

```bash
# 基本設定
ENVIRONMENT=development
SECRET_KEY=your-secret-key-here

# 開発用マスターキー（Firebase認証をバイパス）
DEV_MASTER_KEY=dev-secret-key-12345
DEV_USER_EMAIL=dev@example.com
DEV_USER_ROLE=boss

# データベース（ローカルDBを使用する場合はNEON_DATABASE_URLをコメントアウト）
# NEON_DATABASE_URL=postgresql://user:password@host/dbname
POSTGRES_HOST=db
POSTGRES_DB=oneonone_pocket

# AI質問生成（オプション）
GOOGLE_AI_API_KEY=your-gemini-key
LLM_PROVIDER=gemini
```

### 2. Docker Compose で起動

```bash
docker compose up -d
```

### 3. マイグレーションと初期データ投入

```bash
docker compose exec app alembic upgrade head
docker compose exec app python scripts/seed_dev_data.py
```

### 4. ブラウザでアクセス

http://localhost:4100/dev/login にアクセスしてログイン

### 開発用ログイン方法

**方法1: ブラウザから**
```
http://localhost:4100/dev/login
```
マスターキーを入力してログイン。

**方法2: curl でAPI直接アクセス**
```bash
curl -H "X-Dev-Master-Key: dev-secret-key-12345" \
     -H "X-Dev-User-Role: boss" \
     http://localhost:4100/api/v1/conditions/summary
```

**方法3: HTMX ヘッダー設定**
```javascript
// ブラウザのコンソールで実行
document.body.setAttribute('hx-headers', JSON.stringify({
    'X-Dev-Master-Key': 'dev-secret-key-12345',
    'X-Dev-User-Role': 'boss'
}));
```

### 開発用ヘッダー

| ヘッダー | 説明 | 例 |
|---------|------|-----|
| `X-Dev-Master-Key` | マスターキー（必須） | `dev-secret-key-12345` |
| `X-Dev-User-Role` | ロール | `boss`, `employee`, `system_admin` |
| `X-Dev-User-Email` | メールアドレス | `dev@example.com` |

---

## Neon PostgreSQL

Neonはサーバーレスの PostgreSQL サービスです。無料枠で十分に開発可能。

### セットアップ手順

1. **アカウント作成**
   - https://console.neon.tech/ にアクセス
   - GitHub または Email でサインアップ

2. **プロジェクト作成**
   - 「New Project」をクリック
   - プロジェクト名を入力（例: `oneonone-pocket`）
   - リージョン選択: **Asia Pacific (Singapore)** 推奨
   - 「Create Project」をクリック

3. **接続文字列を取得**
   - Dashboard → Connection Details
   - 「Connection string」をコピー
   - 形式: `postgresql://user:password@ep-xxx.ap-southeast-1.aws.neon.tech/oneonone_pocket`

4. **.env に設定**
   ```bash
   NEON_DATABASE_URL=postgresql://user:password@ep-xxx.ap-southeast-1.aws.neon.tech/oneonone_pocket
   ```

### マイグレーションと初期データ投入

```bash
# Dev Container 内で
alembic upgrade head
python scripts/seed_dev_data.py

# または Docker Compose から
docker compose exec app alembic upgrade head
docker compose exec app python scripts/seed_dev_data.py
```

**重要**: 初回起動時は必ずマイグレーションと初期データ投入を実行してください。
これを行わないと500エラーが発生します。

### ローカル PostgreSQL を使う場合

Neon を使わずにローカルの PostgreSQL を使う場合:

```bash
# .env
# NEON_DATABASE_URL は設定しない（コメントアウト）
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_HOST=db
POSTGRES_PORT=5432
POSTGRES_DB=oneonone_pocket
```

```bash
# Docker Compose で起動
docker compose up -d db
```

---

## Firebase Authentication

Firebase Authentication はユーザー認証を提供します。

### セットアップ手順

1. **Firebase プロジェクト作成**
   - https://console.firebase.google.com/ にアクセス
   - 「プロジェクトを追加」をクリック
   - プロジェクト名を入力
   - Google Analytics は任意（不要なら無効化）

2. **Authentication を有効化**
   - 左メニュー → Authentication → 「始める」
   - Sign-in method タブ → 「メール/パスワード」を有効化
   - （オプション）Google サインインも有効化可能

3. **Web アプリを登録**
   - プロジェクト設定（歯車アイコン）→ 全般
   - 「アプリを追加」→ Web（</>アイコン）
   - アプリのニックネームを入力
   - 「アプリを登録」
   - 表示される設定値をメモ:
     - `apiKey`
     - `authDomain`
     - `projectId`
     - `storageBucket`

4. **サービスアカウント作成**
   - プロジェクト設定 → サービスアカウント
   - 「新しい秘密鍵を生成」をクリック
   - JSON ファイルがダウンロードされる
   - `firebase-credentials.json` としてプロジェクトルートに保存

5. **.env に設定**
   ```bash
   FIREBASE_PROJECT_ID=your-project-id
   FIREBASE_API_KEY=AIzaSy...
   FIREBASE_AUTH_DOMAIN=your-project.firebaseapp.com
   FIREBASE_STORAGE_BUCKET=your-project.appspot.com
   GOOGLE_APPLICATION_CREDENTIALS=./firebase-credentials.json
   ```

### 重要なファイル

```
oneonone-pocket/
├── firebase-credentials.json  ← サービスアカウントJSON（.gitignore済み）
├── .env                       ← Firebase設定値
└── app/
    └── templates/
        └── pages/
            └── login.html     ← Firebase Auth UI
```

---

## Google Gemini API（AI質問生成）

1on1の質問提案に使用する生成AIのAPIです。

### セットアップ手順

1. **API キー取得**
   - https://aistudio.google.com/app/apikey にアクセス
   - Google アカウントでログイン
   - 「Get API key」→「Create API key in new project」
   - 生成されたAPIキーをコピー

2. **.env に設定**
   ```bash
   GOOGLE_AI_API_KEY=AIzaSy...
   GOOGLE_AI_MODEL=gemini-2.0-flash
   LLM_PROVIDER=gemini
   ```

### OpenAI を使う場合

Gemini の代わりに OpenAI を使用することも可能:

```bash
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-6-luna
LLM_PROVIDER=openai
```

### 料金

- **Gemini**: 無料枠あり（1日あたりのリクエスト数制限）
- **OpenAI**: 従量課金（gpt-6-luna は100万トークンあたり入力 $0.10・出力 $0.50。推論に使うトークンも出力として課金）

---

## LINE Messaging API（通知）

社員の不調時に社長へLINE通知を送信します。

### セットアップ手順

1. **LINE Developers アカウント作成**
   - https://developers.line.biz/ にアクセス
   - LINE アカウントでログイン

2. **プロバイダー作成**
   - コンソール → 「新規プロバイダー作成」
   - プロバイダー名を入力（例: `1on1ポケット`）

3. **Messaging API チャネル作成**
   - プロバイダー → 「新規チャネル作成」
   - 「Messaging API」を選択
   - 必要事項を入力して作成

4. **認証情報を取得**
   - チャネル基本設定 → 「チャネルシークレット」をコピー
   - Messaging API設定 → 「チャネルアクセストークン（長期）」を発行してコピー

5. **.env に設定**
   ```bash
   LINE_CHANNEL_ACCESS_TOKEN=your-channel-access-token
   LINE_CHANNEL_SECRET=your-channel-secret
   ```

### Webhook 設定（本番環境）

本番環境では Webhook URL を設定:
```
https://your-domain.com/api/v1/webhooks/line
```

### LINE 未設定時の動作

LINE が未設定の場合、自動的にメール通知にフォールバックします。

---

## SendGrid（メール通知）

招待メールや通知メールの送信に使用します。

### セットアップ手順

1. **アカウント作成**
   - https://sendgrid.com/ にアクセス
   - 無料アカウントを作成（1日100通まで無料）

2. **API キー作成**
   - Settings → API Keys → 「Create API Key」
   - API Key Name を入力
   - Permissions: 「Restricted Access」を選択
   - 「Mail Send」のみ Full Access に設定
   - 「Create & View」をクリック
   - 表示されたAPIキーをコピー（一度しか表示されない）

3. **.env に設定**
   ```bash
   SENDGRID_API_KEY=SG.xxxxx
   SENDGRID_FROM_EMAIL=noreply@yourdomain.com
   SENDGRID_FROM_NAME=1on1ポケット
   ```

### Sender Authentication（独自ドメイン使用時）

独自ドメインからメールを送信する場合:

1. Settings → Sender Authentication
2. 「Authenticate Your Domain」を選択
3. DNS レコードを設定

Gmail等の個人メールを送信元にする場合は「Single Sender Verification」で対応可能。

---

## GCP Cloud Run（本番デプロイ）

### 前提条件

- Google Cloud アカウント
- gcloud CLI インストール済み
- Docker インストール済み

### セットアップ手順

1. **gcloud CLI 認証**
   ```bash
   gcloud auth login
   gcloud config set project YOUR_PROJECT_ID
   ```

2. **必要な API を有効化**
   ```bash
   gcloud services enable run.googleapis.com
   gcloud services enable cloudbuild.googleapis.com
   gcloud services enable secretmanager.googleapis.com
   ```

3. **Secret Manager にシークレットを登録**
   ```bash
   # データベース接続文字列
   echo -n "postgresql://..." | gcloud secrets create NEON_DATABASE_URL --data-file=-

   # Firebase 認証情報
   gcloud secrets create FIREBASE_CREDENTIALS --data-file=firebase-credentials.json

   # その他のシークレット
   echo -n "your-api-key" | gcloud secrets create OPENAI_API_KEY --data-file=-
   echo -n "your-line-token" | gcloud secrets create LINE_CHANNEL_ACCESS_TOKEN --data-file=-
   echo -n "SG.xxx" | gcloud secrets create SENDGRID_API_KEY --data-file=-
   ```

4. **デプロイ**
   ```bash
   ./deploy.sh
   ```

### Cloud Run 環境変数

Cloud Run では環境変数を以下のように設定:

- シークレット: Secret Manager から参照
- 通常の設定値: Cloud Run の環境変数として直接設定

---

## 環境変数一覧

| 変数名 | 必須 | 説明 | 例 |
|--------|------|------|-----|
| **基本設定** ||||
| `ENVIRONMENT` | ✓ | 環境 | `development`, `production` |
| `SECRET_KEY` | ✓ | セッション暗号化キー | ランダム文字列 |
| `DEBUG` | | デバッグモード | `true`, `false` |
| **開発用** ||||
| `DEV_MASTER_KEY` | | 開発用マスターキー | `dev-secret-key-12345` |
| `DEV_USER_EMAIL` | | 開発用メール | `dev@example.com` |
| `DEV_USER_ROLE` | | 開発用ロール | `boss`, `employee` |
| **データベース** ||||
| `NEON_DATABASE_URL` | ✓ | Neon接続文字列 | `postgresql://...` |
| **Firebase** ||||
| `FIREBASE_PROJECT_ID` | △ | プロジェクトID | `your-project` |
| `FIREBASE_API_KEY` | △ | APIキー | `AIzaSy...` |
| `FIREBASE_AUTH_DOMAIN` | △ | Auth ドメイン | `xxx.firebaseapp.com` |
| `GOOGLE_APPLICATION_CREDENTIALS` | △ | 認証JSONパス | `./firebase-credentials.json` |
| **AI/LLM** ||||
| `LLM_PROVIDER` | | プロバイダー | `gemini`, `openai` |
| `GOOGLE_AI_API_KEY` | △ | Gemini APIキー | `AIzaSy...` |
| `OPENAI_API_KEY` | △ | OpenAI APIキー | `sk-...` |
| **通知** ||||
| `LINE_CHANNEL_ACCESS_TOKEN` | | LINE トークン | |
| `LINE_CHANNEL_SECRET` | | LINE シークレット | |
| `SENDGRID_API_KEY` | | SendGrid APIキー | `SG.xxx` |
| `SENDGRID_FROM_EMAIL` | | 送信元メール | `noreply@example.com` |

△ = 開発モード（DEV_MASTER_KEY設定時）では省略可能

---

## トラブルシューティング

### 500 エラーが発生する

**確認事項:**
1. マイグレーションを実行したか
   ```bash
   docker compose exec app alembic upgrade head
   ```
2. 初期データを投入したか
   ```bash
   docker compose exec app python scripts/seed_dev_data.py
   ```
3. サーバーを再起動したか
   ```bash
   docker compose restart app
   ```

### Firebase 認証エラー

```
認証に失敗しました
```

**確認事項:**
- `firebase-credentials.json` が存在するか
- `FIREBASE_PROJECT_ID` が正しいか
- Firebase Console で Authentication が有効か

### データベース接続エラー

```
connection refused / timeout
```

**確認事項:**
- `NEON_DATABASE_URL` が正しいか（プレースホルダーのままになっていないか）
- Neon のプロジェクトが Active か
- ローカルDBを使う場合は `NEON_DATABASE_URL` をコメントアウト

### sslmode エラー

```
TypeError: connect() got an unexpected keyword argument 'sslmode'
```

**原因**: asyncpg は `sslmode` パラメータをサポートしていません。

**対処法**: ローカル開発の場合は `NEON_DATABASE_URL` をコメントアウトしてローカルDBを使用してください。
Neon URL は自動的に `sslmode` を `ssl` に変換されます。

### 開発モードが動かない

```
X-Dev-Master-Key ヘッダーが無視される
```

**確認事項:**
- `ENVIRONMENT=development` になっているか
- `DEV_MASTER_KEY` が設定されているか
- サーバーを再起動したか

---

## 関連ドキュメント

- [アーキテクチャ概要](./architecture.md)
- [テスト実行ガイド](./testing-guide.md)
- [デプロイガイド](./deployment-guide.md)
- [HTMX パターン集](./htmx-guide.md)

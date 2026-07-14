# デプロイガイド

MVP BoostをGoogle Cloud Runにデプロイする手順です。

## 概要

```
ローカル開発 → Docker Build → Container Registry → Cloud Run
                                      ↓
                              Secret Manager（機密情報）
```

---

## 1. 前提条件

### 必要なツール

```bash
# Google Cloud CLI
brew install google-cloud-sdk

# Docker
brew install --cask docker

# 認証
gcloud auth login
gcloud config set project YOUR_PROJECT_ID
```

### 必要なAPI有効化

```bash
gcloud services enable \
  run.googleapis.com \
  containerregistry.googleapis.com \
  secretmanager.googleapis.com
```

---

## 2. Secret Manager 設定

### シークレットの作成

```bash
# データベースURL
echo -n "postgresql://user:pass@host/dbname?sslmode=require" | \
  gcloud secrets create neon-database-url --data-file=-

# OpenAI APIキー
echo -n "sk-your-openai-key" | \
  gcloud secrets create openai-api-key --data-file=-

# Google AI APIキー
echo -n "your-google-ai-key" | \
  gcloud secrets create google-ai-api-key --data-file=-

# Firebase設定
echo -n "your-firebase-project-id" | \
  gcloud secrets create firebase-project-id --data-file=-

echo -n "your-firebase-api-key" | \
  gcloud secrets create firebase-api-key --data-file=-

# アプリシークレットキー
python -c "import secrets; print(secrets.token_urlsafe(32))" | \
  gcloud secrets create app-secret-key --data-file=-

# CORS許可オリジン（本番ドメイン）
echo -n "https://your-domain.com,https://your-app.run.app" | \
  gcloud secrets create allowed-origins --data-file=-
```

### シークレットへのアクセス権限

```bash
# Cloud Runサービスアカウントにアクセス権を付与
PROJECT_NUMBER=$(gcloud projects describe YOUR_PROJECT_ID --format='value(projectNumber)')

gcloud secrets add-iam-policy-binding neon-database-url \
  --member="serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com" \
  --role="roles/secretmanager.secretAccessor"

# 他のシークレットにも同様に設定
```

---

## 3. Dockerイメージのビルド

### Dockerfileの確認

```dockerfile
# Dockerfile（抜粋）
FROM python:3.12-slim as production

WORKDIR /app

# uvでの依存関係インストール
COPY pyproject.toml uv.lock ./
RUN pip install uv && uv sync --frozen --no-dev

# アプリケーションコードをコピー
COPY app/ ./app/
COPY alembic/ ./alembic/
COPY alembic.ini ./

# 非rootユーザーで実行
RUN useradd -m appuser
USER appuser

# Cloud Runは$PORT環境変数を設定
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
```

### ローカルでのビルドテスト

```bash
# 本番イメージをビルド
docker build --target production -t mvp-boost:latest .

# ローカルで動作確認
docker run -p 8080:8080 \
  -e ENVIRONMENT=production \
  -e DEBUG=false \
  -e NEON_DATABASE_URL="your-db-url" \
  mvp-boost:latest
```

---

## 4. Container Registryへのプッシュ

```bash
# プロジェクト設定
PROJECT_ID="your-project-id"
IMAGE_NAME="gcr.io/${PROJECT_ID}/mvp-boost"

# Docker認証設定
gcloud auth configure-docker

# イメージをタグ付け
docker tag mvp-boost:latest ${IMAGE_NAME}:latest

# プッシュ
docker push ${IMAGE_NAME}:latest
```

---

## 5. Cloud Runへのデプロイ

### デプロイスクリプト

```bash
#!/bin/bash
# deploy.sh

PROJECT_ID="${GCP_PROJECT_ID:-your-project-id}"
REGION="${GCP_REGION:-asia-northeast1}"
SERVICE_NAME="${SERVICE_NAME:-mvp-boost}"
IMAGE_NAME="gcr.io/${PROJECT_ID}/${SERVICE_NAME}"

# ビルド & プッシュ
docker build --target production -t "${IMAGE_NAME}:latest" .
docker push "${IMAGE_NAME}:latest"

# デプロイ
gcloud run deploy "${SERVICE_NAME}" \
    --image "${IMAGE_NAME}:latest" \
    --region "${REGION}" \
    --platform managed \
    --allow-unauthenticated \
    --memory 512Mi \
    --cpu 1 \
    --min-instances 0 \
    --max-instances 10 \
    --timeout 300s \
    --set-env-vars "ENVIRONMENT=production,DEBUG=false" \
    --set-secrets "NEON_DATABASE_URL=neon-database-url:latest" \
    --set-secrets "OPENAI_API_KEY=openai-api-key:latest" \
    --set-secrets "GOOGLE_AI_API_KEY=google-ai-api-key:latest" \
    --set-secrets "FIREBASE_PROJECT_ID=firebase-project-id:latest" \
    --set-secrets "FIREBASE_API_KEY=firebase-api-key:latest" \
    --set-secrets "SECRET_KEY=app-secret-key:latest" \
    --set-secrets "ALLOWED_ORIGINS=allowed-origins:latest"
```

### デプロイ実行

```bash
# 環境変数を設定
export GCP_PROJECT_ID="your-project-id"
export GCP_REGION="asia-northeast1"

# デプロイ
./deploy.sh
```

---

## 6. デプロイ後の確認

### サービスURL取得

```bash
SERVICE_URL=$(gcloud run services describe mvp-boost \
  --region asia-northeast1 \
  --format 'value(status.url)')

echo "Service URL: ${SERVICE_URL}"
```

### ヘルスチェック

```bash
curl "${SERVICE_URL}/health"
# {"status": "ok", "environment": "production"}
```

### ログ確認

```bash
# リアルタイムログ
gcloud run services logs read mvp-boost --region asia-northeast1

# Cloud Logging（詳細）
gcloud logging read "resource.type=cloud_run_revision AND resource.labels.service_name=mvp-boost" \
  --limit 50
```

---

## 7. データベースマイグレーション

### Cloud Run Jobsでの実行

```bash
# マイグレーションジョブを作成
gcloud run jobs create mvp-boost-migrate \
    --image gcr.io/${PROJECT_ID}/mvp-boost:latest \
    --region asia-northeast1 \
    --set-secrets "NEON_DATABASE_URL=neon-database-url:latest" \
    --command "alembic" \
    --args "upgrade,head"

# ジョブ実行
gcloud run jobs execute mvp-boost-migrate --region asia-northeast1
```

### ローカルからの実行（開発時）

```bash
# Neon DBに直接接続してマイグレーション
NEON_DATABASE_URL="your-neon-url" alembic upgrade head
```

---

## 8. カスタムドメイン設定

### Cloud Runドメインマッピング

```bash
# ドメインマッピング作成
gcloud run domain-mappings create \
  --service mvp-boost \
  --domain your-domain.com \
  --region asia-northeast1
```

### DNSレコード設定

Cloud Runから提供されるDNSレコードをドメインプロバイダーで設定：

| タイプ | ホスト | 値 |
|--------|-------|-----|
| CNAME | @ | ghs.googlehosted.com |
| または A | @ | 提供されるIPアドレス |

### SSL証明書

Cloud Runは自動的にSSL証明書を発行・管理します。
設定後、数分〜数時間で有効になります。

---

## 9. CI/CD設定（GitHub Actions）

### ワークフロー例

```yaml
# .github/workflows/deploy.yml
name: Deploy to Cloud Run

on:
  push:
    branches: [main]

jobs:
  deploy:
    runs-on: ubuntu-latest

    steps:
      - uses: actions/checkout@v4

      - name: Authenticate to Google Cloud
        uses: google-github-actions/auth@v2
        with:
          credentials_json: ${{ secrets.GCP_SA_KEY }}

      - name: Set up Cloud SDK
        uses: google-github-actions/setup-gcloud@v2

      - name: Configure Docker
        run: gcloud auth configure-docker

      - name: Build and Push
        run: |
          docker build --target production -t gcr.io/${{ secrets.GCP_PROJECT_ID }}/mvp-boost:${{ github.sha }} .
          docker push gcr.io/${{ secrets.GCP_PROJECT_ID }}/mvp-boost:${{ github.sha }}

      - name: Deploy to Cloud Run
        run: |
          gcloud run deploy mvp-boost \
            --image gcr.io/${{ secrets.GCP_PROJECT_ID }}/mvp-boost:${{ github.sha }} \
            --region asia-northeast1 \
            --platform managed
```

### GitHub Secretsの設定

| Secret名 | 説明 |
|----------|------|
| `GCP_PROJECT_ID` | GCPプロジェクトID |
| `GCP_SA_KEY` | サービスアカウントキー（JSON） |

---

## 10. 監視とアラート

### Cloud Monitoring設定

```bash
# アラートポリシー作成（エラー率5%超過）
gcloud alpha monitoring policies create \
  --display-name="Cloud Run Error Rate Alert" \
  --condition-display-name="Error rate > 5%" \
  --condition-filter='resource.type="cloud_run_revision" AND metric.type="run.googleapis.com/request_count" AND metric.labels.response_code_class="5xx"'
```

### ログベースアラート

Cloud Console → Logging → ログベースのアラートを作成

---

## トラブルシューティング

### よくある問題

| 問題 | 原因 | 解決方法 |
|------|------|---------|
| コンテナ起動失敗 | ポート設定 | `$PORT` 環境変数を使用 |
| シークレットアクセス拒否 | 権限不足 | IAMポリシーを確認 |
| DBコネクション失敗 | VPC設定 | VPCコネクタを設定 |
| タイムアウト | 処理時間超過 | `--timeout` を増加 |

### デバッグコマンド

```bash
# サービス詳細
gcloud run services describe mvp-boost --region asia-northeast1

# リビジョン一覧
gcloud run revisions list --service mvp-boost --region asia-northeast1

# 失敗したリビジョンのログ
gcloud run revisions logs read REVISION_NAME --region asia-northeast1
```

---

## 関連ドキュメント

- [セットアップガイド](./setup.md)
- [Firebase設定ガイド](./firebase-setup.md)
- [Neon PostgreSQL設定](./neon-setup.md)
- [Cloud Run公式ドキュメント](https://cloud.google.com/run/docs)

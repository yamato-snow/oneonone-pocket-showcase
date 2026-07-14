# トラブルシューティング

よくある問題と解決策です。

## 開発環境

### uv sync が失敗する

**症状:**
```
error: Failed to resolve dependencies
```

**解決策:**
```bash
# キャッシュクリア
uv cache clean
uv sync --refresh
```

### Docker Compose が起動しない

**症状:**
```
Error: Cannot connect to the Docker daemon
```

**解決策:**
```bash
# Docker Desktop が起動しているか確認
docker info

# 再起動
docker compose down
docker compose up --build
```

### ホットリロードが効かない

**症状:**
ファイルを変更してもサーバーが再起動しない

**解決策:**
```bash
# volume mount が正しいか確認
docker compose config | grep volumes

# または直接起動
uvicorn app.main:app --reload
```

## Dev Container

### 「An error occurred setting up the container」エラー

**症状:**
VS Code で「Reopen in Container」時にエラーが発生

**解決策:**
1. コンテナの状態を確認
   ```bash
   docker ps -a
   docker logs mvp-boost-app
   ```
2. 「Restarting (127)」の場合は Volume 問題の可能性
3. 完全リビルド
   ```bash
   docker compose down -v
   docker compose build --no-cache
   docker compose up -d
   ```

### 「uvicorn: not found」エラー

**症状:**
コンテナが Restarting (127) 状態で起動しない

**原因:**
Named volume (`venv_data`) が空のまま起動した。Volume マウントにより Docker イメージ内の `.venv` が上書きされた可能性。

**解決策:**
```bash
# Named volume を削除して再作成
docker compose down -v
docker compose up --build
```

### コンテナ内で Claude Code CLI が使えない

**症状:**
```
bash: claude: command not found
```

**解決策:**
`postCreateCommand` が正しく実行されていない可能性。手動でインストール:
```bash
npm install -g @anthropic-ai/claude-code
```

詳細は [devcontainer-claude-cli-article.md](../devcontainer-claude-cli-article.md) を参照。

## データベース

### Neon接続エラー

**症状:**
```
Connection refused
SSL SYSCALL error
```

**解決策:**
1. 接続文字列に `?sslmode=require` があるか確認
2. Neon Console でプロジェクトが Active か確認
3. IPアドレス制限がないか確認

### マイグレーションエラー

**症状:**
```
Target database is not up to date
```

**解決策:**
```bash
# 現在のリビジョン確認
alembic current

# 最新に更新
alembic upgrade head
```

### テーブルが作成されない

**症状:**
マイグレーション実行してもテーブルがない

**解決策:**
```python
# models/__init__.py にインポートがあるか確認
from app.models.user import User
from app.models.item import Item
```

## 認証

### Firebase トークンエラー

**症状:**
```
Invalid ID token
Token has expired
```

**解決策:**
1. `GOOGLE_APPLICATION_CREDENTIALS` のパスを確認
2. Firebase Console でプロジェクト設定を確認
3. クライアント側でトークンを再取得

### 認証ヘッダーが送信されない

**症状:**
API呼び出しで401エラー

**解決策:**
```javascript
// base.html で hx-headers が設定されているか確認
document.body.setAttribute('hx-headers', JSON.stringify({
    'Authorization': `Bearer ${token}`
}))
```

## LLM

### OpenAI APIエラー

**症状:**
```
Error: 401 Unauthorized
```

**解決策:**
1. `OPENAI_API_KEY` が設定されているか確認
2. APIキーが有効か確認（OpenAI Dashboard）
3. 課金設定を確認

### Gemini APIエラー

**症状:**
```
google.api_core.exceptions.PermissionDenied
```

**解決策:**
1. `GOOGLE_AI_API_KEY` が設定されているか確認
2. Gemini APIが有効化されているか確認
3. リージョン制限を確認

### ストリーミングが動かない

**症状:**
レスポンスが一度に返ってくる

**解決策:**
```python
# StreamingResponse を使用しているか確認
from fastapi.responses import StreamingResponse

return StreamingResponse(
    generate(),
    media_type="text/event-stream"
)
```

## ストレージ (R2)

### アップロードエラー

**症状:**
```
NoSuchBucket
AccessDenied
```

**解決策:**
1. バケット名が正しいか確認
2. APIトークンの権限を確認
3. Account ID が正しいか確認

### 公開URLが機能しない

**症状:**
アップロードは成功するがURLにアクセスできない

**解決策:**
1. バケットの Public access を確認
2. カスタムドメインの DNS 設定を確認
3. CORS 設定を確認

## デプロイ (Cloud Run)

### ビルドエラー

**症状:**
```
ERROR: failed to build
```

**解決策:**
```bash
# ローカルでビルドテスト
docker build -t test --target production .
docker run -p 8080:8080 test
```

### 環境変数が読めない

**症状:**
本番で設定が反映されない

**解決策:**
```bash
# シークレットを使用
gcloud run deploy myapp \
  --set-secrets="OPENAI_API_KEY=openai-key:latest"
```

### メモリ不足

**症状:**
```
Container exceeded memory limit
```

**解決策:**
```bash
gcloud run deploy myapp \
  --memory 512Mi  # または 1Gi
```

## パフォーマンス

### レスポンスが遅い

**チェックポイント:**
1. N+1クエリがないか
2. 適切なインデックスがあるか
3. 接続プール設定

```python
# N+1を避ける
from sqlalchemy.orm import selectinload

stmt = select(Item).options(selectinload(Item.user))
```

### メモリリーク

**症状:**
時間とともにメモリ使用量が増加

**解決策:**
1. セッションが正しくクローズされているか
2. 大きなオブジェクトがキャッシュされていないか
3. `gc.collect()` を定期的に呼ぶ

## ログ

### デバッグ情報を見る

```python
# SQLAlchemy のクエリログ
engine = create_async_engine(url, echo=True)

# uvicorn のログレベル
uvicorn app.main:app --log-level debug
```

### 本番ログ

```bash
# Cloud Run のログ
gcloud run logs read --service myapp

# リアルタイム
gcloud run logs tail --service myapp
```

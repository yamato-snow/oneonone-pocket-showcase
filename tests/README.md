# Test Suite

FastAPI + HTMX + PostgreSQL + AI プロジェクトの包括的なテストスイート。

> **関連ドキュメント**: テスト実行の概要は [docs/testing-guide.md](../docs/testing-guide.md) を参照してください。
> このファイルはテストの詳細な仕様とテストケース一覧を記載しています。

## テスト概要

| ファイル | テストクラス | テスト数 | 説明 |
|---------|-------------|---------|------|
| test_health.py | - | 3 | ヘルスチェックエンドポイント |
| test_pages.py | 8 | 26 | HTMLページ、HTMX、セキュリティ、アクセシビリティ |
| test_api.py | 4 | 21 | CRUD API、バリデーション、エラーハンドリング |
| test_ai.py | 5 | 20 | AIチャット、会話管理、エラーハンドリング |
| test_security.py | 5 | 20 | 認証、認可、セキュリティ対策 |
| test_upload.py | 5 | 22 | ファイルアップロード、MIME検証、サニタイゼーション |

**合計**: 27 クラス, 112 テスト

## テスト実行方法

### Dev Container内（推奨）

```bash
# 全テスト実行
pytest tests/ -v

# 特定のテストファイル
pytest tests/test_security.py -v

# 特定のテストクラス
pytest tests/test_security.py::TestAuthentication -v

# 特定のテストメソッド
pytest tests/test_security.py::TestAuthentication::test_endpoint_requires_auth -v

# カバレッジ付き
pytest tests/ --cov=app --cov-report=html

# 失敗したテストのみ再実行
pytest tests/ --lf

# 詳細な出力
pytest tests/ -vv -s
```

### Docker Compose経由

```bash
# コンテナ起動
docker compose up -d

# テスト実行
docker compose exec app pytest tests/ -v

# カバレッジ付き
docker compose exec app pytest tests/ --cov=app --cov-report=html

# コンテナ停止
docker compose down
```

## テスト構成

### 1. test_health.py - ヘルスチェック
- ヘルスエンドポイントの基本動作
- レスポンス形式の検証
- 認証不要の確認

### 2. test_pages.py - ページとHTMX
**TestPublicPages**: 公開ページ（/, /login）※/signupは/loginにリダイレクト
**TestProtectedPages**: 認証必須ページ（/dashboard, /chat）
**TestHTMXComponents**: HTMXコンポーネント
**TestErrorPages**: 404、405エラー
**TestPageSecurity**: XSS、SQLインジェクション、パストラバーサル対策
**TestHTMXHeaders**: HX-Request、HX-Redirectヘッダー
**TestPagePerformance**: キャッシュヘッダー
**TestAccessibility**: lang属性、フォームラベル

### 3. test_api.py - CRUD API
**TestUserEndpoints**: ユーザー情報取得
**TestItemsCRUD**: アイテムのCRUD操作、ページネーション
**TestErrorCases**: バリデーションエラー、権限エラー
**TestFileUpload**: 認証チェック

### 4. test_ai.py - AIエンドポイント
**TestChatEndpoint**: チャット基本機能、プロバイダー選択
**TestConversationsEndpoint**: 会話一覧、メッセージ取得
**TestHTMXChatEndpoint**: HTMX用チャットフラグメント
**TestStreamingEndpoint**: ストリーミングレスポンス（スキップ中）
**TestAIErrorHandling**: 空メッセージ、無効なプロバイダー、認証、LLMエラー

### 5. test_security.py - セキュリティ（新規）
**TestAuthentication**:
- 無効なトークンの拒否
- 期限切れトークンの拒否
- 不正な認証ヘッダーの拒否

**TestAuthorization**:
- 他ユーザーのアイテムへのアクセス拒否
- 更新・削除の権限チェック

**TestFileUploadSecurity**:
- 実行可能ファイルの拒否
- スクリプトファイルの拒否
- マジックバイト検証
- パストラバーサル防止
- Nullバイトインジェクション対策

**TestInputValidation**:
- SQLインジェクション対策
- XSSペイロード処理
- 大きすぎるメタデータの拒否
- ページネーション境界値

**TestRateLimiting**: レート制限（未実装のためスキップ）

### 6. test_upload.py - ファイルアップロード（新規）
**TestFileUploadValidation**:
- JPEG、PNG、GIF、WebP、PDF、テキストの検証
- マジックバイトによるMIME検出

**TestFileUploadRejection**:
- 実行可能ファイルの拒否
- ZIP、HTML、SVG、PHPの拒否
- MIME不一致ファイルの拒否

**TestFileUploadSizeLimit**:
- 10MB超過ファイルの拒否
- 最大サイズ（10MB）の許容
- 小さいファイルの許容

**TestFilenameSanitization**:
- パストラバーサル対策
- 特殊文字のサニタイズ
- 空ファイル名のデフォルト化
- 長いファイル名の切り詰め（255文字制限）

**TestStorageServiceIntegration**:
- ストレージサービス未設定時の処理
- アップロード失敗時の処理
- ユーザー固有プレフィックス

## Fixtures（conftest.py）

### `mock_firebase_user`
テスト用のFirebaseユーザー（uid: test-uid-123）

### `client`
認証済みテストクライアント（モックFirebase認証付き）

### `unauthenticated_client`
認証なしテストクライアント（公開ページのテスト用）

### `mock_llm_service`
モックLLMサービス（AIエンドポイントのテスト用）

## カバレッジ目標

現在のカバレッジ目標:
- 全体: 80%以上
- routers: 90%以上
- services: 85%以上
- models: 100%
- schemas: 100%

カバレッジレポート確認:
```bash
pytest tests/ --cov=app --cov-report=html
open htmlcov/index.html
```

## CI/CD統合

GitHub Actions、GitLab CI、Cloud Buildなどで自動実行可能:

```yaml
# .github/workflows/test.yml
- name: Run tests
  run: |
    pytest tests/ -v --cov=app --cov-report=xml

- name: Upload coverage
  uses: codecov/codecov-action@v3
```

## トラブルシューティング

### テストが失敗する場合

1. **依存関係の確認**
   ```bash
   uv sync
   ```

2. **データベースの初期化**
   ```bash
   alembic upgrade head
   ```

3. **環境変数の確認**
   `.env.test` ファイルが正しく設定されているか確認

4. **詳細ログ出力**
   ```bash
   pytest tests/ -vv -s --log-cli-level=DEBUG
   ```

### よくあるエラー

**ImportError**: モジュールが見つからない
→ `uv sync` を実行してパッケージを再インストール

**Database connection error**: DB接続エラー
→ テストはSQLiteインメモリDBを使用するため、通常発生しない

**Fixture not found**: フィクスチャが見つからない
→ `conftest.py` が正しく読み込まれているか確認

## ベストプラクティス

### テスト作成時の注意点

1. **テストの独立性**: 各テストは独立して実行可能に
2. **モックの活用**: 外部サービス（Firebase、R2、LLM）はモック化
3. **明確な命名**: `test_<action>_<expected_result>` の形式
4. **適切なアサーション**: 期待値を明確に検証
5. **エッジケースの確認**: 正常系だけでなく異常系もテスト

### テストのグループ化

クラスでテストをグループ化:
```python
class TestItemsCRUD:
    """アイテムCRUD操作のテスト"""

    def test_create_item(self, client):
        """アイテム作成のテスト"""
        ...

    def test_get_item(self, client):
        """アイテム取得のテスト"""
        ...
```

### パラメータ化テスト

複数の入力パターンをテスト:
```python
@pytest.mark.parametrize("filename,expected", [
    ("../etc/passwd", "etc_passwd"),
    ("test.exe", "test.exe"),
])
def test_sanitize_filename(filename, expected):
    result = sanitize_filename(filename)
    assert result == expected
```

## 今後の拡張

- [ ] E2Eテスト（Playwright）
- [ ] パフォーマンステスト（Locust）
- [ ] セキュリティスキャン（Bandit）
- [ ] ストリーミングテストの実装
- [ ] レート制限テストの実装
- [ ] WebSocketテスト

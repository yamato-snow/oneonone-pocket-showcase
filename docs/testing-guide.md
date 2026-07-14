# テストガイド

1on1ポケットのテスト戦略と記述方法のガイドです。

## 概要

```
tests/
├── conftest.py       # 共通フィクスチャ
├── test_health.py    # ヘルスチェック
├── test_pages.py     # HTMLページテスト
├── test_api.py       # REST APIテスト
├── test_ai.py        # AIエンドポイントテスト
├── test_security.py  # セキュリティテスト
└── test_employees.py # 社員管理テスト
```

---

## テスト実行

### 基本コマンド

```bash
# 全テスト実行
pytest tests/ -v

# 特定ファイルのテスト
pytest tests/test_api.py -v

# 特定テストのみ
pytest tests/test_api.py::test_create_item -v

# カバレッジ付き
pytest tests/ --cov=app --cov-report=html

# 失敗時に詳細表示
pytest tests/ -v --tb=short
```

### Docker Compose経由

```bash
# コンテナ内でテスト実行
docker compose exec app pytest tests/ -v
```

---

## テストフィクスチャ

### conftest.py の主要フィクスチャ

```python
# 認証済みユーザーのモック
@pytest.fixture
def mock_firebase_user() -> CurrentUser:
    return CurrentUser(
        uid="test-uid-123",
        email="test@example.com",
        name="Test User",
        picture="https://example.com/photo.jpg",
        email_verified=True,
    )

# 認証済みテストクライアント
@pytest.fixture
def client(mock_firebase_user: CurrentUser) -> TestClient:
    # Firebase認証をモック
    # SQLiteインメモリDBを使用
    ...

# 未認証テストクライアント
@pytest.fixture
def unauthenticated_client() -> TestClient:
    # 認証なしのクライアント
    ...

# LLMサービスのモック
@pytest.fixture
def mock_llm_service():
    mock = MagicMock()
    mock.chat = AsyncMock(return_value="Test response")

    async def mock_stream(*args, **kwargs):
        for chunk in ["Hello", " ", "World"]:
            yield chunk
    mock.chat_stream = mock_stream

    return mock
```

---

## テストパターン

### 1. APIエンドポイントテスト

```python
# tests/test_api.py

def test_create_item(client):
    """アイテム作成のテスト"""
    response = client.post(
        "/api/v1/items",
        json={"title": "Test Item", "description": "Test Description"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "Test Item"


def test_get_items(client):
    """アイテム一覧取得のテスト"""
    # まずアイテムを作成
    client.post("/api/v1/items", json={"title": "Item 1"})
    client.post("/api/v1/items", json={"title": "Item 2"})

    response = client.get("/api/v1/items")
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 2
```

### 2. 認証テスト

```python
# tests/test_security.py

def test_protected_endpoint_requires_auth(unauthenticated_client):
    """認証が必要なエンドポイントのテスト"""
    response = unauthenticated_client.get("/api/v1/me")
    assert response.status_code == 401


def test_authenticated_user_can_access(client):
    """認証済みユーザーはアクセス可能"""
    response = client.get("/api/v1/me")
    assert response.status_code == 200
```

### 3. LLMモックテスト

```python
# tests/test_ai.py

def test_chat_endpoint(client, mock_llm_service):
    """チャットエンドポイントのテスト"""
    with patch("app.routers.ai.get_llm_service", return_value=mock_llm_service):
        response = client.post(
            "/api/v1/ai/chat",
            json={"message": "Hello"},
        )

    assert response.status_code == 200
    assert "response" in response.json()
```

### 4. ファイルアップロードテスト

```python
# tests/test_upload.py
import io

def test_upload_valid_image(client):
    """有効な画像のアップロード"""
    # JPEG画像のモック
    jpeg_content = b"\xff\xd8\xff\xe0" + b"\x00" * 100

    with patch("app.routers.api.get_storage_service") as mock_storage:
        mock_storage.return_value.upload_file = AsyncMock(
            return_value={
                "key": "users/1/test.jpg",
                "url": "https://example.com/test.jpg",
                "size": len(jpeg_content),
                "content_type": "image/jpeg",
            }
        )

        response = client.post(
            "/api/v1/upload",
            files={"file": ("test.jpg", io.BytesIO(jpeg_content), "image/jpeg")},
        )

    assert response.status_code == 200


def test_upload_invalid_mime_type(client):
    """不正なMIMEタイプは拒否される"""
    exe_content = b"MZ" + b"\x00" * 100  # 実行ファイルのシグネチャ

    response = client.post(
        "/api/v1/upload",
        files={"file": ("malware.exe", io.BytesIO(exe_content), "application/x-msdownload")},
    )

    assert response.status_code == 415  # Unsupported Media Type
```

---

## テストデータベース

### SQLiteインメモリDB

テストではSQLiteインメモリデータベースを使用します：

```python
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

# PostgreSQLのJSONB型をJSON型に変換
for table in Base.metadata.tables.values():
    for column in table.columns:
        if isinstance(column.type, JSONB):
            column.type = JSON()
```

### 各テストの分離

各テストは独立したデータベースを使用：

```python
async def override_get_db():
    async with engine.begin() as conn:
        # テーブルを作成
        await conn.run_sync(Base.metadata.create_all)

    async with session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
```

---

## モックパターン

### 外部サービスのモック

```python
from unittest.mock import patch, MagicMock, AsyncMock

# 同期関数のモック
with patch("app.services.storage.get_storage_service") as mock:
    mock.return_value.upload_file = AsyncMock(return_value={"url": "..."})
    # テスト実行

# 非同期関数のモック
mock_service = MagicMock()
mock_service.chat = AsyncMock(return_value="Response")
```

### Firebase認証のモック

```python
with patch("app.core.firebase_auth.initialize_firebase"):
    with patch("app.core.firebase_auth.verify_firebase_token") as mock_verify:
        mock_verify.return_value = {"uid": "test-uid", "email": "test@example.com"}
        # テスト実行
```

---

## E2Eテスト（Playwright）

### セットアップ

```bash
# Playwrightインストール
uv add playwright
playwright install chromium
```

### 基本的なE2Eテスト

```python
# tests/e2e/test_login.py
from playwright.sync_api import Page

def test_login_page_loads(page: Page):
    """ログインページが読み込まれる"""
    page.goto("http://localhost:4100/login")

    assert page.title() == "Login - 1on1ポケット"
    assert page.locator("#login-button").is_visible()


def test_login_with_google(page: Page):
    """Googleログインボタンが動作する"""
    page.goto("http://localhost:4100/login")

    # Googleログインボタンをクリック
    with page.expect_popup() as popup_info:
        page.click("#google-login-button")

    popup = popup_info.value
    assert "accounts.google.com" in popup.url
```

---

## ベストプラクティス

### 1. テストの命名規則

```python
# 良い例：何をテストしているか明確
def test_create_item_returns_201_on_success():
    ...

def test_create_item_returns_422_on_invalid_data():
    ...

# 悪い例：曖昧
def test_item():
    ...
```

### 2. Arrange-Act-Assert パターン

```python
def test_update_item(client):
    # Arrange: 準備
    create_response = client.post("/api/v1/items", json={"title": "Original"})
    item_id = create_response.json()["id"]

    # Act: 実行
    update_response = client.patch(
        f"/api/v1/items/{item_id}",
        json={"title": "Updated"},
    )

    # Assert: 検証
    assert update_response.status_code == 200
    assert update_response.json()["title"] == "Updated"
```

### 3. エッジケースのテスト

```python
def test_file_upload_size_limit(client):
    """10MBを超えるファイルは拒否される"""
    large_content = b"\x00" * (11 * 1024 * 1024)  # 11MB

    response = client.post(
        "/api/v1/upload",
        files={"file": ("large.bin", io.BytesIO(large_content), "application/octet-stream")},
    )

    assert response.status_code == 413  # Request Entity Too Large
```

---

## カバレッジ目標

### 目標値

| カテゴリ | 目標カバレッジ | 優先度 |
|----------|---------------|--------|
| ビジネスロジック（services/） | 80%以上 | Must |
| APIルーター（routers/） | 70%以上 | Should |
| モデル（models/） | 60%以上 | Could |
| ユーティリティ（core/） | 50%以上 | Could |

### カバレッジ計測

```bash
# HTML形式でレポート出力
pytest tests/ --cov=app --cov-report=html

# ターミナルに簡易レポート
pytest tests/ --cov=app --cov-report=term-missing

# XMLレポート（CI用）
pytest tests/ --cov=app --cov-report=xml
```

### カバレッジレポートの確認

```bash
# HTMLレポートを開く（Mac）
open htmlcov/index.html

# HTMLレポートを開く（Linux）
xdg-open htmlcov/index.html
```

---

## テストレビューチェックリスト

PRでテストをレビューする際のチェックポイント。

### 1. テストの存在確認

- [ ] 新機能に対応するテストが追加されている
- [ ] バグ修正の場合、再発防止の回帰テストが追加されている
- [ ] エッジケースがカバーされている

### 2. テストの品質

- [ ] テスト名が何をテストしているか明確に示している
- [ ] Arrange-Act-Assert パターンに従っている
- [ ] 1つのテストで1つのことをテストしている
- [ ] マジックナンバーを避け、意図が明確になっている

### 3. テストの独立性

- [ ] テスト間の依存関係がない
- [ ] テスト実行順序に依存していない
- [ ] 外部サービスが適切にモックされている

### 4. セキュリティテスト

- [ ] 認証が必要なエンドポイントの401テストがある
- [ ] 認可が必要なエンドポイントの403テストがある
- [ ] 入力バリデーションの422テストがある
- [ ] テナント分離のテストがある（他社データへのアクセス拒否）

### 5. 異常系テスト

- [ ] 存在しないリソースへのアクセスで404が返る
- [ ] 不正なリクエストで適切なエラーが返る
- [ ] 外部サービスエラー時の挙動がテストされている

---

## CI/CD統合

### GitHub Actions での自動テスト

```yaml
# .github/workflows/test.yml
name: Test

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'

      - name: Install uv
        uses: astral-sh/setup-uv@v4

      - name: Install dependencies
        run: uv sync

      - name: Run tests
        run: uv run pytest tests/ -v --cov=app --cov-report=xml

      - name: Upload coverage
        uses: codecov/codecov-action@v4
        with:
          file: ./coverage.xml
```

### PRマージ前の必須チェック

| チェック | 必須/推奨 |
|----------|----------|
| 全テスト合格 | 必須 |
| Ruff lint エラーなし | 必須 |
| カバレッジ低下なし | 推奨 |

---

## トラブルシューティング

### よくある問題

| 問題 | 解決方法 |
|------|---------|
| `ModuleNotFoundError` | `uv sync` で依存関係を再インストール |
| `asyncio` エラー | `pytest-asyncio` がインストールされているか確認 |
| DB接続エラー | SQLiteインメモリDBが正しく設定されているか確認 |
| Firebase初期化エラー | `patch("app.core.firebase_auth.initialize_firebase")` でモック |

### デバッグ

```bash
# 詳細なログ出力
pytest tests/ -v -s --log-cli-level=DEBUG

# 特定のテストをデバッグ
pytest tests/test_api.py::test_create_item -v -s --pdb
```

---

## 関連ドキュメント

- [アーキテクチャ概要](./architecture.md)
- [APIリファレンス](http://localhost:4100/docs)
- [トラブルシューティング](./troubleshooting.md)
- [E2Eテストガイド（curlベース）](../.claude/skills/e2e-testing-guide/SKILL.md)
- [コーディング規約](./コーディング規約.md)
- [エラーハンドリング規約](./エラーハンドリング規約.md)

# サービス層ガイド

1on1ポケットのビジネスロジック層（`app/services/`）の詳細ガイドです。

## 概要

```
app/services/
├── llm.py          # マルチプロバイダーLLMサービス
└── auth_service.py # Firebase認証・ロール管理サービス
```

---

## LLMサービス（llm.py）

### アーキテクチャ

```
LLMService（ファクトリー）
├── OpenAIService (BaseLLMService)
│   └── AsyncOpenAI クライアント
└── GeminiService (BaseLLMService)
    └── google.generativeai モデル
```

### 基本的な使い方

```python
from app.services.llm import get_llm_service

# デフォルトプロバイダー（LLM_PROVIDER環境変数）
llm = get_llm_service()

# 明示的にプロバイダーを指定
llm = get_llm_service("openai")
llm = get_llm_service("gemini")

# 通常レスポンス
response = await llm.chat(
    message="こんにちは",
    system_prompt="あなたは親切なアシスタントです",
    history=[
        {"role": "user", "content": "前の質問"},
        {"role": "assistant", "content": "前の回答"},
    ],
)

# ストリーミングレスポンス
async for chunk in llm.chat_stream(
    message="長い文章を書いてください",
    system_prompt="あなたは作家です",
):
    print(chunk, end="", flush=True)
```

### タイムアウトとリトライ設定

| プロバイダー | 通常タイムアウト | ストリーミング | リトライ |
|-------------|-----------------|---------------|---------|
| OpenAI | 60秒 | 120秒 | 2回 |
| Gemini | 60秒 | 60秒 | - |

### エラーハンドリング

```python
from app.services.llm import get_llm_service

try:
    llm = get_llm_service()
    response = await llm.chat("質問")
except ValueError as e:
    # APIキーが未設定の場合
    print(f"設定エラー: {e}")
except Exception as e:
    # タイムアウト、ネットワークエラーなど
    print(f"LLMエラー: {e}")
```

### 環境変数

| 変数 | 説明 | デフォルト |
|------|------|----------|
| `LLM_PROVIDER` | デフォルトプロバイダー | `openai` |
| `OPENAI_API_KEY` | OpenAI APIキー | - |
| `OPENAI_MODEL` | OpenAIモデル | `gpt-4o-mini` |
| `GOOGLE_AI_API_KEY` | Google AI APIキー | - |
| `GOOGLE_AI_MODEL` | Geminiモデル | `gemini-1.5-flash` |

---

## 認証サービス（auth_service.py）

### 概要

Firebase AuthenticationとDBのユーザー管理を統合した認証・認可サービスです。

### アーキテクチャ

```
auth_service.py
├── get_firebase_user()      # Firebaseトークン検証
├── get_current_user()       # ロール判定・CurrentUser取得
├── require_role()           # ロールベースアクセス制御
├── require_same_company()   # テナント検証
├── create_firebase_user()   # Firebaseユーザー作成
├── delete_firebase_user()   # Firebaseユーザー削除
└── send_password_reset_email() # パスワードリセット
```

### 基本的な使い方

```python
from app.services.auth_service import get_current_user, require_role

# 認証必須エンドポイント
@router.get("/protected")
async def protected(
    current_user: CurrentUser = Depends(get_current_user),
):
    return {"user": current_user.email, "role": current_user.role}

# ロールベースアクセス制御（単一ロール）
@router.get("/boss-only")
async def boss_only(
    current_user: CurrentUser = Depends(require_role("boss")),
):
    return {"message": "社長専用ページ"}

# 複数ロール許可
@router.get("/admin-or-boss")
async def admin_or_boss(
    current_user: CurrentUser = Depends(require_role("system_admin", "boss")),
):
    return {"message": "管理者または社長"}
```

### ユーザーロール

| ロール | 説明 | アクセス範囲 |
|--------|------|-------------|
| `system_admin` | 統合管理者 | 全テナント |
| `boss` | 社長/管理者 | 自社のみ |
| `employee` | 従業員 | 自分のデータのみ |

### ロール判定フロー

```
1. Firebase トークン検証
2. firebase_uid から以下の順で検索:
   - SystemAdmin（優先度1）
   - Boss（優先度2）
   - Employee（status="active"のみ）
3. ロールとcompany_idを特定して返却
```

### テナント検証

```python
from app.services.auth_service import require_same_company

@router.get("/employees/{employee_id}")
async def get_employee(
    employee_id: UUID,
    current_user: CurrentUser = Depends(require_role("boss")),
    db: AsyncSession = Depends(get_db),
):
    employee = await db.get(Employee, employee_id)

    # 同一テナント確認（SystemAdminは全テナントアクセス可）
    if current_user.role != "system_admin":
        if employee.company_id != current_user.company_id:
            raise HTTPException(status_code=403)

    return employee
```

### Firebase連携

```python
from app.services.auth_service import (
    create_firebase_user,
    delete_firebase_user,
    send_password_reset_email,
)

# Firebaseユーザー作成
firebase_uid = await create_firebase_user(
    email="user@example.com",
    password="password",
    display_name="山田太郎",
)

# Firebaseユーザー削除
await delete_firebase_user(firebase_uid)

# パスワードリセットメール送信
await send_password_reset_email("user@example.com")
```

### CurrentUserオブジェクト

```python
@dataclass
class CurrentUser:
    uid: str           # firebase_uid
    email: str         # メールアドレス
    role: str          # "system_admin" | "boss" | "employee"
    company_id: UUID | None  # 所属会社ID（SystemAdminはNone）
    name: str          # 表示名
```

---

## カスタムサービスの追加

新しいサービスを追加する場合の推奨パターン：

```python
# app/services/my_service.py
from abc import ABC, abstractmethod
from functools import lru_cache

from app.config import settings


class BaseMyService(ABC):
    """基底クラス（インターフェース定義）"""

    @abstractmethod
    async def do_something(self, param: str) -> str:
        pass


class MyServiceImpl(BaseMyService):
    """実装クラス"""

    def __init__(self, api_key: str):
        self.api_key = api_key

    async def do_something(self, param: str) -> str:
        # 実装
        return f"Result: {param}"


@lru_cache
def get_my_service() -> MyServiceImpl:
    """サービスのシングルトンインスタンスを取得"""
    if not settings.MY_API_KEY:
        raise ValueError("MY_API_KEY is not set")
    return MyServiceImpl(api_key=settings.MY_API_KEY)
```

### ベストプラクティス

1. **遅延初期化**: `@lru_cache`でシングルトン化
2. **依存性注入**: `get_xxx_service()`関数で取得
3. **環境変数検証**: 必要なAPIキーが設定されているか確認
4. **非同期対応**: `async/await`を使用
5. **型ヒント**: 引数と戻り値に型を付ける

---

## 関連ドキュメント

- [アーキテクチャ概要](./architecture.md)
- [Firebase認証設定](./firebase-setup.md)
- [トラブルシューティング](./troubleshooting.md)

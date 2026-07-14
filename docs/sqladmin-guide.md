# SQLAdmin ガイド

SQLAdminを使用した管理画面のカスタマイズガイドです。

## SQLAdminとは

SQLAdminは、FastAPI + SQLAlchemy用の管理画面ライブラリです。Django Adminに似た機能を提供します。

**特徴:**
- SQLAlchemy 2.0対応
- 非同期対応
- Starlette認証統合
- カスタマイズ可能

## 基本設定

### セットアップ

`app/core/admin.py`:

```python
from sqladmin import Admin, ModelView
from app.models.user import User
from app.models.item import Item

class UserAdmin(ModelView, model=User):
    column_list = [User.id, User.email, User.name, User.created_at]
    column_searchable_list = [User.email, User.name]
    column_sortable_list = [User.id, User.created_at]
    column_default_sort = [(User.created_at, True)]  # 降順

class ItemAdmin(ModelView, model=Item):
    column_list = [Item.id, Item.title, Item.user_id, Item.created_at]
    column_searchable_list = [Item.title]

def setup_admin(admin: Admin):
    admin.add_view(UserAdmin)
    admin.add_view(ItemAdmin)
```

### main.pyでの統合

```python
from sqladmin import Admin
from app.core.admin import setup_admin
from app.core.database import engine

app = FastAPI()

admin = Admin(
    app,
    engine,
    title="MVP Boost Admin",
    base_url="/admin",
)
setup_admin(admin)
```

## カスタマイズ

### 表示カラム

```python
class ItemAdmin(ModelView, model=Item):
    # 一覧に表示するカラム
    column_list = [Item.id, Item.title, Item.status, Item.created_at]

    # 詳細に表示するカラム
    column_details_list = [
        Item.id, Item.title, Item.description,
        Item.user, Item.created_at, Item.updated_at
    ]

    # 除外するカラム
    column_exclude_list = [Item.password_hash]
```

### 検索・ソート・フィルター

```python
class ItemAdmin(ModelView, model=Item):
    # 検索対象
    column_searchable_list = [Item.title, Item.description]

    # ソート可能
    column_sortable_list = [Item.id, Item.title, Item.created_at]

    # デフォルトソート
    column_default_sort = [(Item.created_at, True)]

    # フィルター
    column_filters = [Item.status, Item.created_at]
```

### フォームカスタマイズ

```python
class ItemAdmin(ModelView, model=Item):
    # 作成時のフィールド
    form_columns = [Item.title, Item.description, Item.status]

    # 編集時のフィールド
    form_edit_columns = [Item.title, Item.description, Item.status]

    # 除外フィールド
    form_excluded_columns = [Item.id, Item.created_at, Item.updated_at]

    # 必須フィールド
    form_include_pk = False
```

### 表示名のカスタマイズ

```python
class ItemAdmin(ModelView, model=Item):
    name = "アイテム"
    name_plural = "アイテム一覧"
    icon = "fa-solid fa-box"

    column_labels = {
        Item.title: "タイトル",
        Item.description: "説明",
        Item.created_at: "作成日時",
    }
```

### リレーションの表示

```python
class ItemAdmin(ModelView, model=Item):
    # リレーション先を表示
    column_list = [Item.id, Item.title, Item.user]

    # 詳細でリレーションを表示
    column_details_list = [Item.id, Item.title, Item.user]
```

## 認証

### 基本認証

```python
from sqladmin.authentication import AuthenticationBackend
from starlette.requests import Request

class AdminAuth(AuthenticationBackend):
    async def login(self, request: Request) -> bool:
        form = await request.form()
        username = form.get("username")
        password = form.get("password")

        # 認証ロジック
        if username == "admin" and password == "secret":
            request.session.update({"admin": True})
            return True
        return False

    async def logout(self, request: Request) -> bool:
        request.session.clear()
        return True

    async def authenticate(self, request: Request) -> bool:
        return request.session.get("admin", False)

# 適用
admin = Admin(
    app,
    engine,
    authentication_backend=AdminAuth(secret_key="your-secret"),
)
```

### Firebase認証統合

```python
class FirebaseAdminAuth(AuthenticationBackend):
    async def authenticate(self, request: Request) -> bool:
        # セッションからトークン取得
        token = request.session.get("firebase_token")
        if not token:
            return False

        try:
            # Firebase Admin SDKで検証
            from firebase_admin import auth
            decoded = auth.verify_id_token(token)

            # 管理者権限チェック
            email = decoded.get("email", "")
            return email.endswith("@yourdomain.com")
        except:
            return False
```

## カスタムアクション

```python
from sqladmin import action

class ItemAdmin(ModelView, model=Item):
    @action(
        name="publish",
        label="公開する",
        confirmation_message="選択したアイテムを公開しますか？",
    )
    async def publish_items(self, request: Request):
        pks = request.query_params.get("pks", "").split(",")

        async with async_session() as session:
            for pk in pks:
                item = await session.get(Item, int(pk))
                if item:
                    item.status = "published"
            await session.commit()

        return redirect("/admin/item/list")
```

## アクセス制御

```python
class ItemAdmin(ModelView, model=Item):
    # 作成を無効化
    can_create = False

    # 編集を無効化
    can_edit = False

    # 削除を無効化
    can_delete = False

    # エクスポートを有効化
    can_export = True
    export_types = ["csv", "json"]
```

## トラブルシューティング

### 非同期エンジンエラー

```
TypeError: Expected engine to be async
```

→ `create_async_engine` を使用しているか確認

### セッションエラー

SQLAdminは内部でセッションを管理するため、`AsyncSession` の設定が正しいか確認

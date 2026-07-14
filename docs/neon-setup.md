# Neon PostgreSQL セットアップ

Neon PostgreSQLの設定ガイドです。

## Neonとは

Neonは、サーバーレスのPostgreSQLサービスです。

**特徴:**
- 使用量に応じた課金（無料枠あり）
- ブランチ機能（本番DBのコピーを即座に作成）
- オートスケール
- SSL必須

## アカウント作成

1. [Neon Console](https://console.neon.tech/) にアクセス
2. GitHub/Googleでサインアップ
3. プロジェクト作成

## プロジェクト設定

### 1. プロジェクト作成

```
Project name: mvp-boost
Region: Asia Pacific (Singapore) または US East
```

### 2. 接続情報の取得

ダッシュボードの「Connection Details」から:

```
Host: ep-xxxxx.ap-southeast-1.aws.neon.tech
Database: oneonone_pocket
User: oneonone_pocket_owner
Password: xxxxxxxx
```

### 3. 接続文字列

```
postgresql://oneonone_pocket_owner:xxxxxxxx@ep-xxxxx.ap-southeast-1.aws.neon.tech/oneonone_pocket?sslmode=require
```

## MVP Boostでの設定

### 環境変数

`.env` に設定:

```env
NEON_DATABASE_URL=postgresql://user:pass@host/db?sslmode=require
```

### 接続コード

`app/config.py` で自動的にasyncpg形式に変換されます:

```python
@property
def DATABASE_URL(self) -> str:
    if self.NEON_DATABASE_URL:
        url = self.NEON_DATABASE_URL
        # postgresql:// → postgresql+asyncpg://
        if url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
        # SSLモード追加
        if "sslmode" not in url:
            url += "?sslmode=require"
        return url
```

## ブランチ機能

### 開発用ブランチ作成

1. Neon Console → 「Branches」
2. 「Create Branch」
3. 本番ブランチからコピー

```
Branch name: dev
Parent branch: main
Include data: Yes
```

### 環境ごとの接続

```env
# 本番
NEON_DATABASE_URL=postgresql://...main-branch...

# 開発
NEON_DATABASE_URL=postgresql://...dev-branch...
```

## マイグレーション

### Alembic設定

`alembic.ini`:
```ini
sqlalchemy.url = driver://user:pass@localhost/dbname
# 環境変数でオーバーライドするため、ダミー値でOK
```

`alembic/env.py`:
```python
from app.config import settings

def run_migrations_online():
    connectable = create_async_engine(
        settings.DATABASE_URL,
        poolclass=pool.NullPool,
    )
```

### マイグレーション実行

```bash
# マイグレーション作成
alembic revision --autogenerate -m "Add new table"

# 適用
alembic upgrade head

# ロールバック
alembic downgrade -1
```

## 接続プール設定

Neonはサーバーレスのため、接続プールの設定が重要です:

```python
engine = create_async_engine(
    settings.DATABASE_URL,
    pool_size=5,
    max_overflow=10,
    pool_timeout=30,
    pool_pre_ping=True,  # 接続確認
)
```

## トラブルシューティング

### SSL接続エラー

```
SSL SYSCALL error: Connection reset by peer
```

→ `?sslmode=require` が接続文字列に含まれているか確認

### 接続タイムアウト

```
Connection timed out
```

→ Neon Console でプロジェクトが「Active」か確認
→ 無料枠の場合、アイドル後にスリープする

### 権限エラー

```
permission denied for schema public
```

→ 正しいユーザー（`oneonone_pocket_owner`）で接続しているか確認

## 料金

**Free tier:**
- 0.5 GB storage
- 10 branches
- 20 hours of compute/month

**Pro tier ($19/month~):**
- 10 GB storage
- 自動スケール
- ブランチ無制限

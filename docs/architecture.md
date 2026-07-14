# アーキテクチャ

1on1ポケットのアーキテクチャ概要です。

## 全体構成

```
┌─────────────────────────────────────────────────────────────┐
│                        Client                                │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │   Browser   │  │  HTMX 2.0   │  │   Alpine.js         │  │
│  │ Bootstrap 5 │  │   Requests  │  │   (local state)     │  │
│  └─────────────┘  └─────────────┘  └─────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                      FastAPI Server                          │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │   Routers   │  │  Services   │  │   Templates         │  │
│  │   - pages   │  │  - llm      │  │   - Jinja2          │  │
│  │   - api     │  │  - auth     │  │   - fragments       │  │
│  │   - ai      │  │             │  │                     │  │
│  │   - auth    │  │             │  │                     │  │
│  │   - employees│ │             │  │                     │  │
│  └─────────────┘  └─────────────┘  └─────────────────────┘  │
│                              │                               │
│  ┌─────────────────────────────────────────────────────┐    │
│  │                    SQLAlchemy 2.0                    │    │
│  │                    (async ORM)                       │    │
│  └─────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
                              │
              ┌───────────────┼───────────────┐
              ▼               ▼               ▼
        ┌──────────┐   ┌──────────┐   ┌──────────────┐
        │   Neon   │   │ Firebase │   │    LINE      │
        │PostgreSQL│   │   Auth   │   │  SendGrid    │
        └──────────┘   └──────────┘   └──────────────┘
```

## ディレクトリ構造

```
app/
├── core/                 # コア機能
│   ├── database.py       # Neon PostgreSQL接続
│   ├── admin.py          # SQLAdmin設定
│   └── firebase_auth.py  # Firebase初期化
│
├── models/               # SQLAlchemy Models
│   ├── base.py           # TimestampMixin
│   ├── company.py        # 会社（テナント）
│   ├── subscription.py   # 課金情報
│   ├── system_admin.py   # 統合管理者
│   ├── boss.py           # 社長/管理者
│   ├── employee.py       # 従業員
│   ├── condition.py      # コンディション報告
│   └── one_on_one.py     # 1on1記録
│
├── schemas/              # Pydantic Schemas
│   ├── user.py
│   ├── employee.py
│   └── chat.py
│
├── routers/              # FastAPI Routers
│   ├── pages.py          # HTMLページ
│   ├── api.py            # REST API
│   ├── ai.py             # AIエンドポイント
│   ├── auth.py           # 認証関連
│   ├── employees.py      # 社員管理
│   ├── system_admin.py   # システム管理者向け
│   └── employee_portal.py # 従業員ポータル
│
├── services/             # ビジネスロジック
│   ├── llm.py            # OpenAI/Gemini
│   └── auth_service.py   # Firebase認証・ロール管理
│
├── templates/            # Jinja2テンプレート
│   ├── base.html
│   ├── pages/
│   ├── boss/             # 社長向けページ
│   ├── employee/         # 従業員向けページ（ダッシュボード、1on1履歴）
│   ├── system_admin/     # システム管理者向けページ（企業管理等）
│   └── components/
│
└── static/               # 静的ファイル
    └── css/
```

## データモデル

### ER図

```
┌─────────────────┐
│  SystemAdmin    │    全テナント管理者
│  - firebase_uid │
│  - email        │
│  - name         │
└─────────────────┘

┌─────────────────┐      1:1      ┌─────────────────┐
│     Company     │──────────────▶│  Subscription   │
│  - name         │               │  - plan         │
│  - status       │               │  - billing_status│
└─────────────────┘               └─────────────────┘
        │
        │ 1:N
        ▼
┌─────────────────┐               ┌─────────────────┐
│      Boss       │──────────────▶│    OneOnOne     │
│  - firebase_uid │      1:N      │  - ai_questions │
│  - name         │               │  - memo         │
│  - notify_type  │               │  - conducted_at │
└─────────────────┘               └─────────────────┘
                                          ▲
                                          │ N:1
┌─────────────────┐               ┌───────┴─────────┐
│    Employee     │──────────────▶│    Condition    │
│  - firebase_uid │      1:N      │  - level (1-3)  │
│  - name         │               │  - comment      │
│  - status       │               │  - week_of      │
└─────────────────┘               └─────────────────┘
```

### ロール

| ロール | 説明 | アクセス範囲 |
|--------|------|-------------|
| `system_admin` | 統合管理者 | 全テナント |
| `boss` | 社長/管理者 | 自社のみ |
| `employee` | 従業員 | 自分のデータのみ |

## 主要コンポーネント

### 認証フロー

```
1. クライアント: Firebase Auth (Google認証/メール認証)
2. IDトークン取得
3. HTMX: hx-headers に Bearer トークン設定
4. FastAPI: Firebase Admin SDK でトークン検証
5. auth_service.py: firebase_uid で DB を検索し、ロール判定
   - SystemAdmin テーブルにあれば → system_admin
   - Boss テーブルにあれば → boss
   - Employee テーブルにあれば → employee
   - どこにもなければ → 404 エラー
6. CurrentUser として依存性注入
```

### アカウント作成フロー

**ロールごとに別テーブル・別フロー**で管理されます。
**セルフサービス登録は廃止**し、管理者発行フローに変更されました。

| ロール | テーブル | 作成方法 | Firebase 認証 |
|--------|----------|---------|--------------|
| SystemAdmin | `system_admins` | シードスクリプト or 手動 | ✅ 可能 |
| Boss | `bosses` | **SystemAdmin がシステム管理画面から登録** | ✅ 可能 |
| Employee | `employees` | Boss が管理画面から追加 | ✅ 可能 |

#### SystemAdmin の作成手順

**方法1: 開発環境（シードスクリプト）**

```bash
# Dev Container 内で実行
python scripts/seed_dev_data.py
```

これで `admin@example.com` などのテストユーザーが作成されます。

**方法2: 本番環境（手動作成）**

> **注意**: `/admin`（SQLAdmin）は SystemAdmin のみアクセス可能です。
> 初回の SystemAdmin 作成は **Neon Console から直接 SQL を実行**してください。

##### ステップ1: Firebase でユーザーを作成

1. [Firebase Console](https://console.firebase.google.com/) を開く
2. プロジェクトを選択 → 「Authentication」→「Users」タブ
3. 「ユーザーを追加」をクリック
4. メールアドレスとパスワードを入力して「ユーザーを追加」

##### ステップ2: Firebase UID を取得

1. 作成したユーザーの行をクリック
2. 「ユーザー UID」の値をコピー（例: `abc123XYZ...`）

##### ステップ3: Neon Console から DB にレコードを追加

1. [Neon Console](https://console.neon.tech/) にアクセス
2. プロジェクト → 「SQL Editor」を開く
3. 以下を実行（値は自分の情報に置き換え）:

```sql
INSERT INTO system_admins (id, firebase_uid, name, email, is_active)
VALUES (
  gen_random_uuid(),
  'ここにFirebase UIDを貼り付け',
  'ここに名前',
  'ここにメールアドレス',
  true
);
```

##### ステップ4: ログイン確認

1. `/login` にアクセス
2. Firebase で作成したメール/パスワードでログイン
3. システム管理者としてダッシュボードが表示される

##### 2人目以降の追加

初回の SystemAdmin 作成後は、`/admin` からも追加できます：

1. `/admin` にアクセス（SystemAdmin としてログイン済みの状態で）
2. 「System Admins」→「Create」をクリック
3. 必要な情報を入力して「Save」

#### Boss の作成フロー

1. SystemAdmin が `/system-admin/companies/new` 画面で会社名・社長名・メールアドレスを入力
2. Firebase にユーザー作成（システムが自動生成）
3. Company レコード + Boss レコードを DB に作成
4. パスワードリセットリンクが生成される
5. SystemAdmin がリンクを社長にメールで送信
6. 社長がリンクからパスワードを設定し、ログイン可能になる

#### Employee の作成フロー

1. Boss がダッシュボードの「社員管理」から社員を追加
2. 社員のメール・名前を入力
3. Firebase にユーザー作成 + Employee レコードを DB に作成
4. 社員にパスワードリセットメールが送信される（予定）

### 開発用認証（dev/login）

ローカル開発では Firebase 認証をバイパスできます。

```
/dev/login → Cookie に認証情報を保存 → 各ロールでログイン
```

**本番環境での安全性**:

| 条件 | dev/login の動作 |
|------|-----------------|
| `ENVIRONMENT=development` + `DEV_MASTER_KEY` 設定 | ✅ 有効 |
| `ENVIRONMENT=production` | ❌ **404 エラー**（自動無効化） |
| `DEV_MASTER_KEY` 未設定 | ❌ **404 エラー** |

```python
# config.py
def is_dev_mode(self):
    return self.ENVIRONMENT == "development" and bool(self.DEV_MASTER_KEY)
```

本番では `ENVIRONMENT=production` を設定するため、dev/login は自動的に無効化されます。

### データベース

- **ORM**: SQLAlchemy 2.0 (async)
- **接続**: asyncpg
- **マイグレーション**: Alembic
- **管理画面**: SQLAdmin

### LLMサービス

```python
# ファクトリーパターン
llm = get_llm_service()         # デフォルト (settings.LLM_PROVIDER)
llm = get_llm_service("gemini") # 明示的に指定

# 通常レスポンス
response = await llm.chat("Hello")

# ストリーミング
async for chunk in llm.chat_stream("Hello"):
    yield chunk
```

### HTMX パターン

```html
<!-- 部分更新 -->
<button hx-get="/api/v1/employees"
        hx-target="#employee-list"
        hx-swap="innerHTML">
    更新
</button>

<!-- フォーム送信 -->
<form hx-post="/api/v1/employees"
      hx-target="#result">
    ...
</form>

<!-- SSEストリーミング -->
<div hx-ext="sse"
     sse-connect="/api/v1/chat/stream"
     sse-swap="message">
</div>
```

## セキュリティ

1. **認証**: Firebase Authentication
2. **認可**: ロールベースアクセス制御（`require_role`）
3. **テナント分離**: 会社IDによるデータ分離
4. **CORS**: 本番環境では適切に制限
5. **SQL Injection**: SQLAlchemy ORM使用
6. **XSS**: Jinja2の自動エスケープ

## スケーリング

- **Neon PostgreSQL**: サーバーレスで自動スケール
- **Cloud Run**: リクエスト駆動で自動スケール

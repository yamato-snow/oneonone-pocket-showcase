# Firebase設定ガイド

MVP BoostでFirebase Authenticationを設定する詳細ガイドです。

## 概要

Firebase Authenticationを使用して、以下の認証方法をサポートします：
- Googleログイン
- メール/パスワード認証
- その他のプロバイダー（設定可能）

---

## 1. Firebaseプロジェクト作成

### Firebase Consoleでの設定

1. [Firebase Console](https://console.firebase.google.com/) にアクセス
2. 「プロジェクトを追加」をクリック
3. プロジェクト名を入力（例: `mvp-boost-prod`）
4. Google Analyticsは任意（開発時は不要）
5. 「プロジェクトを作成」をクリック

### Webアプリを追加

1. プロジェクト概要 → 「ウェブ」アイコンをクリック
2. アプリのニックネームを入力（例: `one-on-one-pocket-app`）
3. 「アプリを登録」をクリック
4. 表示される設定値をメモ：

```javascript
const firebaseConfig = {
  apiKey: "AIza...",           // FIREBASE_API_KEY
  authDomain: "xxx.firebaseapp.com",  // FIREBASE_AUTH_DOMAIN
  projectId: "your-project-id",       // FIREBASE_PROJECT_ID
  storageBucket: "xxx.appspot.com",   // FIREBASE_STORAGE_BUCKET
};
```

---

## 2. 認証方法の有効化

### Firebase Console → Authentication → Sign-in method

#### Googleログイン

1. 「Google」をクリック
2. 「有効にする」をON
3. サポートメール（必須）を入力
4. 「保存」をクリック

#### メール/パスワード

1. 「メール/パスワード」をクリック
2. 「有効にする」をON
3. 「保存」をクリック

---

## 3. サービスアカウント設定

### サービスアカウントキーの取得

1. Firebase Console → 歯車アイコン → 「プロジェクトの設定」
2. 「サービスアカウント」タブ
3. 「新しい秘密鍵を生成」をクリック
4. JSONファイルをダウンロード

### プロジェクトへの配置

```bash
# プロジェクトルートに配置
mv ~/Downloads/xxx-firebase-adminsdk-xxx.json ./firebase-credentials.json

# .gitignore に追加されていることを確認
grep "firebase-credentials.json" .gitignore
```

---

## 4. 環境変数の設定

### .env ファイル

```bash
# Firebase (Authentication)
FIREBASE_PROJECT_ID=your-firebase-project-id
FIREBASE_API_KEY=AIzaSy...
FIREBASE_AUTH_DOMAIN=your-project.firebaseapp.com
FIREBASE_STORAGE_BUCKET=your-project.appspot.com
GOOGLE_APPLICATION_CREDENTIALS=./firebase-credentials.json
```

### 環境変数の説明

| 変数 | 説明 | 取得場所 |
|------|------|---------|
| `FIREBASE_PROJECT_ID` | プロジェクトID | Firebaseコンソール設定 |
| `FIREBASE_API_KEY` | WebアプリのAPIキー | Firebaseコンソール設定 |
| `FIREBASE_AUTH_DOMAIN` | 認証ドメイン | Firebaseコンソール設定 |
| `FIREBASE_STORAGE_BUCKET` | ストレージバケット | Firebaseコンソール設定 |
| `GOOGLE_APPLICATION_CREDENTIALS` | サービスアカウントJSONパス | ローカルパス |

---

## 5. 認証フロー

### フロントエンド（HTMX + JavaScript）

```html
<!-- templates/pages/login.html -->
<script type="module">
  import { initializeApp } from 'https://www.gstatic.com/firebasejs/10.8.0/firebase-app.js';
  import {
    getAuth,
    signInWithPopup,
    GoogleAuthProvider,
    signInWithEmailAndPassword
  } from 'https://www.gstatic.com/firebasejs/10.8.0/firebase-auth.js';

  const firebaseConfig = {
    apiKey: "{{ settings.FIREBASE_API_KEY }}",
    authDomain: "{{ settings.FIREBASE_AUTH_DOMAIN }}",
    projectId: "{{ settings.FIREBASE_PROJECT_ID }}",
  };

  const app = initializeApp(firebaseConfig);
  const auth = getAuth(app);

  // Googleログイン
  async function loginWithGoogle() {
    const provider = new GoogleAuthProvider();
    const result = await signInWithPopup(auth, provider);
    const idToken = await result.user.getIdToken();

    // IDトークンをHTMXヘッダーに設定
    document.body.setAttribute('hx-headers',
      JSON.stringify({ 'Authorization': `Bearer ${idToken}` })
    );

    window.location.href = '/dashboard';
  }

  // メール/パスワードログイン
  async function loginWithEmail(email, password) {
    const result = await signInWithEmailAndPassword(auth, email, password);
    const idToken = await result.user.getIdToken();

    document.body.setAttribute('hx-headers',
      JSON.stringify({ 'Authorization': `Bearer ${idToken}` })
    );

    window.location.href = '/dashboard';
  }
</script>
```

### バックエンド（FastAPI）

```python
# app/core/firebase_auth.py

import firebase_admin
from firebase_admin import credentials, auth

def initialize_firebase():
    """Firebase Admin SDKを初期化"""
    if firebase_admin._apps:
        return  # 既に初期化済み

    cred_path = settings.GOOGLE_APPLICATION_CREDENTIALS

    if os.path.exists(cred_path):
        # サービスアカウントJSONから初期化
        cred = credentials.Certificate(cred_path)
        firebase_admin.initialize_app(cred)
    else:
        # Cloud Run等ではデフォルト認証を使用
        firebase_admin.initialize_app(
            options={"projectId": settings.FIREBASE_PROJECT_ID}
        )


def verify_firebase_token(token: str) -> dict | None:
    """Firebase IDトークンを検証"""
    try:
        decoded = auth.verify_id_token(token)
        return decoded
    except Exception:
        return None
```

### 依存性注入

```python
# app/dependencies.py

async def get_current_user(
    authorization: str | None = Header(None),
) -> CurrentUser:
    """Firebase認証を検証してユーザー情報を取得"""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="認証が必要です")

    token = authorization.replace("Bearer ", "")
    decoded = verify_firebase_token(token)

    if not decoded:
        raise HTTPException(status_code=401, detail="無効なトークンです")

    return CurrentUser(
        uid=decoded.get("uid"),
        email=decoded.get("email"),
        name=decoded.get("name"),
        picture=decoded.get("picture"),
        email_verified=decoded.get("email_verified", False),
    )
```

---

## 6. セキュリティ設定

### 承認済みドメイン

Firebase Console → Authentication → Settings → 承認済みドメイン

開発環境：
- `localhost`
- `127.0.0.1`

本番環境：
- `your-domain.com`
- `your-app.run.app`（Cloud Run）

### APIキーの制限

Google Cloud Console → APIとサービス → 認証情報

1. Firebase APIキーを選択
2. 「アプリケーションの制限」→ HTTPリファラー
3. 許可するドメインを追加

---

## 7. Cloud Run デプロイ時の設定

### サービスアカウントの設定

Cloud Runでは `GOOGLE_APPLICATION_CREDENTIALS` ファイルは不要です。
代わりにデフォルトのサービスアカウントを使用：

```python
# Cloud Runではファイルなしで初期化
firebase_admin.initialize_app(
    options={"projectId": settings.FIREBASE_PROJECT_ID}
)
```

### Cloud Run サービスアカウントに権限付与

```bash
# Firebase Authentication 管理権限（ユーザー作成・削除・検索）
gcloud projects add-iam-policy-binding YOUR_FIREBASE_PROJECT_ID \
  --member="serviceAccount:YOUR_SERVICE_ACCOUNT@YOUR_GCP_PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/firebaseauth.admin"

# トークン生成権限（パスワードリセットリンク生成に必要）
gcloud projects add-iam-policy-binding YOUR_FIREBASE_PROJECT_ID \
  --member="serviceAccount:YOUR_SERVICE_ACCOUNT@YOUR_GCP_PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/iam.serviceAccountTokenCreator"
```

**注意**: GCPプロジェクトとFirebaseプロジェクトが異なる場合は、**Firebaseプロジェクト**に権限を付与してください。

---

## 8. トラブルシューティング

### よくあるエラー

| エラー | 原因 | 解決方法 |
|--------|------|---------|
| `FIREBASE_PROJECT_ID is not set` | 環境変数未設定 | `.env` ファイルを確認 |
| `Invalid token` | トークンの期限切れ | クライアントで再取得 |
| `auth/popup-blocked` | ポップアップブロック | ブラウザ設定を確認 |
| `auth/unauthorized-domain` | ドメイン未承認 | Firebase Consoleで追加 |

### デバッグ方法

```python
# トークンの内容を確認
import firebase_admin.auth as auth

decoded = auth.verify_id_token(token)
print(f"UID: {decoded['uid']}")
print(f"Email: {decoded.get('email')}")
print(f"Expires: {decoded['exp']}")
```

---

## 9. テスト時のモック

```python
# tests/conftest.py

@pytest.fixture
def mock_firebase_user() -> CurrentUser:
    return CurrentUser(
        uid="test-uid-123",
        email="test@example.com",
        name="Test User",
        picture="https://example.com/photo.jpg",
        email_verified=True,
    )


@pytest.fixture
def client(mock_firebase_user):
    # Firebase初期化をモック
    with patch("app.core.firebase_auth.initialize_firebase"):
        # 認証をモック
        app.dependency_overrides[get_current_user] = lambda: mock_firebase_user
        yield TestClient(app)
```

---

## 関連ドキュメント

- [セットアップガイド](./setup.md)
- [アーキテクチャ概要](./architecture.md)
- [デプロイガイド](./deployment-guide.md)
- [Firebase公式ドキュメント](https://firebase.google.com/docs/auth)

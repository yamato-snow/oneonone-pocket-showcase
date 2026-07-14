# HTMX ガイド

MVP BoostでのHTMX活用ガイドです。

## 基本概念

HTMXは、HTML属性だけでAJAXリクエスト、CSSトランジション、WebSocket、Server-Sent Eventsを実現するライブラリです。

```html
<!-- 従来のJavaScript -->
<script>
  fetch('/api/items')
    .then(r => r.text())
    .then(html => document.getElementById('list').innerHTML = html)
</script>

<!-- HTMX -->
<button hx-get="/api/items" hx-target="#list">更新</button>
```

## 主要属性

### リクエスト

| 属性 | 説明 | 例 |
|------|------|-----|
| `hx-get` | GETリクエスト | `hx-get="/api/items"` |
| `hx-post` | POSTリクエスト | `hx-post="/api/items"` |
| `hx-put` | PUTリクエスト | `hx-put="/api/items/1"` |
| `hx-patch` | PATCHリクエスト | `hx-patch="/api/items/1"` |
| `hx-delete` | DELETEリクエスト | `hx-delete="/api/items/1"` |

### ターゲット

| 属性 | 説明 | 例 |
|------|------|-----|
| `hx-target` | レスポンスの挿入先 | `hx-target="#result"` |
| `hx-swap` | 挿入方法 | `hx-swap="innerHTML"` |

**hx-swap の値:**
- `innerHTML` (デフォルト): 内部を置換
- `outerHTML`: 要素自体を置換
- `beforeend`: 内部の末尾に追加
- `afterend`: 要素の後に追加
- `delete`: 要素を削除
- `none`: 何もしない

### トリガー

```html
<!-- クリック（デフォルト） -->
<button hx-get="/api" hx-trigger="click">

<!-- キー入力（デバウンス付き） -->
<input hx-get="/api/search" hx-trigger="keyup changed delay:300ms">

<!-- 表示時 -->
<div hx-get="/api/more" hx-trigger="revealed">

<!-- ロード時 -->
<div hx-get="/api/data" hx-trigger="load">

<!-- 定期実行 -->
<div hx-get="/api/status" hx-trigger="every 5s">
```

## パターン集

### 1. リスト更新

```html
<!-- リスト -->
<div id="item-list">
    {% for item in items %}
    <div class="item">{{ item.title }}</div>
    {% endfor %}
</div>

<!-- 追加フォーム -->
<form hx-post="/api/items"
      hx-target="#item-list"
      hx-swap="beforeend"
      hx-on::after-request="this.reset()">
    <input name="title" required>
    <button type="submit">追加</button>
</form>
```

### 2. インライン編集

```html
<!-- 表示モード -->
<div id="item-1">
    <span>{{ item.title }}</span>
    <button hx-get="/api/items/1/edit"
            hx-target="#item-1"
            hx-swap="outerHTML">編集</button>
</div>

<!-- 編集モード (サーバーから返す) -->
<form id="item-1"
      hx-put="/api/items/1"
      hx-target="this"
      hx-swap="outerHTML">
    <input name="title" value="{{ item.title }}">
    <button type="submit">保存</button>
    <button hx-get="/api/items/1"
            hx-target="#item-1"
            hx-swap="outerHTML">キャンセル</button>
</form>
```

### 3. 削除確認

```html
<button hx-delete="/api/items/1"
        hx-target="closest .item"
        hx-swap="outerHTML"
        hx-confirm="削除してもよろしいですか？">
    削除
</button>
```

### 4. 無限スクロール

```html
<div id="item-list">
    {% for item in items %}
    <div class="item">{{ item.title }}</div>
    {% endfor %}

    <!-- トリガー -->
    <div hx-get="/api/items?offset=20"
         hx-trigger="revealed"
         hx-swap="afterend">
    </div>
</div>
```

### 5. モーダル

```html
<!-- トリガー -->
<button hx-get="/api/items/new"
        hx-target="#modal-container"
        hx-swap="innerHTML">
    新規作成
</button>

<!-- コンテナ -->
<div id="modal-container"></div>

<!-- サーバーから返すモーダル -->
<div class="modal fade" id="item-modal">
    <div class="modal-dialog">
        <div class="modal-content">
            <form hx-post="/api/items">
                ...
            </form>
        </div>
    </div>
</div>
<script>new bootstrap.Modal('#item-modal').show()</script>
```

### 6. SSEストリーミング (AIチャット)

> **注意**: SSEストリーミングはPOSTメソッドで実装されているため、HTMX SSE拡張ではなく **Fetch API + Alpine.js** を使用しています。

```html
<!-- Alpine.js + Fetch によるSSEストリーミング実装 -->
<div x-data="{ response: '', isLoading: false }">
    <div x-text="response" style="white-space: pre-wrap;"></div>

    <button @click="streamChat()">送信</button>
</div>

<script>
async function streamChat() {
    const response = await fetch('/api/v1/ai/chat/stream', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${currentIdToken}`
        },
        body: JSON.stringify({ message: 'Hello', provider: 'openai' })
    });

    // ReadableStreamでSSEを処理
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let result = '';

    while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value);
        for (const line of chunk.split('\n')) {
            if (line.startsWith('data: ')) {
                const data = line.slice(6);
                if (data === '[DONE]') break;
                result += data;
            }
        }
    }
}
</script>
```

> 完全な実装は `app/templates/pages/chat.html` を参照してください。

## FastAPI側の実装

### HTMLフラグメントを返す

```python
from fastapi import Request
from fastapi.templating import Jinja2Templates

templates = Jinja2Templates(directory="app/templates")

@router.get("/items")
async def list_items(request: Request, db: DBSession):
    items = await get_items(db)
    return templates.TemplateResponse(
        request,
        "components/item-list.html",
        {"items": items}
    )
```

### SSEストリーミング

```python
from fastapi.responses import StreamingResponse

@router.post("/chat/stream")  # /api/v1/ai/chat/stream
async def stream_chat(request: ChatRequest, user: AuthenticatedUser):
    async def generate():
        async for chunk in llm.chat_stream(request.message):
            yield f"data: {chunk}\n\n"
        yield "event: done\ndata: \n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream"
    )
```

## ベストプラクティス

1. **ローディング表示**: `hx-indicator` を活用
2. **エラーハンドリング**: `hx-on::response-error` でハンドル
3. **楽観的UI**: `hx-swap-oob` で複数箇所を更新
4. **デバウンス**: 検索には `delay:300ms` を使用
5. **確認ダイアログ**: 削除には `hx-confirm` を使用

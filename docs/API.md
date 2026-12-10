# API reference (D4)

Base URL: `https://<host>`. All JSON API routes sit under `/api`, accept and
return `application/json`, and rate limit per client IP (429 with
`Retry-After`). Errors share one shape:

```json
{ "ok": false, "error": "Enter a valid Game ID (digits only, 5+)" }
```

The `error` string is written for customers and is displayed verbatim.

## Rate limits

| Endpoint | Limit |
|---|---|
| `POST /api/player/check` | 30 / min |
| `POST /api/coupon` | 20 / min |
| `POST /api/orders` | 15 / min |
| `GET /api/orders/<id>` | 60 / min |
| `POST /api/orders/<id>/payment` | 15 / min |
| `POST /api/payments/webhook` | 120 / min |
| `POST /api/payments/<id>/demo-confirm` | 15 / min |
| `POST /api/subscribe` | 10 / min |
| `POST /admin/login` | 5 / min |
| `GET /api/games`, `/api/games/<id>` | unlimited |

Set `RATELIMIT_ENABLED=0` to disable (tests, load tests).

## Catalog

### `GET /api/games`
Array of game objects. `products` is ordered and already filtered to active
rows.

```json
[{
  "id": "pubg", "name": "PUBG Mobile",
  "logo": ["PUBG", "MOBILE"],
  "grad": "linear-gradient(180deg,#5a4a3a,#1c1610)",
  "color": "#f59e0b", "unit": "UC",
  "products": [{"title": "60 UC", "price": 0.99, "kind": "coin", "image": ""}],
  "server": null, "servers": [],
  "flag": false, "cover": "", "icon": "", "banner": "/static/img/banners/pubg.svg"
}]
```

### `GET /api/games/<id>`
One game object, or 404 with `{"ok": false, "error": "Game not found"}`.

## Customer flow

### `POST /api/player/check`
```json
{ "game_id": "mlbb", "uid": "123456", "server": "1234" }
```
→ `200 {"ok": true, "name": "DragonSlayer_X"}`

`uid` must be digits, 5+. `server` is required for games with `server: "text"`
or `"select"` and ignored otherwise. The lookup is a **mock** (hash of the ID).

### `POST /api/coupon`
```json
{ "code": "ella10" }
```
→ `200 {"ok": true, "code": "ELLA10", "discount": 0.1}`

`400` for unknown, disabled, expired or used-up codes, with the reason in
`error`.

### `POST /api/orders`
```json
{
  "game_id": "pubg", "uid": "888888", "server": null,
  "item": 1, "pay": "khqr", "coupon": "ELLA10"
}
```
`item` is the **0-based index** into the game's `products`. `pay` must be
`"khqr"`; `"wallet"` is retired and answers with its own message.

→ `201 {"ok": true, "order": {...}}`

```json
{
  "id": "8E283BB5FD3A1C47", "game_id": "pubg", "player_id": "888888",
  "server": null, "player_name": "PRO_Gamer_KH",
  "item": "325 UC", "subtotal": 4.99, "discount": 0.1, "total": 4.49,
  "coupon": "ELLA10", "pay_method": "khqr", "status": "pending_payment",
  "created_at": "2026-12-09T15:22:01+00:00", "customer_id": null
}
```

The server prices the order from the catalog; a `total` in the body is ignored.
The coupon's use counter increments in the same transaction.

### `GET /api/orders/<id>`
The same order object. **No authentication** — the 64-bit id is the credential,
so treat it as a secret.

## Payment

### `POST /api/orders/<id>/payment`
Creates (or reuses) a payment intent for a `pending_payment` order.

```json
{
  "id": "A1B2C3D4E5F60718", "order_id": "8E283BB5FD3A1C47",
  "amount": 4.49, "status": "pending",
  "qr": "KHQR|8E283BB5FD3A1C47|4.49|1AF27041",
  "qr_svg": "data:image/svg+xml;charset=utf-8,...",
  "created_at": "2026-12-09T15:22:05+00:00", "paid_at": null
}
```

`400` when the order is already paid, expired or cancelled. `qr_svg` is a
scannable QR rendered by `segno`; `qr` is the raw payload.

### `POST /api/payments/webhook`
The provider callback. Body is the exact bytes the provider signed, with the
hex HMAC-SHA256 in the `X-Signature` header:

```
X-Signature: <hmac_sha256(PAYMENT_SECRET, body)>
```

```json
{ "payment_id": "A1B2C3D4E5F60718", "status": "paid", "amount": 4.49 }
```

→ `200 {"ok": true, "order": {...}}` with the order now `paid`.

Rejected with `400` when: the signature is wrong, the status is unknown, the
amount (compared in cents) differs, or the order is no longer payable.
A repeated `paid` event for a settled payment is a **no-op**, so provider
retries cannot double-count.

### `POST /api/payments/<id>/demo-confirm`
Classroom only. Builds a correctly signed event and pushes it through the same
handler. Returns `404` when `PAYMENT_DEMO=0`.

## Newsletter

### `POST /api/subscribe`
```json
{ "email": "fan@example.com" }
```
→ `200 {"ok": true}`. Duplicates are ignored, not an error.

## Page routes (not JSON)

| Route | Purpose |
|---|---|
| `GET /` | home, `?q=` filters the grid |
| `GET /game/<id>` | top-up page |
| `GET /order/<id>` | customer receipt; polls itself while pending |
| `GET /login`, `POST /login` | customer sign-in |
| `GET /register`, `POST /register` | customer sign-up |
| `POST /logout` | customer sign-out |
| `GET /account` | "My orders" |
| `GET /lang/<en\|km>` | sets the language cookie, redirects back |

## Admin routes (session + CSRF)

All admin POSTs require the `csrf_token` form field. Wrong role → `403`.

| Route | Role | Purpose |
|---|---|---|
| `GET/POST /admin/login` | — | sign in / throttle |
| `POST /admin/logout` | any | sign out |
| `GET /admin/` | any | dashboard, `?days=7\|14\|30` |
| `GET /admin/orders` | any | filters: `status`, `game`, `q`, `date_from`, `date_to`, `page` |
| `GET /admin/orders.csv` | any | same filters, CSV export |
| `GET /admin/orders/<id>` | any | detail + history |
| `POST /admin/orders/<id>/status` | any | `status`, `note`; refund needs administrator |
| `GET /admin/games` | any | catalog overview |
| `GET /admin/games/<id>` | administrator | price/active editor |
| `POST /admin/games/<id>/active` | administrator | enable/disable a game |
| `POST /admin/games/<id>/products/<pid>` | administrator | `price`, `active` |
| `GET /admin/coupons` | administrator | coupon list |
| `POST /admin/coupons` | administrator | `code`, `discount`, `expires_at`, `max_uses` |
| `POST /admin/coupons/<code>/active` | administrator | enable/disable |
| `GET /admin/staff` | administrator | accounts |
| `POST /admin/staff` | administrator | `username`, `password`, `role` |
| `POST /admin/staff/<id>/active` | administrator | enable/disable |
| `POST /admin/staff/<id>/password` | administrator | reset password |
| `GET /admin/subscribers`, `.csv` | administrator | newsletter list/export |

## Status model

```
pending_payment ──> paid ──> processing ──> delivered ──> refunded
        │              │            ├──> delivery_failed ──> processing / refunded
        │              │            └──> refunded
        │              └──> refunded
        ├──> cancelled
        └──> expired
```

Revenue counts `paid`, `processing`, `delivered`.

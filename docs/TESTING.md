# Testing the project

Two layers: the automated suite (fast, repeatable, what CI would run) and a
manual script (a human clicking through what the suite cannot see). Do both
before a demo.

## 1. Quick reference

```powershell
# From the project root.
.\.venv\Scripts\python -m pytest  ## everything
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider #Ingnor Catch

```

Expect **145 passed**. If a test fails only on your machine, check that you are
using `.venv` — the system Python has no pytest.

## 2. What the automated suite covers

| File | Covers |
|---|---|
| `test_api.py` | prices computed server-side, validation, unknown IDs, JSON 404 |
| `test_pages.py` | home, search, top-up page, receipt, print hooks, 404 |
| `test_admin.py` | login, CSRF, filters, CSV, detail, history, acceptance flow |
| `test_admin_security.py` | no default password, random SECRET_KEY, login throttle |
| `test_payments.py` | intents, signed webhook, replay, amount mismatch, demo off |
| `test_expiry.py` | 10-minute window, QR clock, paid orders are exempt |
| `test_suppliers.py` | delivery success, 3 retries, failure, retry after failure |
| `test_roles.py` | operator vs administrator, staff CRUD, last-admin guard |
| `test_coupons.py` | seeding, discount, expiry, use limit, counter, admin screen |
| `test_catalog.py` | seeding, price edit, disabling a product or a game |
| `test_accounts.py` | register, login, own-orders-only, CSRF |
| `test_i18n.py` | language switch, cookie, fallback |
| `test_banner.py` | announcement bar content, Khmer variant, off switch |
| `test_security.py` | headers, CSP, HSTS, no-store on admin |
| `test_errors.py` | 405/500 pages and JSON variants |
| `test_proxy.py` | `TRUST_PROXY` opt-in |

## 3. Manual end-to-end script

Start clean so old data cannot confuse you:

```powershell
Remove-Item instance\topup.db                      # optional: fresh database
.\.venv\Scripts\flask --app ellastore init-admin     # set a password
.\.venv\Scripts\flask --app ellastore seed-demo
.\.venv\Scripts\python run.py                        # http://127.0.0.1:5000
```

| # | Do this | Expect |
|---|---|---|
| 1 | Open `/` | hero, promo carousel, 10 game cards, 4 feature cards |
| 2 | Type `free` in search | only Free Fire remains; Clear resets |
| 3 | Click the heart on a card, reload | heart stays on (localStorage) |
| 4 | Switch to `ខ្មែរ` | UI in Khmer, `<html lang="km">`, switch shows `English` |
| 5 | Open PUBG, enter `888888`, Check player | a fake nickname appears |
| 6 | Pick a product, apply `ELLA10` | total drops 10%, message "Coupon ELLA10: 10% off" |
| 7 | Click Apply again with the box cleared | coupon removed, total restored |
| 8 | Pay now | receipt with QR, payload, amount, countdown near 10:00 |
| 9 | Click "I have paid (demo)" | status becomes paid, delivery runs, receipt says delivered |
| 10 | Open the order link `/order/<id>` | same order, status pill, paid date |
| 11 | Sign up, buy again, open `/account` | only your orders, newest first |
| 12 | Track form in the footer with the order number | opens that receipt |
| 13 | Print the receipt (`Ctrl+P`) | only the receipt, no header/footer/buttons |

## 4. Admin and roles

Log in at `/admin` (the password from `init-admin`).

| # | Do this | Expect |
|---|---|---|
| 1 | Dashboard | revenue, awaiting payment, awaiting acceptance, delivery failed tiles |
| 2 | Orders → status tabs, date filters, export CSV | counts match the tabs; CSV downloads |
| 3 | Open a **paid** order | Accept order / Reject and refund |
| 4 | Accept order | delivered by the supplier; history gains two rows |
| 5 | Buy with player ID `888880`, accept it | `delivery_failed`, red dashboard tile, Retry button |
| 6 | Staff → create an operator, sign in as them | refund/subscribers/staff return 403 |
| 7 | Coupons → create `TEST20` (0.20, 2 uses) | usable twice, then "used up" |
| 8 | Games → Manage → change a price | storefront shows the new price, orders use it |
| 9 | Games → Manage → disable a game | it disappears from `/` and `/game/<id>` is 404 |
| 10 | Log out, try `/admin` | redirected to login |

## 5. Negative and security checks

| Test | How | Expect |
|---|---|---|
| CSRF | Post an admin form without `csrf_token` | 400 |
| Login throttle | 6 wrong passwords in a minute | 429 with `Retry-After` |
| Order API throttle | 16 orders in a minute from one IP | 429 after 15 |
| Webhook signature | POST `/api/payments/webhook` with a bad signature | 400, order unchanged |
| Replay | send the same signed event twice | second is a no-op |
| Expiry | backdate an order's QR by 11 minutes, reload | status `expired`, no payment possible |
| Demo endpoint off | `PAYMENT_DEMO=0`, restart, POST `demo-confirm` | 404 |
| Session cookie | already done in tests | `HttpOnly`, `SameSite=Lax`; `Secure` with the env flag |

## 6. What the suite cannot check

- **JavaScript behaviour.** Player check, coupon, totals, the QR panel and the
  carousel are verified only by `node --check` and by reading the markup. A
  browser pass is required — that is steps 3–13 above.
- **Layout.** Nothing has been checked at 360 px, or on Safari.
- **Khmer wording.** The strings are mine; a native speaker should read
  `ellastore/i18n.py`.
- **Real payment / supplier.** Both are sandboxes.

## 7. Load test (D7)

```powershell
.\.venv\Scripts\python -m pip install -r requirements-load.txt
.\.venv\Scripts\python -m locust -f locustfile.py --host http://127.0.0.1:5055
```

Open http://localhost:8089, set **50 users, spawn rate 5/s**, run for two
minutes. Watch the 95th percentile and the failure count. Expect some 429s
because the order endpoint allows 15 per minute per IP; for a pure capacity
number, start the server with `RATELIMIT_ENABLED=0` and note that in the report.

A completed run is recorded in `docs/LOAD_TEST.md`: 50 users, 358 requests,
0 % failures, 95th percentile 31 ms, plus the one 50-second outlier worth
knowing about.

## 8. Deployment smoke test

Once `docs/DEPLOY.md` is executed, run its §7 checklist against the public URL.
Those checks (TLS, HSTS, JSON API, 302 on `/admin`, 400 on the webhook) are the
difference between "deployed" and "deployed correctly".

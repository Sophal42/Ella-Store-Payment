# Video demo script (5-8 minutes)

Three speakers, one screen share, one recorded take. Target **7:15**.

| Time | Who | Screen |
|---|---|---|
| 0:00-0:30 | Front-end | Home page |
| 0:30-3:00 | Front-end | Storefront -> top-up -> receipt -> account |
| 3:00-5:10 | Back-end | Terminal + `/admin` |
| 5:10-7:00 | QA | Terminal (pytest) + one fixed bug |
| 7:00-7:15 | Back-end | Home page, closing |

Before recording, set the browser zoom to 110-125%, close other tabs, and
pre-start the server so nobody waits on a boot screen.

---

## 0:00-0:30 — Opening (Front-end)

**SAY:**
"We are Group [3], and our project is **Ella Store** — a game top-up shop for
Cambodia. Customers pay with ABA KHQR, the shop accepts and delivers the order,
and one small admin panel runs the whole store.

I am [Chhim Sophal] and I worked on the front-end. [Chan puleur] did the back-end, and [Seng sodevit]
did QA and testing. We will show the store first, then how it works under the
hood, then how we tested it."

**DO:** be on the home page already.

---

## 0:30-3:00 — Front-end (2:30)

**SAY / DO, in order:**

1. "This is the storefront. It is server-rendered with Jinja templates, one CSS
   file and one JavaScript module. There is no build step and no front-end
   framework, so the page is fast and easy to deploy."
   **DO:** scroll slowly down the home page.

2. "At the top there is an announcement bar. It can be dismissed, and the
   dismissal is remembered in the browser. Below it, the promo carousel and the
   game catalogue."
   **DO:** click the banner's X, then use the carousel arrow once.

3. "Search is server-side: `?q=free` filters the catalogue on the server."
   **DO:** type `free`, press Enter, then click Clear.

4. "The heart is a favourite. It is stored in the browser with localStorage —
   no account needed."
   **DO:** click one heart, reload, point at it still on.

5. "We support English and Khmer. The switch stores a cookie; the whole
   interface, including the banner and the receipt, follows it."
   **DO:** click `ខ្មែរ`, show the Khmer home page, then click `English`.

6. Example !!! "Now a purchase. I open PUBG, enter a player ID, and the server checks it."
   **DO:** open PUBG, type `888888`, click **Check player** — a fake nickname
   appears (the provider is mocked).

7. "I choose 325 UC, then apply the coupon ELLA10."
   **DO:** select the product, apply `ELLA10`. Point at the total changing from
   `$4.99` to `$4.49`.

8. "Pay now. The server creates the order and a payment intent, and returns a
   KHQR code."
   **DO:** click **Pay now**. The receipt shows the order number, the QR, the
   payload, the amount and a ten-minute countdown.

9. "While nobody pays, the page checks the order every five seconds. For the
   demo I use the fake 'I have paid' button, which sends the same signed event
   the bank would send."
   **DO:** click **I have paid (demo)**. Wait for the status to move.

10. "Every order also has a permanent page. The order number is the only key,
    so the customer can bookmark it."
    **DO:** click the order number -> `/order/<id>`, show the status pill.

11. "Finally, accounts are optional. A guest can still buy. Signing in only
    attaches orders to an account so they appear here."
    **DO:** open `/register`, create an account, show `/account`.

12. "On a narrow screen the game menu becomes a toggle."
    **DO:** make the window narrow, click the hamburger once.

---

## 3:00-5:10 — Back-end (2:10)

**SAY / DO:**

1. "The back-end is Flask. `create_app()` is an application factory; blueprints
   split the storefront, the JSON API, customer accounts and the admin panel.
   Business rules live in a `services` package, so they can be tested without a
   request."
   **DO:** show `ellastore/__init__.py` and the `services/` folder briefly.

2. "The server is the source of truth for money. The browser total is
   cosmetic. If I send a fake price with the order, the server ignores it."
   **DO:** in the terminal, run the order request with `"total": 0.01` (see the
   command in the checklist). The response shows `"total": 4.99`.

3. "Storage is SQLite in WAL mode: one file, real transactions, easy backup.
   The schema is in `db.py` — no ORM, which keeps the project small."

4. "Payments have the shape of a real gateway. Asking for a payment creates an
   intent with a KHQR payload and a QR image. The provider later calls our
   webhook with an HMAC-SHA256 signature. We check the signature, the amount in
   cents, and we make a replay a no-op, so a retry cannot double-count."
   **DO:** open `/admin`, sign in (`admin` / `admin123`), show the dashboard
   tiles: revenue, awaiting payment, awaiting acceptance, failed delivery.

5. "Orders follow a state machine: pending payment, paid, processing,
   delivered, and the failure paths — expired, cancelled, refunded. The admin
   panel refuses illegal moves, and every change is appended to the order
   history with the actor and a note."
   **DO:** open a **paid** order, show Accept / Reject, then open History.

6. "Security is in one place: `security.py` sets the CSP and the other headers
   on every response. Forms carry CSRF tokens, the API is rate-limited, and
   passwords are hashed. Secrets stay in `instance/config.py`, which is
   gitignored — never in the repository."
   **DO:** optional: run the login throttle (six bad passwords -> 429). Keep
   this short if time is tight.

7. "For deployment the repo has a gunicorn entry point, an nginx config, a
   systemd unit and a backup runbook in `docs/DEPLOY.md`."

---

## 5:10-7:00 — QA and testing (1:50)

**SAY / DO:**

1. "My part is testing. I tried to break the store before a customer did, in
   three layers: an automated test suite, a manual script, and a load test.

   The suite is **145 tests** across 17 files, run with pytest."
   **DO:** run the short selection (command in the checklist). It finishes in a
   couple of seconds and shows the regression tests by name.

2. "Every bug we found is now a test. Three examples:

   - A malformed JSON body — a list where a string was expected — used to
     return a **500**. It now returns **400** with a readable message, because
     bad input is not a server error.
   - A **late payment callback** could move an order that was already
     `delivered` back to `paid`. The money was fine, but the status regressed.
     Now the callback settles the payment without touching a finished order.
   - Our CSV exports could carry a **spreadsheet formula**: an address like
     `=1+1@example.com` is a valid email, and Excel would run it. Cells that
     start with `=`, `+`, `-` or `@` are now escaped."

   **DO:** show the test names scrolling (the `-k` run), or open
   `tests/test_payments.py` at the regression test.

3. "We also test the negative paths: CSRF missing -> 400, six bad admin
   logins -> 429 with `Retry-After`, a forged webhook signature -> 400, a
   replayed webhook -> no change, and a payment code that expires after ten
   minutes."

4. "What the suite cannot see — JavaScript behaviour and layout — is covered by
   the manual script in `docs/TESTING.md`. We also run a Locust load test, and
   the suite is the same thing CI would run."

5. "So: 145 passing tests, one per fixed bug, and a manual checklist for the
   parts a test client cannot click."

---

## 7:00-7:15 — Close (Back-end or all three)

**SAY:**
"That is Ella Store: a storefront a customer can use in English or Khmer, a
back-end that never trusts the browser for money, and a test suite that keeps
the bugs we found from coming back. The code and the deployment and testing
runbooks are in the repository. Thank you."

---

## Before you record

Already prepared on this machine:

- **Admin login:** `admin` / `admin123` (local `instance/config.py`, gitignored —
  do not open that file on camera).
- **Demo data:** 80 seeded orders spread over the last 30 days, 12 subscribers,
  the `ELLA10` coupon and the catalogue. Statuses include delivered, paid,
  pending, refunded and cancelled, so the dashboard has something to show.

Do these once:

1. Rename the cover so the game art shows:
   `ellastore\static\img\games\MBLL.jpg` -> `mlbb.jpg`.
2. Start the server:

   ```powershell
   .\.venv\Scripts\python run.py
   ```

   Open http://127.0.0.1:5000 and http://127.0.0.1:5000/admin (log in once to
   check).
3. Terminal font at 16+ px, zoom the browser to 110-125%.
4. If you re-record, reset the demo data:

   ```powershell
   Remove-Item "$env:LOCALAPPDATA\EllaStore\topup.db"
   .\.venv\Scripts\python -m flask --app ellastore seed-demo --count 80
   ```

   (Use `python -m flask`, not `flask` — the console-script wrapper on this
   machine cannot see the temporary `segno` fallback.)

### Commands for the two terminal moments

Price authority (back-end, step 2). The request says `"total": 0.01`; the table
prints the server's price:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:5000/api/orders -Method Post -ContentType "application/json" -Body '{"game_id":"pubg","uid":"888888","item":1,"pay":"khqr","total":0.01}' |
  Select-Object -ExpandProperty order | Select-Object id, item, total | Format-Table -AutoSize
```

QA (step 1):

```powershell
.\.venv\Scripts\python -m pytest -q -k "late or malformed or non_ascii or csv"
```

## If the live demo fails

- Keep the server already running; if it dies, switch to the screenshots you
  took during rehearsal — do not debug on camera.
- Record in segments (intro, front-end, back-end, QA, close) and join them in
  editing. A cut is invisible; a 40-second stack trace is not.
- Rehearse once with a timer. If you are over 8 minutes, cut the favourites
  demo and the login throttle; they are the easiest to drop.

## Likely questions

| Question | Short answer |
|---|---|
| Why SQLite and not Postgres? | One server, small dataset; WAL gives real transactions and a one-file backup. Postgres is the next step if we scale out. |
| How do you stop price tampering? | The client total is ignored. `services/orders.py` recomputes the price from the catalogue, then applies the coupon server-side. |
| What if the webhook is forged or replayed? | HMAC-SHA256 over the raw body is checked first; the amount is compared in cents; a settled payment makes later events a no-op. |
| Where are the secrets? | `instance/config.py`, gitignored, plus environment variables in production. `init-admin` rotates them. |
| What happens if nobody pays? | The order expires after ten minutes, the QR panel locks, and the sweep marks it `expired`. |
| What is not finished? | No real payment gateway or supplier — both are sandboxes. JavaScript behaviour and layout are checked manually, not by pytest. |
| How would you scale it? | Postgres, Redis for rate limits, several gunicorn workers, object storage for images. |
| What did QA actually find? | The 500s on malformed input, the delivered-order regression, the CSV formula injection, and the non-ASCII crash in the admin login. |
| How did the team split the work? | Front-end templates/JS/CSS, back-end services/routes/admin, QA tests and the manual script; the git history shows the work. |

# Deployment runbook

Target: one Ubuntu 24.04 VPS, one domain, HTTPS, SQLite on disk. This is the
deployment the proposal promises as D2. It takes about an hour the first time.

Placeholders: `ellastore.example.com` (domain), `203.0.113.10` (server IP).

## 0. What you need first

- A VPS with root SSH access (1 GB RAM is enough).
- A domain whose A record points at the server.
- The repository URL: `https://github.com/Sophal42/Ella-Store-Payment`.

## 1. Base server

```bash
adduser --system --group --home /srv/ellastore ellastore
apt update && apt install -y python3-venv nginx sqlite3 ufw
ufw allow OpenSSH && ufw allow 'Nginx Full' && ufw --force enable
```

## 2. Code and dependencies

```bash
cd /srv/ellastore
sudo -u ellastore git clone https://github.com/Sophal42/Ella-Store-Payment.git .
sudo -u ellastore python3 -m venv .venv
sudo -u ellastore .venv/bin/pip install -r requirements-prod.txt
```

`requirements-prod.txt` adds gunicorn; the app itself is the same code the
tests run against.

## 3. Secrets (this is the step people skip)

```bash
sudo -u ellastore .venv/bin/flask --app ellastore init-admin
```

It asks for a password and writes `instance/config.py` (SECRET_KEY + admin
hash) and the `admin_users` row. There is **no default password**; without this
step the panel returns 503 by design.

Then `/etc/ellastore.env`, owned by root and mode 600:

```bash
sudo install -m 600 -o root -g root /dev/null /etc/ellastore.env
sudo tee /etc/ellastore.env > /dev/null <<'EOF'
PAYMENT_SECRET=replace-with-a-long-random-string
PAYMENT_DEMO=0
SESSION_COOKIE_SECURE=1
TRUST_PROXY=1
TOPUP_DB=/srv/ellastore/instance/topup.db
EOF
sudo chown root:ellastore /etc/ellastore.env
```

Why each line:

| Variable | Effect |
|---|---|
| `PAYMENT_SECRET` | signs webhook callbacks; must match the provider's key |
| `PAYMENT_DEMO=0` | removes `/api/payments/<id>/demo-confirm` — never leave it on in public |
| `SESSION_COOKIE_SECURE=1` | the session cookie is not sent over plain HTTP |
| `TRUST_PROXY=1` | rate limits key on the real client IP from nginx, not 127.0.0.1 |
| `TOPUP_DB` | absolute path; the default is relative to the app |

The database file must be writable by the service user:

```bash
sudo chown ellastore:www-data /srv/ellastore/instance /srv/ellastore/instance/*.db*
```

## 4. Service

```bash
sudo cp deploy/ellastore.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now ellastore
sudo systemctl status ellastore          # active (running)
curl -I http://127.0.0.1:8000/            # 200
```

**One worker on purpose.** SQLite has a single writer, and the catalog cache
and the rate limiter live in the process, so a second worker would give
inconsistent limits and stale prices. `--threads 4` keeps concurrency for a
pilot; going further means moving those two pieces to Redis/a shared store.

## 5. Nginx and HTTPS

```bash
sudo cp deploy/nginx.conf /etc/nginx/sites-available/ellastore
sudo ln -s /etc/nginx/sites-available/ellastore /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx

sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d ellastore.example.com
```

certbot rewrites the HTTP block to redirect and reloads nginx. Renewal is
handled by the `certbot.timer` package.

## 6. Backups

Daily logical backup (safe while the app is running):

```bash
sudo install -d -m 750 -o ellastore -g ellastore /var/backups/ellastore
sudo -u ellastore tee /srv/ellastore/backup.sh > /dev/null <<'EOF'
#!/bin/sh
sqlite3 /srv/ellastore/instance/topup.db ".backup '/var/backups/ellastore/$(date +%F).db'"
find /var/backups/ellastore -name '*.db' -mtime +14 -delete
EOF
sudo chmod 750 /srv/ellastore/backup.sh

( crontab -u ellastore -l 2>/dev/null; echo "30 2 * * * /srv/ellastore/backup.sh" ) | sudo crontab -u ellastore -
```

Restore once, on purpose, before calling D2 done:

```bash
sudo systemctl stop ellastore
sudo -u ellastore cp /var/backups/ellastore/2026-12-09.db /srv/ellastore/instance/topup.db
sudo systemctl start ellastore
```

## 7. Verification checklist

Run these against the public URL, not localhost:

```bash
curl -sI https://ellastore.example.com/ | head -1                 # 200
curl -sI https://ellastore.example.com/ | grep -i strict-transport # HSTS
curl -s  https://ellastore.example.com/api/games | head -c 80     # JSON
curl -s -o /dev/null -w '%{http_code}\n' https://ellastore.example.com/admin/  # 302
curl -s -o /dev/null -w '%{http_code}\n' -X POST https://ellastore.example.com/api/payments/webhook  # 400, not 404
```

Then, in a browser:

1. Sign in at `/admin` with the password from step 3.
2. Buy one top-up with Player ID `888888` → should reach **delivered**.
3. Buy one with `888880` → **delivery_failed**, and the dashboard tile turns red.
4. Create an operator in **Staff**, sign in as them: refunds and subscribers must return 403.
5. Switch the storefront to Khmer and back.
6. `/api/payments/<id>/demo-confirm` must now return **404** (demo mode is off).

## 8. Rollback

```bash
cd /srv/ellastore
sudo -u ellastore git log --oneline -5
sudo -u ellastore git checkout <previous-sha>
sudo systemctl restart ellastore
```

Schema changes in this project are additive (`CREATE TABLE IF NOT EXISTS`,
one `ALTER TABLE` guarded by a column check), so an older commit still reads a
newer database. Keep the backup from step 6 anyway.

## 9. Known limitations to state in the report

- **No real payment provider.** `PAYMENT_SECRET` is a placeholder; the QR is a
  KHQR-shaped payload, not a registered merchant code.
- **No real supplier.** `services/suppliers.py` is a sandbox that rejects IDs
  ending in `0`.
- **Player lookup is a mock** — a hash of the ID.
- **Rate limits and catalog cache are per process**, which is why the unit runs
  one worker.
- **HTTPS only at nginx.** The Flask process listens on loopback, unencrypted.

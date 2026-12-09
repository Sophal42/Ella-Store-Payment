"""Database access.

One SQLite connection per request, opened lazily and closed by the app
teardown hook. The schema is small, so it lives here instead of a migrations
tool.
"""

import sqlite3
from datetime import datetime, timezone

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
    id          TEXT PRIMARY KEY,
    game_id     TEXT NOT NULL,
    player_id   TEXT NOT NULL,
    server      TEXT,
    player_name TEXT,
    item        TEXT NOT NULL,
    subtotal    REAL NOT NULL,
    discount    REAL NOT NULL,
    total       REAL NOT NULL,
    coupon      TEXT,
    pay_method  TEXT NOT NULL,
    status      TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    customer_id INTEGER
);

-- The admin table and dashboard both sort and filter on these.
CREATE INDEX IF NOT EXISTS orders_created_at ON orders (created_at DESC);
CREATE INDEX IF NOT EXISTS orders_status ON orders (status);

CREATE TABLE IF NOT EXISTS subscribers (
    email      TEXT PRIMARY KEY,
    created_at TEXT NOT NULL
);

-- Customer accounts are optional: guest checkout still works. An order keeps a
-- nullable link so a customer can see the orders they placed while signed in.
CREATE TABLE IF NOT EXISTS customers (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    name          TEXT,
    created_at    TEXT NOT NULL
);

-- One row per attempt to collect money for an order. `qr` is what the customer
-- scans; `status` tracks whether the provider has confirmed it.
CREATE TABLE IF NOT EXISTS payments (
    id         TEXT PRIMARY KEY,
    order_id   TEXT NOT NULL,
    amount     REAL NOT NULL,
    status     TEXT NOT NULL,
    qr         TEXT NOT NULL,
    created_at TEXT NOT NULL,
    paid_at    TEXT
);

CREATE INDEX IF NOT EXISTS payments_order ON payments (order_id, status);

-- Append-only history. The orders table only holds the current status, which
-- cannot answer "when did this become paid, and who cancelled it".
CREATE TABLE IF NOT EXISTS order_events (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id   TEXT NOT NULL,
    status     TEXT NOT NULL,
    actor      TEXT,
    note       TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS order_events_order ON order_events (order_id, id);

-- One row per attempt to hand a paid order to the supplier. Kept separate from
-- order_events because an order can have several failed attempts before one
-- succeeds, and the failure message is worth keeping for support.
CREATE TABLE IF NOT EXISTS supplier_requests (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id    TEXT NOT NULL,
    attempt     INTEGER NOT NULL,
    result      TEXT NOT NULL,
    supplier_ref TEXT,
    message     TEXT,
    created_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS supplier_requests_order ON supplier_requests (order_id, id);

-- The catalog moved out of catalog.py. `logo` and `servers` are JSON arrays;
-- inactive rows simply disappear from the storefront.
CREATE TABLE IF NOT EXISTS games (
    id         TEXT PRIMARY KEY,
    name       TEXT NOT NULL,
    logo       TEXT NOT NULL,
    grad       TEXT NOT NULL,
    color      TEXT NOT NULL,
    unit       TEXT NOT NULL,
    server     TEXT,
    servers    TEXT NOT NULL DEFAULT '[]',
    flag       INTEGER NOT NULL DEFAULT 0,
    cover      TEXT,
    icon       TEXT,
    banner     TEXT,
    active     INTEGER NOT NULL DEFAULT 1,
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS products (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    game_id    TEXT NOT NULL,
    title      TEXT NOT NULL,
    price      REAL NOT NULL,
    kind       TEXT NOT NULL DEFAULT 'diamond',
    image      TEXT,
    sort_order INTEGER NOT NULL DEFAULT 0,
    active     INTEGER NOT NULL DEFAULT 1
);

CREATE INDEX IF NOT EXISTS products_game ON products (game_id, sort_order);

-- Discount codes. `expires_at` is an ISO date, `max_uses` NULL means unlimited,
-- and `used_count` is only ever incremented.
CREATE TABLE IF NOT EXISTS coupons (
    code       TEXT PRIMARY KEY,
    discount   REAL NOT NULL,
    expires_at TEXT,
    max_uses   INTEGER,
    used_count INTEGER NOT NULL DEFAULT 0,
    active     INTEGER NOT NULL DEFAULT 1
);

-- Staff accounts. `role` is 'operator' or 'administrator'; operators can run
-- orders but not refund, export subscribers or manage accounts.
CREATE TABLE IF NOT EXISTS admin_users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL,
    active        INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT NOT NULL
);
"""


def get_db():
    """The connection for this request, opened on first use."""
    if "db" not in g:
        conn = sqlite3.connect(current_app.config["DATABASE"], timeout=5)
        conn.row_factory = sqlite3.Row
        # WAL lets a reader (admin page) run while a write (new order) commits.
        conn.execute("PRAGMA journal_mode = WAL")
        g.db = conn
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db():
    db = get_db()
    db.executescript(SCHEMA)

    # Databases created before customer accounts exist lack this column; CREATE
    # TABLE IF NOT EXISTS will not add it, so patch it in place.
    columns = {row["name"] for row in db.execute("PRAGMA table_info(orders)")}
    if "customer_id" not in columns:
        db.execute("ALTER TABLE orders ADD COLUMN customer_id INTEGER")
    db.execute("CREATE INDEX IF NOT EXISTS orders_customer ON orders (customer_id)")
    db.commit()


def init_app(app):
    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db()


def now_iso():
    """UTC timestamp, second precision - sorts correctly as a string."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

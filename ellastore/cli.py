"""Flask CLI commands:  flask --app ellastore <command>"""

import os
import random
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import click
from flask import current_app
from werkzeug.security import generate_password_hash

from .catalog import all_games
from .db import get_db
from .services import players
from .services.orders import STATUSES

# Relative order volume per game, and the status mix for demo data.
DEMO_POPULARITY = {"mlbb": 30, "freefire": 20, "pubg": 12, "genshin": 10,
                   "bloodstrike": 8, "hok": 6, "magicchess": 5}
DEMO_STATUS_MIX = {"delivered": 55, "paid": 15, "pending_payment": 18, "cancelled": 8, "refunded": 4}

assert set(DEMO_STATUS_MIX) <= set(STATUSES), "demo status mix drifted from orders.STATUSES"


@click.command("init-admin")
@click.option("--username", default="admin", show_default=True)
@click.password_option()
def init_admin(username, password):
    """Write admin credentials and a SECRET_KEY to instance/config.py."""
    path = os.path.join(current_app.instance_path, "config.py")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("# Local secrets - gitignored, never commit this file\n")
        handle.write(f"SECRET_KEY = {secrets.token_hex(32)!r}\n")
        handle.write(f"ADMIN_USERNAME = {username!r}\n")
        handle.write(f"ADMIN_PASSWORD_HASH = {generate_password_hash(password)!r}\n")
    # Keep the account table in step: the config file is only the bootstrap.
    from .services import admin_users

    admin_users.upsert_administrator(username, password)

    click.echo(f"Admin '{username}' saved to {path} and to the account table.")


@click.command("seed-demo")
@click.option("--count", default=80, show_default=True, help="Number of demo orders.")
@click.option("--days", default=30, show_default=True, help="Spread orders over the last N days.")
def seed_demo(count, days):
    """Insert random demo orders and subscribers (development only)."""
    rng = random.Random()
    games = all_games()
    weights = [DEMO_POPULARITY.get(game.id, 3) for game in games]
    statuses, status_weights = zip(*DEMO_STATUS_MIX.items())
    now = datetime.now(timezone.utc)
    db = get_db()

    for _ in range(count):
        game = rng.choices(games, weights=weights)[0]
        product = rng.choice(game.products)
        uid = str(rng.randint(10_000_000, 999_999_999))
        discount = 0.10 if rng.random() < 0.15 else 0.0
        created = now - timedelta(days=rng.random() * days)

        if game.server == "text":
            server = str(rng.randint(1000, 9999))
        elif game.servers:
            server = rng.choice(game.servers)
        else:
            server = None

        order_id = uuid.uuid4().hex[:12].upper()
        status = rng.choices(statuses, weights=status_weights)[0]
        stamp = created.isoformat(timespec="seconds")

        db.execute(
            """INSERT INTO orders (id, game_id, player_id, server, player_name, item, subtotal,
                                   discount, total, coupon, pay_method, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (order_id, game.id, uid, server, players.lookup_name(uid),
             product.title, product.price, discount, round(product.price * (1 - discount), 2),
             "ELLA10" if discount else None, "khqr", status, stamp),
        )
        db.execute(
            "INSERT INTO order_events (order_id, status, actor, note, created_at) VALUES (?, ?, ?, ?, ?)",
            (order_id, status, "demo", "Seeded demo order", stamp),
        )

    for index in range(12):
        db.execute(
            "INSERT OR IGNORE INTO subscribers (email, created_at) VALUES (?, ?)",
            (f"demo{index + 1}@example.com", (now - timedelta(days=rng.random() * days)).isoformat(timespec="seconds")),
        )

    db.commit()
    click.echo(f"Inserted {count} demo orders and 12 demo subscribers.")


@click.command("expire-orders")
def expire_orders():
    """Close the payment window on pending orders that ran out of time."""
    from .services.orders import expire_stale

    count = expire_stale()
    click.echo(f"Expired {count} order(s).")


def init_app(app):
    app.cli.add_command(init_admin)
    app.cli.add_command(seed_demo)
    app.cli.add_command(expire_orders)

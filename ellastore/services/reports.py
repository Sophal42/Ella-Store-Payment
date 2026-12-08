"""Aggregates behind the admin dashboard.

Money is USD in the same units as `orders.total`. Dates are UTC: `created_at`
is a UTC ISO string, and `substr(..., 1, 10)` is a cheap day bucket that works
because ISO dates sort lexicographically.
"""

from datetime import datetime, timedelta, timezone

from ..catalog import all_games, get_game
from ..db import get_db
from .orders import PAID_STATUSES

_PAID = f"status IN ({', '.join('?' for _ in PAID_STATUSES)})"


def _today():
    return datetime.now(timezone.utc).date()


def summary():
    """Headline numbers for the dashboard tiles."""
    db = get_db()
    row = db.execute(
        f"""SELECT
                COUNT(*)                                                     AS orders,
                COALESCE(SUM(CASE WHEN {_PAID} THEN total END), 0)            AS revenue,
                COALESCE(SUM(CASE WHEN {_PAID} THEN 1 END), 0)                AS paid_orders,
                COALESCE(SUM(CASE WHEN status = 'pending_payment' THEN 1 END), 0)     AS pending,
                COALESCE(SUM(CASE WHEN status = 'pending_payment' THEN total END), 0) AS pending_value,
                COALESCE(SUM(CASE WHEN status = 'paid' THEN 1 END), 0)                AS awaiting_acceptance,
                COALESCE(SUM(CASE WHEN status = 'paid' THEN total END), 0)            AS awaiting_value,
                COALESCE(SUM(CASE WHEN status = 'delivery_failed' THEN 1 END), 0)     AS failed_deliveries,
                COALESCE(SUM(CASE WHEN substr(created_at, 1, 10) = ? THEN 1 END), 0)  AS today
            FROM orders""",
        (*PAID_STATUSES, *PAID_STATUSES, _today().isoformat()),
    ).fetchone()

    stats = dict(row)
    stats["avg_order"] = (
        round(stats["revenue"] / stats["paid_orders"], 2) if stats["paid_orders"] else 0.0
    )
    stats["subscribers"] = db.execute("SELECT COUNT(*) FROM subscribers").fetchone()[0]
    return stats


def daily_revenue(days=14):
    """Paid revenue per UTC day, oldest first.

    The chart draws one bar per day, so days without orders come back as zeros
    rather than missing from the list.
    """
    end = _today()
    start = end - timedelta(days=days - 1)

    rows = get_db().execute(
        f"""SELECT substr(created_at, 1, 10) AS day, SUM(total) AS revenue, COUNT(*) AS orders
            FROM orders
            WHERE {_PAID} AND substr(created_at, 1, 10) >= ?
            GROUP BY day""",
        (*PAID_STATUSES, start.isoformat()),
    ).fetchall()
    by_day = {row["day"]: row for row in rows}

    out = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        row = by_day.get(day.isoformat())
        out.append({
            "date": day,
            "revenue": round(row["revenue"], 2) if row else 0.0,
            "orders": row["orders"] if row else 0,
        })
    return out


def by_game():
    """Orders and revenue per catalog game, highest revenue first.

    Games with no orders still appear (as zeros) so the table matches the
    catalog the customer sees.
    """
    rows = get_db().execute(
        f"""SELECT game_id, COUNT(*) AS orders,
                   COALESCE(SUM(CASE WHEN {_PAID} THEN total END), 0) AS revenue
            FROM orders
            GROUP BY game_id""",
        PAID_STATUSES,
    ).fetchall()
    stats = {row["game_id"]: row for row in rows}

    out = [
        {
            "game": game,
            "orders": stats[game.id]["orders"] if game.id in stats else 0,
            "revenue": round(stats[game.id]["revenue"], 2) if game.id in stats else 0.0,
        }
        for game in all_games()
    ]
    return sorted(out, key=lambda row: row["revenue"], reverse=True)


def status_counts():
    """{status: count} for the tabs and the sidebar badge."""
    rows = get_db().execute(
        "SELECT status, COUNT(*) AS n FROM orders GROUP BY status"
    ).fetchall()
    return {row["status"]: row["n"] for row in rows}


def game_name(game_id):
    """Display name for a game id; falls back to the id for retired games."""
    game = get_game(game_id)
    return game.name if game else game_id

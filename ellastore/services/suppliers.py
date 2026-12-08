"""Supplier delivery.

No real supplier API is connected, so `send()` is a sandbox that follows the
same contract a real one would: give it an order and it answers success or
failure, and the caller retries up to `MAX_ATTEMPTS` times.

The sandbox fails for player IDs ending in "0". That is arbitrary but
deliberate: it makes the failure path demonstrable during a presentation
without a random number generator making tests flaky.
"""

import secrets

from ..db import get_db, now_iso
from . import orders

MAX_ATTEMPTS = 3
FAILING_SUFFIX = "0"


def _sandbox_send(order):
    """Stand-in for the supplier call. Returns (ok, reference, message)."""
    reference = "SUP-" + secrets.token_hex(4).upper()

    if str(order["player_id"]).endswith(FAILING_SUFFIX):
        return False, reference, "Supplier rejected the player ID (sandbox rule)"

    return True, reference, "Top-up accepted by supplier"


def attempts(order_id):
    rows = get_db().execute(
        "SELECT * FROM supplier_requests WHERE order_id = ? ORDER BY id",
        (str(order_id).upper(),),
    ).fetchall()
    return [dict(row) for row in rows]


def _record(order_id, attempt, ok, reference, message):
    db = get_db()
    db.execute(
        """INSERT INTO supplier_requests (order_id, attempt, result, supplier_ref, message, created_at)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (order_id, attempt, "success" if ok else "failed", reference, message, now_iso()),
    )
    db.commit()


def deliver(order_id):
    """Try to fill an order, up to MAX_ATTEMPTS, and move its status.

    Returns the final status: `delivered` or `delivery_failed`. Refuses to run
    on an order that is not in `processing`, so a double click cannot deliver
    the same top-up twice.
    """
    order = orders.get(order_id)
    if order is None or order["status"] != "processing":
        return order["status"] if order else None

    for attempt in range(1, MAX_ATTEMPTS + 1):
        ok, reference, message = _sandbox_send(order)
        _record(order["id"], attempt, ok, reference, message)

        if ok:
            orders.update_status(order["id"], "delivered", actor="supplier",
                                 note=f"Delivered on attempt {attempt} ({reference})")
            return "delivered"

    orders.update_status(order["id"], "delivery_failed", actor="supplier",
                         note=f"Gave up after {MAX_ATTEMPTS} attempts")
    return "delivery_failed"

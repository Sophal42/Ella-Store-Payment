"""Order lifecycle: create, fetch, filter for the admin table, change status."""

import secrets
from datetime import datetime, timedelta, timezone

from ..db import get_db, now_iso
from . import ValidationError, coupons, players

PAY_METHODS = ("khqr",)

# Retired methods keep their own message: a cached page or an older client can
# still send one, and "Choose a payment method" would just confuse them. There
# is no wallet balance table to debit, so it is not offered anywhere.
RETIRED_PAY_METHODS = {
    "wallet": "Wallet payments are not available yet. Please pay with KHQR.",
}

# Every status an order can be moved to from the admin panel.
STATUSES = ("pending_payment", "paid", "processing", "delivered", "delivery_failed",
            "expired", "cancelled", "refunded")
# Revenue in the reports counts only these.
PAID_STATUSES = ("paid", "processing", "delivered")

# How long a customer has to pay once the QR is on screen.
EXPIRY_MINUTES = 10

# Legal moves in the admin panel. cancelled and refunded are terminal: letting
# one of them become "delivered" again would put the order back into revenue.
# A pending order may jump straight to delivered, because shops do get paid
# offline and mark it by hand.
#
# paid -> processing is the shop accepting the order after checking it has the
# tokens to fill it. A paid order that cannot be filled becomes "refunded", not
# "cancelled", because the customer's money has already been taken.
TRANSITIONS = {
    "pending_payment": {"paid", "delivered", "cancelled", "expired"},
    "paid": {"processing", "delivered", "refunded"},
    "processing": {"delivered", "delivery_failed", "refunded"},
    # A failed delivery can be retried by an operator, settled by hand after
    # checking with the supplier, or refunded.
    "delivery_failed": {"processing", "delivered", "refunded"},
    "delivered": {"refunded"},
    "expired": set(),
    "cancelled": set(),
    "refunded": set(),
}


def expire_stale(now=None):
    """Close the payment window on orders that ran out of time.

    The clock starts when the QR was handed out, not when the order was
    created: a customer who opens the receipt five minutes later still gets a
    full ten minutes. Returns the number of orders expired.
    """
    moment = now or datetime.now(timezone.utc)
    cutoff = (moment - timedelta(minutes=EXPIRY_MINUTES)).isoformat(timespec="seconds")

    db = get_db()
    rows = db.execute(
        """SELECT o.id
             FROM orders o
             LEFT JOIN (
                   SELECT order_id, MAX(created_at) AS issued_at
                     FROM payments WHERE status = 'pending'
                    GROUP BY order_id
             ) p ON p.order_id = o.id
            WHERE o.status = 'pending_payment'
              AND COALESCE(p.issued_at, o.created_at) < ?""",
        (cutoff,),
    ).fetchall()

    for row in rows:
        db.execute("UPDATE orders SET status = 'expired' WHERE id = ?", (row["id"],))
        record_event(row["id"], "expired", actor="system", note="Payment window closed")

    db.commit()
    return len(rows)


def create(game, uid, server, product_index, pay, coupon=None, customer_id=None):
    """Price an order server-side, store it as pending, and return it."""
    uid, server = players.validate(game, uid, server)

    product = game.product(product_index)
    if product is None:
        raise ValidationError("Please choose a product")
    # `pay` arrives as JSON. A list is unhashable and would raise out of the
    # lookup below, so reject anything that is not a string first.
    if not isinstance(pay, str):
        raise ValidationError("Choose a payment method")
    if pay in RETIRED_PAY_METHODS:
        raise ValidationError(RETIRED_PAY_METHODS[pay])
    if pay not in PAY_METHODS:
        raise ValidationError("Choose a payment method")

    code, discount = coupons.redeem(coupon) if coupons.normalise(coupon) else (None, 0.0)

    # The catalog is the only source of price. A `total` in the request body is
    # ignored on purpose.
    total = round(product.price * (1 - discount), 2)

    order = {
        # 64 bits of entropy. The ID is the only key to GET /api/orders/<id>,
        # which has no login, so it has to be unguessable.
        "id": secrets.token_hex(8).upper(),
        "game_id": game.id,
        "player_id": uid,
        "server": server,
        "player_name": players.lookup_name(uid),
        "item": product.title,
        "subtotal": product.price,
        "discount": discount,
        "total": total,
        "coupon": code,
        "pay_method": pay,
        "status": "pending_payment",
        "created_at": now_iso(),
        # NULL for a guest checkout; set once the customer signs in.
        "customer_id": customer_id,
    }

    db = get_db()
    columns = ", ".join(order)
    placeholders = ", ".join("?" for _ in order)
    db.execute(f"INSERT INTO orders ({columns}) VALUES ({placeholders})", tuple(order.values()))
    # The use counter moves in the same transaction as the order.
    coupons.consume(code)
    db.commit()
    record_event(order["id"], order["status"], actor="customer", note="Order created")
    return order


def get(order_id):
    """One order by ID, or None. IDs are stored upper-case."""
    row = get_db().execute(
        "SELECT * FROM orders WHERE id = ?", (str(order_id).upper(),)
    ).fetchone()
    return dict(row) if row else None


def _where(status=None, game_id=None, q=None, date_from=None, date_to=None):
    """Build the WHERE clause shared by the admin table and its CSV export.

    One place, so the export can never drift from what the table shows.
    """
    where, args = [], []

    if status:
        where.append("status = ?")
        args.append(status)
    if game_id:
        where.append("game_id = ?")
        args.append(game_id)
    if q:
        needle = q.strip()
        where.append("(id LIKE ? OR player_id LIKE ? OR player_name LIKE ?)")
        # Order IDs are upper-case, but a customer will type anything.
        args += [f"%{needle.upper()}%", f"%{needle}%", f"%{needle}%"]
    # created_at is an ISO string, so the first 10 characters are the UTC date.
    if date_from:
        where.append("substr(created_at, 1, 10) >= ?")
        args.append(date_from)
    if date_to:
        where.append("substr(created_at, 1, 10) <= ?")
        args.append(date_to)

    return (f"WHERE {' AND '.join(where)}" if where else ""), args


def search(status=None, game_id=None, q=None, page=1, per_page=20,
           date_from=None, date_to=None):
    """Newest-first page of orders matching the filters.

    Returns (rows, total) - the total is what the pager needs, the rows are
    what the table shows.
    """
    clause, args = _where(status, game_id, q, date_from, date_to)

    db = get_db()
    total = db.execute(f"SELECT COUNT(*) FROM orders {clause}", args).fetchone()[0]
    rows = db.execute(
        f"SELECT * FROM orders {clause} ORDER BY created_at DESC, id LIMIT ? OFFSET ?",
        (*args, per_page, (max(page, 1) - 1) * per_page),
    ).fetchall()
    return [dict(row) for row in rows], total


def export(status=None, game_id=None, q=None, date_from=None, date_to=None):
    """Every order matching the filters, unpaged, for the CSV download."""
    clause, args = _where(status, game_id, q, date_from, date_to)
    rows = get_db().execute(
        f"SELECT * FROM orders {clause} ORDER BY created_at DESC, id", args
    ).fetchall()
    return [dict(row) for row in rows]


def record_event(order_id, status, actor=None, note=None):
    """Append to an order's history.

    Tiny rows, but the only way to answer "when did this change and who did
    it" once a customer disputes a cancellation.
    """
    db = get_db()
    db.execute(
        "INSERT INTO order_events (order_id, status, actor, note, created_at) VALUES (?, ?, ?, ?, ?)",
        (str(order_id).upper(), status, actor, note, now_iso()),
    )
    db.commit()


def events(order_id):
    """An order's history, oldest first."""
    rows = get_db().execute(
        "SELECT * FROM order_events WHERE order_id = ? ORDER BY id",
        (str(order_id).upper(),),
    ).fetchall()
    return [dict(row) for row in rows]


def for_customer(customer_id):
    """Orders placed while signed in as this customer, newest first."""
    rows = get_db().execute(
        "SELECT * FROM orders WHERE customer_id = ? ORDER BY created_at DESC, id",
        (customer_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def update_status(order_id, status, actor=None, note=None):
    """Move an order to a new status. Raises ValidationError if it cannot."""
    if status not in STATUSES:
        raise ValidationError("Unknown status")

    order = get(order_id)
    if order is None:
        raise ValidationError("Order not found")

    current = order["status"]
    allowed = TRANSITIONS.get(current, set())
    if status != current and status not in allowed:
        raise ValidationError(
            f"An order that is {current.replace('_', ' ')} "
            f"cannot be marked as {status.replace('_', ' ')}"
        )

    if status == current:
        # Re-saving the same status is a no-op, not a history entry.
        return

    db = get_db()
    db.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order["id"]))
    db.commit()
    record_event(order["id"], status, actor=actor, note=note)

"""KHQR-style payment intents and the gateway callback.

There is no real provider connected, but the module already has the shape one
needs: the store asks for a payment intent and shows the customer a QR, and the
provider later calls back with a signed event saying the money arrived.

Swapping in ABA PayWay or Bakong means replacing the payload built in `start()`
and pointing the provider at `/api/payments/webhook`. Nothing else in the app
has to change.
"""

import hashlib
import hmac
import json
import secrets

import segno

from ..db import get_db, now_iso
from . import ValidationError
from .orders import PAID_STATUSES, get as get_order, record_event

PAYMENT_STATUSES = ("pending", "paid", "failed")


def qr_data_uri(payload):
    """A scannable QR for the payload, as an inline image the browser can show."""
    return segno.make(payload, error="m").svg_data_uri()


def _cents(amount):
    """Compare money as integers; 13.49 is not exactly representable as a float."""
    return int(round(float(amount) * 100))


def sign(body, secret):
    """Hex HMAC-SHA256 of the exact bytes the provider signs."""
    return hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def verify(body, signature, secret):
    if not signature:
        return False
    # compare_digest refuses str with non-ASCII characters, and the header is
    # whatever the caller sent, so compare the encoded bytes instead.
    sent = str(signature).strip().lower().encode("utf-8")
    return hmac.compare_digest(sign(body, secret).encode("utf-8"), sent)


def get(payment_id):
    row = get_db().execute(
        "SELECT * FROM payments WHERE id = ?", (str(payment_id).upper(),)
    ).fetchone()
    return dict(row) if row else None


def latest_for_order(order_id):
    """The most recent intent for an order, for the customer's receipt page."""
    row = get_db().execute(
        "SELECT * FROM payments WHERE order_id = ? ORDER BY created_at DESC, id LIMIT 1",
        (str(order_id).upper(),),
    ).fetchone()
    return dict(row) if row else None


def start(order_id):
    """Create a pending intent for an order, or hand back the existing one.

    Opening the receipt twice must not create a second charge, so a pending
    intent is reused until the provider settles or fails it.
    """
    order = get_order(order_id)
    if order is None:
        raise ValidationError("Order not found")
    if order["status"] in PAID_STATUSES:
        raise ValidationError("This order is already paid")
    if order["status"] != "pending_payment":
        raise ValidationError("This order is no longer payable")

    db = get_db()
    existing = db.execute(
        "SELECT * FROM payments WHERE order_id = ? AND status = 'pending' "
        "ORDER BY created_at DESC LIMIT 1",
        (order["id"],),
    ).fetchone()
    if existing:
        found = dict(existing)
        found["qr_svg"] = qr_data_uri(found["qr"])
        return found

    payment = {
        "id": secrets.token_hex(8).upper(),
        "order_id": order["id"],
        "amount": order["total"],
        "status": "pending",
        # Stand-in for a real KHQR string: order, amount and a reference.
        "qr": f"KHQR|{order['id']}|{order['total']:.2f}|{secrets.token_hex(4).upper()}",
        "created_at": now_iso(),
        "paid_at": None,
    }
    db.execute(
        f"INSERT INTO payments ({', '.join(payment)}) VALUES ({', '.join('?' for _ in payment)})",
        tuple(payment.values()),
    )
    db.commit()
    return {**payment, "qr_svg": qr_data_uri(payment["qr"])}


def handle(body, signature, secret):
    """Process a provider callback. `body` is the exact signed byte string.

    Returns the order that was settled. Raises ValidationError for anything the
    provider should retry or that does not add up.
    """
    if not verify(body, signature, secret):
        raise ValidationError("Invalid signature")

    try:
        event = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise ValidationError("Malformed event")
    if not isinstance(event, dict):
        raise ValidationError("Malformed event")

    status = event.get("status")
    if status not in PAYMENT_STATUSES:
        raise ValidationError("Unknown payment status")

    payment = get(event.get("payment_id"))
    if payment is None:
        raise ValidationError("Unknown payment")

    # Providers retry callbacks. A repeat for a settled payment is a no-op,
    # whichever status it carries: a late "failed" must not undo money we have
    # already taken.
    if payment["status"] == "paid":
        return get_order(payment["order_id"])

    if status != "paid":
        db = get_db()
        db.execute("UPDATE payments SET status = ? WHERE id = ?", (status, payment["id"]))
        db.commit()
        return get_order(payment["order_id"])

    if "amount" not in event:
        raise ValidationError("Event is missing the amount")
    if _cents(event["amount"]) != _cents(payment["amount"]):
        raise ValidationError("Amount does not match the order")

    order = get_order(payment["order_id"])
    if order is None:
        raise ValidationError("Order not found")
    if order["status"] not in PAID_STATUSES and order["status"] != "pending_payment":
        # Cancelled or refunded while the customer was paying.
        raise ValidationError("Order is no longer payable")

    db = get_db()
    db.execute(
        "UPDATE payments SET status = 'paid', paid_at = ? WHERE id = ?",
        (now_iso(), payment["id"]),
    )
    # The shop may have marked the order delivered by hand while the intent was
    # still pending; the callback is late good news, not a reason to move it
    # back to paid (which the admin panel itself refuses to do).
    if order["status"] != "pending_payment":
        db.commit()
        return get_order(order["id"])

    db.execute("UPDATE orders SET status = 'paid' WHERE id = ?", (order["id"],))
    db.commit()
    record_event(order["id"], "paid", actor="payment", note=f"Payment {payment['id']} confirmed")
    return get_order(order["id"])

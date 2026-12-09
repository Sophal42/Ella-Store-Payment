"""Admin pages: dashboard, orders, subscribers, catalog."""

import csv
import io
import math
from datetime import datetime

from flask import Response, abort, flash, redirect, render_template, request, session, url_for

from ..catalog import admin_game, admin_games, admin_products, all_games, get_game
from ..catalog import load_from_db as reload_catalog
from ..services import (ValidationError, admin_users, coupons, orders, reports,
                        subscribers, suppliers)
from . import bp
from .auth import login_required, role_required

PER_PAGE = 20

# Windows the revenue chart offers.
DASHBOARD_RANGES = (7, 14, 30, 90)


@bp.app_template_filter("game_name")
def game_name_filter(game_id):
    return reports.game_name(game_id)


@bp.app_template_filter("nice_ceil")
def nice_ceil(value):
    """Round a chart maximum up to 1, 2, 2.5 or 5 x 10^n for the axis."""
    if not value or value <= 0:
        return 10
    magnitude = 10 ** math.floor(math.log10(value))
    for step in (1, 2, 2.5, 5, 10):
        if value <= step * magnitude:
            return step * magnitude
    return 10 * magnitude


@bp.context_processor
def inject_pending_badge():
    """The "Orders" sidebar link shows how many orders await payment."""
    return {"pending_count": reports.status_counts().get("pending_payment", 0)}


@bp.route("/")
@login_required
def dashboard():
    # The chart answers "how did the last month go", so a small set of windows
    # is enough; anything else falls back to the default.
    days = request.args.get("days", 14, type=int)
    if days not in DASHBOARD_RANGES:
        days = 14

    daily = reports.daily_revenue(days)
    return render_template(
        "admin/dashboard.html",
        stats=reports.summary(),
        daily=daily,
        days=days,
        ranges=DASHBOARD_RANGES,
        daily_total=sum(day["revenue"] for day in daily),
        games=reports.by_game(),
        recent=orders.search(per_page=8)[0],
    )


def _iso_date(value):
    """Accept ?date_from=2026-12-01 and drop anything that does not parse."""
    try:
        return datetime.strptime(value or "", "%Y-%m-%d").date().isoformat()
    except ValueError:
        return None


def _order_query():
    """Read the order filters once, for both the table and the CSV export."""
    status = request.args.get("status") or None
    game_id = request.args.get("game") or None
    q = request.args.get("q", "").strip() or None
    date_from = _iso_date(request.args.get("date_from"))
    date_to = _iso_date(request.args.get("date_to"))

    filters = {
        "status": status or "",
        "game": game_id or "",
        "q": q or "",
        "date_from": date_from or "",
        "date_to": date_to or "",
    }
    return status, game_id, q, date_from, date_to, filters


@bp.route("/orders")
@login_required
def order_list():
    status, game_id, q, date_from, date_to, filters = _order_query()
    page = max(request.args.get("page", 1, type=int), 1)

    rows, total = orders.search(status, game_id, q, page, PER_PAGE,
                                date_from=date_from, date_to=date_to)

    return render_template(
        "admin/orders.html",
        orders=rows,
        total=total,
        page=page,
        pages=max(math.ceil(total / PER_PAGE), 1),
        filters=filters,
        # Filters that are actually set; the pager and the export reuse them.
        query_args={key: value for key, value in filters.items() if value},
        # The status tabs keep everything except the status itself.
        tab_args={key: value for key, value in filters.items() if value and key != "status"},
        status_counts=reports.status_counts(),
        statuses=orders.STATUSES,
        games=all_games(),
    )


ORDER_COLUMNS = ("id", "created_at", "status", "game_id", "item", "player_id",
                 "server", "player_name", "subtotal", "discount", "total",
                 "coupon", "pay_method")


def _csv_cell(value):
    """Stop a spreadsheet from evaluating a cell as a formula.

    Excel and Sheets treat a leading =, +, - or @ as the start of a formula, so
    a subscriber address such as =1+1@example.com would run when the export is
    opened. Prefixing an apostrophe keeps the text as text.
    """
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@")) else text


@bp.route("/orders.csv")
@login_required
def order_csv():
    """The same rows the table is showing, as a spreadsheet."""
    status, game_id, q, date_from, date_to, _filters = _order_query()
    rows = orders.export(status, game_id, q, date_from=date_from, date_to=date_to)

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(ORDER_COLUMNS)
    for row in rows:
        writer.writerow([_csv_cell(row[column]) for column in ORDER_COLUMNS])

    return Response(
        buffer.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=orders.csv"},
    )


@bp.route("/orders/<order_id>")
@login_required
def order_detail(order_id):
    order = orders.get(order_id)
    if order is None:
        abort(404)
    return render_template(
        "admin/order_detail.html",
        order=order,
        game=get_game(order["game_id"]),
        statuses=orders.STATUSES,
        events=orders.events(order["id"]),
    )


@bp.post("/orders/<order_id>/status")
@login_required
def order_status(order_id):
    status = request.form.get("status")
    note = (request.form.get("note") or "").strip() or None

    # Operators run the queue; only an administrator can move money back.
    if status == "refunded" and session.get("admin_role") != "administrator":
        abort(403)

    try:
        orders.update_status(order_id, status, actor=session.get("admin"), note=note)

        # Accepting an order (or retrying a failed one) hands it to the supplier.
        if status == "processing":
            result = suppliers.deliver(order_id)
            if result == "delivered":
                flash(f"Order {order_id} delivered by the supplier.", "success")
            else:
                flash(f"Supplier could not fill order {order_id} after "
                      f"{suppliers.MAX_ATTEMPTS} attempts.", "error")
            return redirect(url_for("admin.order_detail", order_id=order_id))

        flash(f"Order {order_id} marked as {status.replace('_', ' ')}", "success")
    except ValidationError as err:
        flash(str(err), "error")
    return redirect(url_for("admin.order_detail", order_id=order_id))


@bp.route("/subscribers")
@role_required("administrator")
def subscriber_list():
    return render_template("admin/subscribers.html", subscribers=subscribers.all_subscribers())


@bp.route("/subscribers.csv")
@role_required("administrator")
def subscriber_csv():
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["email", "subscribed_at"])
    for subscriber in subscribers.all_subscribers():
        writer.writerow([_csv_cell(subscriber["email"]), _csv_cell(subscriber["created_at"])])

    return Response(
        buffer.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=subscribers.csv"},
    )


@bp.route("/games")
@login_required
def game_list():
    """Every game with its revenue; the Manage link is administrator-only."""
    revenue = {row["game"].id: row for row in reports.by_game()}
    return render_template("admin/games.html", games=admin_games(), revenue=revenue)


@bp.route("/games/<game_id>")
@role_required("administrator")
def game_products(game_id):
    game = admin_game(game_id)
    if game is None:
        abort(404)
    return render_template("admin/game_products.html", game=game,
                           products=admin_products(game_id))


@bp.post("/games/<game_id>/active")
@role_required("administrator")
def game_active(game_id):
    set_active = request.form.get("active") == "1"
    from ..catalog import set_game_active

    set_game_active(game_id, set_active)
    reload_catalog()
    flash("Game enabled." if set_active else "Game disabled.", "success")
    return redirect(url_for("admin.game_list"))


@bp.post("/games/<game_id>/products/<int:product_id>")
@role_required("administrator")
def product_update(game_id, product_id):
    from ..catalog import update_product

    try:
        price = float(request.form.get("price", ""))
        if price <= 0:
            raise ValueError
    except (TypeError, ValueError):
        flash("Enter a price above zero.", "error")
        return redirect(url_for("admin.game_products", game_id=game_id))

    update_product(product_id, round(price, 2), request.form.get("active") == "1")
    reload_catalog()
    flash("Product updated.", "success")
    return redirect(url_for("admin.game_products", game_id=game_id))


# ------------------------------------------------------------------ staff
@bp.route("/staff")
@role_required("administrator")
def staff_list():
    return render_template("admin/staff.html", users=admin_users.all_users(),
                           roles=admin_users.ROLES)


@bp.post("/staff")
@role_required("administrator")
def staff_create():
    try:
        admin_users.create(
            request.form.get("username"),
            request.form.get("password"),
            request.form.get("role", "operator"),
        )
        flash("Account created.", "success")
    except ValidationError as err:
        flash(str(err), "error")
    return redirect(url_for("admin.staff_list"))


@bp.post("/staff/<int:user_id>/active")
@role_required("administrator")
def staff_active(user_id):
    active = request.form.get("active") == "1"
    try:
        admin_users.set_active(user_id, active)
        flash("Account enabled." if active else "Account disabled.", "success")
    except ValidationError as err:
        flash(str(err), "error")
    return redirect(url_for("admin.staff_list"))


@bp.post("/staff/<int:user_id>/password")
@role_required("administrator")
def staff_password(user_id):
    try:
        admin_users.set_password(user_id, request.form.get("password"))
        flash("Password updated.", "success")
    except ValidationError as err:
        flash(str(err), "error")
    return redirect(url_for("admin.staff_list"))

# ------------------------------------------------------------------ coupons
@bp.route("/coupons")
@role_required("administrator")
def coupon_list():
    return render_template("admin/coupons.html", coupons=coupons.all_coupons())


@bp.post("/coupons")
@role_required("administrator")
def coupon_create():
    try:
        coupons.create(
            request.form.get("code"),
            request.form.get("discount"),
            request.form.get("expires_at"),
            request.form.get("max_uses"),
        )
        flash("Coupon created.", "success")
    except ValidationError as err:
        flash(str(err), "error")
    return redirect(url_for("admin.coupon_list"))


@bp.post("/coupons/<code>/active")
@role_required("administrator")
def coupon_active(code):
    try:
        coupons.set_active(code, request.form.get("active") == "1")
        flash("Coupon updated.", "success")
    except ValidationError as err:
        flash(str(err), "error")
    return redirect(url_for("admin.coupon_list"))

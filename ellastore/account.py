"""Customer account pages: sign up, sign in, order history.

Customers stay optional - the store is guest-first. Signing in only attaches
new orders to an account so they can be listed again later.
"""

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from . import csrf
from .services import ValidationError, customers, orders

bp = Blueprint("account", __name__)
bp.before_request(csrf.check_csrf)


def current_customer():
    """The signed-in customer, or None."""
    return customers.get(session.get("customer_id"))


def current_customer_id():
    return session.get("customer_id")


def _safe_next(target):
    """Only redirect inside this site."""
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return url_for("account.orders_page")


def _sign_in(customer):
    session["customer_id"] = customer["id"]
    session.permanent = True
    csrf.rotate()


@bp.get("/login")
def login_form():
    if current_customer():
        return redirect(url_for("account.orders_page"))
    return render_template("account/login.html")


@bp.post("/login")
def login():
    email = request.form.get("email", "")
    password = request.form.get("password", "")

    customer = customers.authenticate(email, password)
    if customer is None:
        flash("Email or password is incorrect.", "error")
        return render_template("account/login.html", email=email), 400

    _sign_in(customer)
    return redirect(_safe_next(request.args.get("next")))


@bp.get("/register")
def register_form():
    if current_customer():
        return redirect(url_for("account.orders_page"))
    return render_template("account/register.html")


@bp.post("/register")
def register():
    try:
        customer = customers.register(
            request.form.get("email"),
            request.form.get("password"),
            request.form.get("name"),
        )
    except ValidationError as err:
        flash(str(err), "error")
        return render_template(
            "account/register.html",
            email=request.form.get("email", ""),
            name=request.form.get("name", ""),
        ), 400

    _sign_in(customer)
    flash("Welcome. Your orders will show up here.", "success")
    return redirect(url_for("account.orders_page"))


@bp.post("/logout")
def logout():
    session.pop("customer_id", None)
    csrf.rotate()
    return redirect(url_for("pages.home"))


@bp.get("/account")
def orders_page():
    customer = current_customer()
    if customer is None:
        return redirect(url_for("account.login_form", next=request.path))

    return render_template(
        "account/orders.html",
        customer=customer,
        history=orders.for_customer(customer["id"]),
    )


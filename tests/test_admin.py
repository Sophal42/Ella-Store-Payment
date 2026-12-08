import pytest
from datetime import datetime, timedelta, timezone

from werkzeug.security import generate_password_hash

from ellastore import create_app
from ellastore.services import orders, reports

PASSWORD = "test-pass-123"


@pytest.fixture
def app(tmp_path):
    return create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "test.db"),
        "SECRET_KEY": "test",
        "ADMIN_USERNAME": "admin",
        "ADMIN_PASSWORD_HASH": generate_password_hash(PASSWORD),
    })


def csrf(client):
    """Render a page that embeds a CSRF token and return it."""
    client.get("/admin/", follow_redirects=True)
    with client.session_transaction() as s:
        return s["csrf"]


def login(client, password=PASSWORD):
    return client.post("/admin/login", data={"username": "admin", "password": password, "csrf_token": csrf(client)})


def place_order(client, **kw):
    body = {"game_id": "pubg", "uid": "888888", "item": 1, "pay": "khqr", **kw}
    return client.post("/api/orders", json=body).get_json()["order"]


def test_admin_requires_login(client):
    for path in ("/admin/", "/admin/orders", "/admin/games", "/admin/subscribers", "/admin/subscribers.csv"):
        r = client.get(path)
        assert r.status_code == 302 and "/admin/login" in r.headers["Location"]


def test_login_rejects_bad_password_and_missing_csrf(client):
    assert b"Invalid username or password" in login(client, "wrong").data
    r = client.post("/admin/login", data={"username": "admin", "password": PASSWORD})
    assert r.status_code == 400


def test_login_redirect_stays_inside_admin(client):
    token = csrf(client)
    r = client.post("/admin/login?next=https://evil.example/", data={"username": "admin", "password": PASSWORD, "csrf_token": token})
    assert r.headers["Location"] == "/admin/"


def test_dashboard_reports_paid_revenue(client, app):
    order = place_order(client)                 # $4.99, pending
    login(client)
    client.post(f"/admin/orders/{order['id']}/status", data={"status": "paid", "csrf_token": csrf(client)})
    place_order(client)                         # second one stays pending

    assert client.get("/admin/").status_code == 200
    with app.app_context():
        stats = reports.summary()
    assert stats["revenue"] == 4.99
    assert stats["paid_orders"] == 1
    assert stats["pending"] == 1


def test_order_filters_and_detail(client, app):
    a = place_order(client)
    b = place_order(client, game_id="genshin", server="Asia", item=0)
    login(client)

    with app.app_context():
        rows, total = orders.search(game_id="genshin")
        assert [r["id"] for r in rows] == [b["id"]] and total == 1
        assert [r["id"] for r in orders.search(q=a["id"][:6])[0]] == [a["id"]]
        assert orders.get(a["id"])["id"] == a["id"]
        assert orders.get("NOPE") is None

    assert client.get(f"/admin/orders/{a['id']}").status_code == 200
    assert client.get("/admin/orders/NOPE").status_code == 404


def test_status_update_validates(client, app):
    order = place_order(client)
    login(client)
    token = csrf(client)

    r = client.post(f"/admin/orders/{order['id']}/status", data={"status": "bogus", "csrf_token": token}, follow_redirects=True)
    assert r.status_code == 200
    with app.app_context():
        assert orders.get(order["id"])["status"] == "pending_payment"

    r = client.post(f"/admin/orders/{order['id']}/status", data={"status": "delivered"})  # no CSRF token
    assert r.status_code == 400


def test_subscribers_csv(client):
    client.post("/api/subscribe", json={"email": "fan@example.com"})
    login(client)
    r = client.get("/admin/subscribers.csv")
    assert r.mimetype == "text/csv" and b"fan@example.com" in r.data


def test_default_admin_login(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "x.db")})
    client = app.test_client()
    client.get("/admin/login")
    with client.session_transaction() as s:
        token = s["csrf"]
    r = client.post("/admin/login", data={"username": "admin", "password": "admin123", "csrf_token": token})
    assert r.status_code == 302 and client.get("/admin/").status_code == 200


def test_logout(client):
    login(client)
    client.post("/admin/logout", data={"csrf_token": csrf(client)})
    assert client.get("/admin/").status_code == 302


def test_cancelled_order_cannot_be_resurrected(client, app):
    """A cancelled order must not come back as delivered - that would put its
    total back into the revenue the dashboard reports."""
    order = place_order(client)
    login(client)
    token = csrf(client)

    client.post(f"/admin/orders/{order['id']}/status", data={"status": "cancelled", "csrf_token": token})
    client.post(f"/admin/orders/{order['id']}/status", data={"status": "delivered", "csrf_token": token})

    with app.app_context():
        assert orders.get(order["id"])["status"] == "cancelled"
        assert reports.summary()["revenue"] == 0


def test_pending_order_can_still_be_marked_delivered(client, app):
    """Offline payment: the shop gets paid and marks the order by hand."""
    order = place_order(client)
    login(client)

    client.post(f"/admin/orders/{order['id']}/status",
                data={"status": "delivered", "csrf_token": csrf(client)})

    with app.app_context():
        assert orders.get(order["id"])["status"] == "delivered"
        assert reports.summary()["revenue"] == 4.99


def test_delivered_order_can_be_refunded_but_not_unpaid(client, app):
    order = place_order(client)
    login(client)
    token = csrf(client)

    client.post(f"/admin/orders/{order['id']}/status", data={"status": "delivered", "csrf_token": token})
    client.post(f"/admin/orders/{order['id']}/status", data={"status": "pending_payment", "csrf_token": token})
    with app.app_context():
        assert orders.get(order["id"])["status"] == "delivered"

    client.post(f"/admin/orders/{order['id']}/status", data={"status": "refunded", "csrf_token": token})
    with app.app_context():
        assert orders.get(order["id"])["status"] == "refunded"


def test_history_records_creation_and_each_change(client, app):
    order = place_order(client)
    login(client)
    token = csrf(client)

    client.post(f"/admin/orders/{order['id']}/status",
                data={"status": "paid", "note": "bank ref 8821", "csrf_token": token})

    with app.app_context():
        history = orders.events(order["id"])

    assert [event["status"] for event in history] == ["pending_payment", "paid"]
    assert history[0]["actor"] == "customer"
    assert history[1]["actor"] == "admin"
    assert history[1]["note"] == "bank ref 8821"


def test_saving_the_same_status_adds_nothing_to_the_history(client, app):
    order = place_order(client)
    login(client)
    token = csrf(client)

    client.post(f"/admin/orders/{order['id']}/status",
                data={"status": "pending_payment", "csrf_token": token})

    with app.app_context():
        assert len(orders.events(order["id"])) == 1


def test_order_detail_renders_the_history(client):
    order = place_order(client)
    login(client)

    html = client.get(f"/admin/orders/{order['id']}").get_data(as_text=True)
    assert "History" in html
    assert "customer" in html


def test_date_range_filters_orders(client, app):
    place_order(client)
    today = datetime.now(timezone.utc).date()

    with app.app_context():
        assert orders.search(date_from=today.isoformat())[1] == 1
        assert orders.search(date_to=(today - timedelta(days=1)).isoformat())[1] == 0
        assert orders.search(date_from=(today + timedelta(days=1)).isoformat())[1] == 0


def test_order_list_accepts_a_date_range(client):
    place_order(client)
    login(client)
    today = datetime.now(timezone.utc).date()

    html = client.get(f"/admin/orders?date_from={today}&date_to={today}").get_data(as_text=True)
    assert "1 matching order" in html

    long_ago = (today - timedelta(days=5)).isoformat()
    html = client.get(f"/admin/orders?date_to={long_ago}").get_data(as_text=True)
    assert "0 matching orders" in html


def test_orders_csv_exports_what_the_table_shows(client):
    order = place_order(client)
    login(client)

    response = client.get("/admin/orders.csv")
    assert response.mimetype == "text/csv"
    body = response.get_data(as_text=True)
    assert "player_id" in body.splitlines()[0]
    assert order["id"] in body

    # The export honours the same filters as the table.
    body = client.get("/admin/orders.csv?status=paid").get_data(as_text=True)
    assert order["id"] not in body


def test_orders_csv_requires_login(client):
    response = client.get("/admin/orders.csv")
    assert response.status_code == 302
    assert "/admin/login" in response.headers["Location"]


def test_dashboard_chart_can_change_its_window(client):
    login(client)

    html = client.get("/admin/?days=7").get_data(as_text=True)
    assert "last 7 days" in html
    assert html.count('class="bar"') == 7

    # Anything outside the offered windows falls back to the default.
    html = client.get("/admin/?days=999").get_data(as_text=True)
    assert "last 14 days" in html


def test_paid_order_offers_accept_and_reject(client):
    order = place_order(client)
    login(client)
    client.post(f"/admin/orders/{order['id']}/status",
                data={"status": "paid", "csrf_token": csrf(client)})

    html = client.get(f"/admin/orders/{order['id']}").get_data(as_text=True)
    assert "Accept order" in html
    assert "Reject and refund" in html


def test_accepting_a_paid_order_moves_it_to_processing(client, app):
    order = place_order(client)
    login(client)
    token = csrf(client)

    client.post(f"/admin/orders/{order['id']}/status", data={"status": "paid", "csrf_token": token})
    client.post(f"/admin/orders/{order['id']}/status",
                data={"status": "processing", "note": "Accepted - stock reserved", "csrf_token": token})

    with app.app_context():
        assert orders.get(order["id"])["status"] == "processing"
        assert orders.events(order["id"])[-1]["note"] == "Accepted - stock reserved"

    client.post(f"/admin/orders/{order['id']}/status", data={"status": "delivered", "csrf_token": token})
    with app.app_context():
        assert orders.get(order["id"])["status"] == "delivered"


def test_rejecting_a_paid_order_refunds_it_with_the_reason(client, app):
    order = place_order(client)
    login(client)
    token = csrf(client)

    client.post(f"/admin/orders/{order['id']}/status", data={"status": "paid", "csrf_token": token})
    client.post(f"/admin/orders/{order['id']}/status",
                data={"status": "refunded", "note": "Out of stock", "csrf_token": token})

    with app.app_context():
        assert orders.get(order["id"])["status"] == "refunded"
        assert orders.events(order["id"])[-1]["note"] == "Out of stock"


def test_processing_still_counts_as_revenue(client, app):
    order = place_order(client)
    login(client)
    token = csrf(client)

    client.post(f"/admin/orders/{order['id']}/status", data={"status": "paid", "csrf_token": token})
    client.post(f"/admin/orders/{order['id']}/status", data={"status": "processing", "csrf_token": token})

    with app.app_context():
        stats = reports.summary()
    assert stats["revenue"] == 4.99
    assert stats["awaiting_acceptance"] == 0


def test_non_ascii_login_input_is_rejected_not_crashed(client):
    token = csrf(client)

    r = client.post("/admin/login", data={"username": "អ្នកប្រើ", "password": PASSWORD, "csrf_token": token})
    assert r.status_code == 200
    assert b"Invalid username or password" in r.data

    # The CSRF field is free text too, and a wrong one is a 400, not a crash.
    r = client.post("/admin/login", data={"username": "admin", "password": PASSWORD, "csrf_token": "ខុស"})
    assert r.status_code == 400


def test_subscribers_csv_escapes_formula_cells(client):
    client.post("/api/subscribe", json={"email": "=1+1@example.com"})
    login(client)

    body = client.get("/admin/subscribers.csv").get_data(as_text=True)
    assert "'=1+1@example.com" in body

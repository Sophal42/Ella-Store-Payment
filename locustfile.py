"""Load test for the storefront and checkout.

    pip install -r requirements-load.txt
    locust -f locustfile.py --host http://127.0.0.1:5055
    # then open http://localhost:8089 and start 50 users, spawn rate 5/s

The order endpoint is rate limited to 15/minute per IP, so a single-machine
run will collect 429s. That is the limiter working, not a failure: for a pure
capacity test set RATELIMIT_ENABLED=0 on the target process.
"""

import random

from locust import HttpUser, between, task


class Shopper(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        # A unique player ID per virtual user, so orders do not look identical.
        self.uid = str(random.randint(100_000_000, 999_999_999))

    @task(5)
    def home(self):
        self.client.get("/")

    @task(3)
    def game_page(self):
        self.client.get("/game/pubg")

    @task(2)
    def catalog_api(self):
        self.client.get("/api/games")

    @task(2)
    def player_check(self):
        self.client.post("/api/player/check", json={
            "game_id": "pubg", "uid": self.uid,
        })

    @task(1)
    def checkout(self):
        self.client.post("/api/orders", json={
            "game_id": "pubg", "uid": self.uid, "item": 1, "pay": "khqr",
        })


class Browser(HttpUser):
    """Read-only traffic: the dashboard and the order list."""

    wait_time = between(2, 5)

    @task(1)
    def admin_login_page(self):
        self.client.get("/admin/login")

    @task(2)
    def orders_list(self):
        self.client.get("/admin/orders")


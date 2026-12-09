"""Request throttling for the JSON API.

A sliding window per (endpoint, client), kept in memory on the app instance.
That is enough for the dev server and a single worker; a multi-worker
deployment gets separate counters per process, so swap the store for Redis
before scaling out.

The client key is `request.remote_addr`. X-Forwarded-For is attacker-controlled
unless a trusted proxy sets it, so it is ignored here.
"""

import time
from collections import defaultdict, deque

from flask import current_app

# endpoint -> (max requests, window in seconds)
LIMITS = {
    "api.check_player": (30, 60),
    "api.redeem_coupon": (20, 60),
    "api.create_order": (15, 60),
    "api.order_detail": (60, 60),
    "api.subscribe": (10, 60),
    "api.start_payment": (15, 60),
    "api.payment_webhook": (120, 60),
    "api.demo_confirm": (15, 60),
    # Brute force protection for the only password in the system.
    "admin.login": (5, 60),
}


class RateLimiter:
    def __init__(self):
        self._hits = defaultdict(deque)

    def hit(self, rule, client, limit, window):
        """Count one request. Return None if allowed, else seconds to wait."""
        now = time.monotonic()
        bucket = self._hits[(rule, client)]
        cutoff = now - window

        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

        if len(bucket) >= limit:
            # Room appears when the oldest hit falls out of the window.
            return max(int(bucket[0] + window - now), 1)

        bucket.append(now)
        return None


def init_app(app):
    app.extensions["ratelimit"] = RateLimiter()


def check(endpoint, client):
    """Apply this endpoint's limit. Returns retry-after seconds or None."""
    rule = LIMITS.get(endpoint)
    if rule is None or not current_app.config.get("RATELIMIT_ENABLED", True):
        return None
    return current_app.extensions["ratelimit"].hit(endpoint, client or "-", *rule)

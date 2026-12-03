"""Business logic.

Only `ratelimit` touches Flask; everything else here is plain Python so the
rules can be unit-tested and reused without an HTTP request.
"""


class ValidationError(Exception):
    """Bad user input. The message is safe to show the customer verbatim."""

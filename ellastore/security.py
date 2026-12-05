"""Response headers for a shop that takes payments.

Everything lives in one place so the whole policy can be read at once.
"""

from flask import request

# The templates draw the game artwork with inline `style="background: ..."`
# attributes, so style-src has to allow inline styles. Scripts never do - there
# is no inline <script> anywhere - so script-src stays same-origin. If a
# template ever needs an inline script, give it a nonce instead of widening
# this to 'unsafe-inline'.
CSP = "; ".join((
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
    "font-src 'self' https://fonts.gstatic.com",
    "img-src 'self' data:",
    "connect-src 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
    "base-uri 'self'",
    "object-src 'none'",
))


def init_app(app):
    @app.after_request
    def security_headers(response):
        # setdefault leaves room for a view to override a header on purpose.
        response.headers.setdefault("Content-Security-Policy", CSP)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        # frame-ancestors above covers current browsers; this is for the rest.
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "geolocation=(), camera=(), microphone=()")
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")

        # HSTS only means anything over TLS, and sending it from http://localhost
        # during development would be misleading.
        if request.is_secure:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )

        # The admin panel is session-specific: never let a cache keep a copy.
        if request.path.startswith("/admin"):
            response.headers["Cache-Control"] = "no-store"

        return response
